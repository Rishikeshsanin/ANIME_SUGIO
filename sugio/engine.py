
from __future__ import annotations

import html
import math
import re
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


def clean_genres(value) -> list[str]:
    return [g.strip() for g in str(value).split(",") if g.strip()]


def safe_float(value, default=0.0) -> float:
    try:
        result = float(value)
        if not math.isfinite(result):
            return default
        return result
    except Exception:
        return default


def safe_int(value, default=0) -> int:
    try:
        return int(float(value))
    except Exception:
        return default


def human_members(value) -> str:
    n = safe_int(value)
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.0f}K"
    return f"{n:,}"


def safe_rating(value) -> str:
    rating = safe_float(value)
    return f"{rating:.2f}" if rating > 0 else "N/A"


def safe_episodes(value) -> str:
    text = str(value).strip()
    if not text or text.lower() in {"nan", "unknown", "none"}:
        return "?"
    return text


def franchise_key(title: str) -> str:
    value = str(title).lower()
    # A subtitle after a colon is usually another season, movie, special or
    # side story in the same franchise. Group it under the stable root title.
    value = re.split(r"[:：]", value, maxsplit=1)[0]
    value = re.sub(r"\([^)]*\)", " ", value)
    value = re.sub(
        r"\b(season|part|movie|ova|ona|specials?|tv|the final|final|"
        r"second|2nd|third|3rd|fourth|4th|episode|episodes)\b",
        " ",
        value,
    )
    value = re.sub(r"\b\d+\b", " ", value)
    value = re.sub(r"[^a-z0-9]+", " ", value)
    words = [w for w in value.split() if len(w) > 1]
    return " ".join(words[:4])


def genre_overlap(a, b) -> list[str]:
    return sorted(set(clean_genres(a)) & set(clean_genres(b)))


def genre_jaccard(a, b) -> float:
    ga = set(clean_genres(a))
    gb = set(clean_genres(b))
    union = ga | gb
    return len(ga & gb) / len(union) if union else 0.0


class AnimeEngine:
    def __init__(self, data_path: str | Path):
        self.data_path = Path(data_path)
        if self.data_path.suffix.lower() != ".csv":
            raise ValueError("V2 accepts only validated CSV catalogs")
        frame = pd.read_csv(self.data_path, keep_default_na=False)

        frame = frame.copy().reset_index(drop=True)

        required = ["anime_id", "name", "genre", "type", "episodes", "rating", "members", "tags"]
        missing = [col for col in required if col not in frame.columns]
        if missing:
            raise ValueError(f"Dataset is missing required columns: {', '.join(missing)}")

        for col in ["name", "genre", "type", "episodes", "tags"]:
            frame[col] = frame[col].fillna("").astype(str)

        frame["rating"] = pd.to_numeric(frame["rating"], errors="coerce").replace([np.inf,-np.inf],np.nan).fillna(0.0).clip(0,10)
        frame["members"] = pd.to_numeric(frame["members"], errors="coerce").fillna(0).clip(lower=0).astype(int)
        frame["anime_id"] = pd.to_numeric(frame["anime_id"], errors="coerce").fillna(-1).astype(int)
        frame["episodes_num"] = pd.to_numeric(frame["episodes"], errors="coerce")

        # Deliberately repeat type once so format is a useful signal without
        # overwhelming genre/tags.
        frame["model_text"] = (
            frame["tags"].str.replace("  ", " ", regex=False)
            + " "
            + frame["genre"].str.lower().str.replace(",", " ", regex=False)
            + " "
            + frame["type"].str.lower().map(lambda x: (x + " ") * 2)
        )

        self.df = frame
        self.names = frame["name"].tolist()
        self.name_to_index = {}
        for idx, name in enumerate(self.names):
            self.name_to_index.setdefault(name, idx)

        self.genres = sorted({g for value in frame["genre"] for g in clean_genres(value)})
        self.types = sorted([x for x in frame["type"].unique().tolist() if x])

        self.vectorizer = TfidfVectorizer(
            stop_words="english",
            ngram_range=(1, 2),
            min_df=2,
            max_features=24000,
            sublinear_tf=True,
        )
        self.matrix = self.vectorizer.fit_transform(frame["model_text"].tolist())

        popularity = np.log1p(frame["members"].to_numpy(dtype=float))
        self.popularity_norm = popularity / max(float(popularity.max()), 1.0)

        ratings = frame["rating"].to_numpy(dtype=float)
        self.quality_norm = np.clip((ratings - 5.0) / 5.0, 0, 1)

    @property
    def title_count(self) -> int:
        return len(self.df)

    @property
    def unique_title_count(self) -> int:
        return int(self.df["name"].nunique())

    def index_for_name(self, name: str) -> int:
        if name not in self.name_to_index:
            raise KeyError(name)
        return self.name_to_index[name]

    def row_for_name(self, name: str) -> pd.Series:
        return self.df.iloc[self.index_for_name(name)]

    def semantic_similarity(self, idx_a: int, idx_b: int) -> float:
        return float(cosine_similarity(self.matrix[idx_a], self.matrix[idx_b]).item())

    def recommend(
        self,
        index: int,
        count: int = 36,
        variety: float = 0.68,
        type_filter: str = "All",
        min_rating: float = 0.0,
    ) -> list[dict]:
        """Return only high-confidence matches; never pad the list with filler."""
        sims = cosine_similarity(self.matrix[index], self.matrix).ravel()
        ratings = self.df["rating"].to_numpy(dtype=float)
        selected = self.df.iloc[index]
        selected_genres = set(clean_genres(selected["genre"]))
        selected_type = selected["type"]

        base = (
            0.84 * sims
            + 0.11 * self.quality_norm
            + 0.05 * self.popularity_norm
        )
        base[index] = -1

        if type_filter != "All":
            base[self.df["type"].to_numpy() != type_filter] = -1
        if min_rating > 0:
            base[ratings < min_rating] = -1

        candidate_ids = np.argsort(base)[::-1][:800].tolist()
        positive = [i for i in candidate_ids if i != index and base[i] >= 0]
        if not positive:
            return []

        top_semantic = max(float(sims[i]) for i in positive)
        adaptive_floor = max(0.25, min(0.42, top_semantic * 0.36))

        gated: list[tuple[int, float, float, float, int]] = []
        for i in positive:
            row = self.df.iloc[i]
            candidate_genres = set(clean_genres(row["genre"]))
            overlap = selected_genres & candidate_genres
            union = selected_genres | candidate_genres
            shared_count = len(overlap)
            jaccard = shared_count / max(len(union), 1)
            semantic = float(sims[i])

            strong_semantic = semantic >= max(0.47, adaptive_floor)
            solid_overlap = shared_count >= 2 and jaccard >= 0.20
            focused_overlap = (
                len(selected_genres) <= 3
                and shared_count >= 1
                and semantic >= 0.36
            )

            if semantic < adaptive_floor:
                continue
            if not (strong_semantic or solid_overlap or focused_overlap):
                continue

            type_match = 1.0 if row["type"] == selected_type and selected_type else 0.0
            confidence = (
                semantic * 0.67
                + jaccard * 0.20
                + self.quality_norm[i] * 0.08
                + type_match * 0.03
                + self.popularity_norm[i] * 0.02
            )
            gated.append((i, confidence, semantic, jaccard, shared_count))

        gated.sort(key=lambda x: x[1], reverse=True)
        if not gated:
            return []

        remaining = [x[0] for x in gated]
        metrics = {x[0]: x[1:] for x in gated}

        # Precompute the small reranking neighborhood once. The previous
        # implementation called sklearn thousands of times (once per
        # candidate, per pick), which made a single recommendation query take
        # far longer than the 1 x N relevance calculation itself. At most 240
        # candidates are considered per iteration and at most `count` are
        # removed, so this bounded neighborhood covers every possible pick.
        rerank_ids = remaining[: min(len(remaining), 240 + count)]
        rerank_positions = {anime_idx: pos for pos, anime_idx in enumerate(rerank_ids)}
        rerank_similarity = cosine_similarity(self.matrix[rerank_ids])

        chosen: list[int] = []
        selection_scores: dict[int, float] = {}
        selected_franchise = franchise_key(selected["name"])
        selected_tokens = set(selected_franchise.split())
        seen_franchises: dict[str, int] = {}

        def candidate_franchise(title: str) -> str:
            # Titles such as "Naruto: Shippuuden" and "Boruto: Naruto the
            # Movie" should count against the Naruto franchise cap even when
            # their prefix differs from the seed title.
            normalized = set(re.sub(r"[^a-z0-9]+", " ", str(title).lower()).split())
            if selected_tokens and selected_tokens.issubset(normalized):
                return selected_franchise
            return franchise_key(title)

        while remaining and len(chosen) < count:
            best_i = None
            best_value = -1e9

            for i in remaining[:240]:
                confidence, semantic, jaccard, shared_count = metrics[i]

                redundancy = 0.0
                if chosen:
                    row_pos = rerank_positions[i]
                    picked_pos = [rerank_positions[j] for j in chosen[-12:]]
                    redundancy = float(rerank_similarity[row_pos, picked_pos].max())

                key = candidate_franchise(self.df.iloc[i]["name"])
                franchise_count = seen_franchises.get(key, 0)
                if franchise_count >= 2:
                    continue
                seed_penalty = 0.5 if key == selected_franchise else 0.0
                franchise_penalty = min(1.0, franchise_count / 2 + seed_penalty)

                value = (
                    confidence
                    - (0.045 + 0.10 * variety) * redundancy
                    - (0.05 + 0.16 * variety) * franchise_penalty
                )

                if value > best_value:
                    best_i = i
                    best_value = value

            if best_i is None:
                break

            chosen.append(best_i)
            selection_scores[best_i] = float(best_value)
            key = candidate_franchise(self.df.iloc[best_i]["name"])
            seen_franchises[key] = seen_franchises.get(key, 0) + 1
            remaining.remove(best_i)

        # Diversity chooses the eligible pool. Its adjusted selection score
        # determines the final display order so Match % is always strongest to
        # weaker without letting raw franchise similarity crowd the first page.
        chosen.sort(key=lambda i: selection_scores[i], reverse=True)
        conf_values = [selection_scores[i] for i in chosen]
        conf_min, conf_max = min(conf_values), max(conf_values)

        results = []
        for rank, i in enumerate(chosen, start=1):
            row = self.df.iloc[i]
            confidence, semantic, jaccard, shared_count = metrics[i]
            ranking_score = selection_scores[i]
            if conf_max > conf_min:
                normalized = (ranking_score - conf_min) / (conf_max - conf_min)
            else:
                normalized = 1.0

            # This is a display confidence score, not a probability.
            match_pct = int(round(68 + normalized * 30))
            overlap = genre_overlap(selected["genre"], row["genre"])

            reason_bits = []
            if overlap:
                reason_bits.append("Shared " + ", ".join(overlap[:3]))
            if selected["type"] == row["type"] and row["type"]:
                reason_bits.append(f"same {row['type']} format")
            if abs(float(selected["rating"]) - float(row["rating"])) < 0.45:
                reason_bits.append("similar audience rating")
            if semantic >= 0.62:
                reason_bits.append("very strong content similarity")

            results.append({
                "index": i,
                "rank": rank,
                "match": match_pct,
                "reason": " • ".join(reason_bits) if reason_bits else "Strong genre and metadata affinity",
                "semantic": semantic,
                "genre_jaccard": jaccard,
                "confidence": ranking_score,
                "raw_confidence": confidence,
            })

        return results

    def discover(
        self,
        vibe_genres: Iterable[str],
        count: int = 36,
        sort_mode: str = "Best overall",
        type_filter: str = "All",
        min_rating: float = 0.0,
    ) -> list[int]:
        genres = [g for g in vibe_genres if g]
        if not genres:
            return []

        target = set(genres)
        candidates = []

        max_log_members = math.log1p(max(int(self.df["members"].max()), 1))

        for i, row in self.df.iterrows():
            if type_filter != "All" and row["type"] != type_filter:
                continue
            rating = float(row["rating"])
            if rating <= 0 or rating < min_rating:
                continue

            row_genres = set(clean_genres(row["genre"]))
            shared = target & row_genres
            if not shared:
                continue

            coverage = len(shared) / len(target)
            precision = len(shared) / max(len(row_genres), 1)
            quality = np.clip((rating - 5.0) / 5.0, 0, 1)
            pop = math.log1p(int(row["members"])) / max(max_log_members, 1e-9)

            if sort_mode == "Hidden gems":
                # Strong rating + vibe fit, but give less-popular titles a chance.
                obscurity = 1.0 - pop
                score = coverage * 0.50 + precision * 0.12 + quality * 0.27 + obscurity * 0.11
                if int(row["members"]) < 500:
                    score -= 0.08
            elif sort_mode == "Highest rated":
                score = coverage * 0.36 + precision * 0.10 + quality * 0.48 + pop * 0.06
            elif sort_mode == "Most popular":
                score = coverage * 0.38 + precision * 0.08 + quality * 0.12 + pop * 0.42
            else:
                score = coverage * 0.50 + precision * 0.10 + quality * 0.24 + pop * 0.16

            candidates.append((i, score))

        candidates.sort(key=lambda x: x[1], reverse=True)

        chosen = []
        franchise_counts: dict[str, int] = {}
        for i, _ in candidates:
            key = franchise_key(self.df.iloc[i]["name"])
            if franchise_counts.get(key, 0) >= 2:
                continue
            chosen.append(i)
            franchise_counts[key] = franchise_counts.get(key, 0) + 1
            if len(chosen) >= count:
                break

        return chosen

    def compare(self, idx_a: int, idx_b: int) -> dict:
        a = self.df.iloc[idx_a]
        b = self.df.iloc[idx_b]

        semantic = self.semantic_similarity(idx_a, idx_b)
        overlap = genre_overlap(a["genre"], b["genre"])
        ga, gb = set(clean_genres(a["genre"])), set(clean_genres(b["genre"]))
        union = ga | gb
        jaccard = len(set(overlap)) / len(union) if union else 0.0

        rating_a, rating_b = float(a["rating"]), float(b["rating"])
        rating_closeness = max(0.0, 1.0 - abs(rating_a - rating_b) / 5.0)

        pop_a = math.log1p(max(int(a["members"]), 0))
        pop_b = math.log1p(max(int(b["members"]), 0))
        pop_closeness = 1.0
        if max(pop_a, pop_b) > 0:
            pop_closeness = 1.0 - abs(pop_a - pop_b) / max(pop_a, pop_b)

        type_match = 1.0 if a["type"] and a["type"] == b["type"] else 0.0

        compatibility = int(round(np.clip(
            (
                semantic * 0.43
                + jaccard * 0.29
                + rating_closeness * 0.12
                + pop_closeness * 0.10
                + type_match * 0.06
            ) * 100,
            0,
            98,
        )))

        if compatibility >= 80:
            relationship = "Very close DNA"
            relationship_copy = "These two live in much of the same lane: strong thematic/genre overlap with a similar overall audience signal."
        elif compatibility >= 65:
            relationship = "Similar core, different flavor"
            relationship_copy = "There is meaningful overlap, but enough difference in tone, format or audience profile to make the comparison interesting."
        elif compatibility >= 48:
            relationship = "Partial overlap"
            relationship_copy = "They share some recognizable DNA, but they are likely to scratch different parts of the anime itch."
        else:
            relationship = "Contrast pairing"
            relationship_copy = "These titles are structurally quite different. The comparison is more about contrast than direct similarity."

        def episodes_num(row):
            value = row["episodes_num"]
            return None if pd.isna(value) else int(value)

        ep_a, ep_b = episodes_num(a), episodes_num(b)

        return {
            "compatibility": compatibility,
            "semantic": semantic,
            "genre_jaccard": jaccard,
            "shared_genres": overlap,
            "only_a": sorted(ga - gb),
            "only_b": sorted(gb - ga),
            "rating_gap": abs(rating_a - rating_b),
            "audience_gap": abs(int(a["members"]) - int(b["members"])),
            "type_match": bool(type_match),
            "relationship": relationship,
            "relationship_copy": relationship_copy,
            "episodes_a": ep_a,
            "episodes_b": ep_b,
        }

    def library_filter(
        self,
        search: str = "",
        genres: Iterable[str] | None = None,
        types: Iterable[str] | None = None,
        rating_range: tuple[float, float] = (0.0, 10.0),
        min_members: int = 0,
        sort_mode: str = "Highest rated",
    ) -> pd.DataFrame:
        out = self.df.copy()
        search = search.strip()
        if search:
            out = out[out["name"].str.contains(search, case=False, regex=False)]

        genres = list(genres or [])
        if genres:
            out = out[
                out["genre"].apply(
                    lambda value: all(g in set(clean_genres(value)) for g in genres)
                )
            ]

        types = list(types or [])
        if types:
            out = out[out["type"].isin(types)]

        low, high = rating_range
        out = out[(out["rating"] >= low) & (out["rating"] <= high)]
        out = out[out["members"] >= min_members]

        if sort_mode == "Most popular":
            out = out.sort_values(["members", "rating"], ascending=[False, False])
        elif sort_mode == "Shortest first":
            out = out.sort_values(["episodes_num", "rating"], ascending=[True, False], na_position="last")
        elif sort_mode == "Longest first":
            out = out.sort_values(["episodes_num", "rating"], ascending=[False, False], na_position="last")
        elif sort_mode == "Title A–Z":
            out = out.sort_values("name", ascending=True)
        else:
            out = out.sort_values(["rating", "members"], ascending=[False, False])

        return out


VIBES = {
    "⚔️ Adrenaline": {
        "genres": ["Action", "Adventure", "Super Power"],
        "copy": "Big momentum, battles, quests and power spikes.",
    },
    "🌙 Dark & cerebral": {
        "genres": ["Psychological", "Thriller", "Mystery"],
        "copy": "Mind games, tension, mysteries and morally grey choices.",
    },
    "💗 Romance": {
        "genres": ["Romance", "School", "Shoujo"],
        "copy": "Chemistry, feelings and character-first relationships.",
    },
    "😂 Chaos comedy": {
        "genres": ["Comedy", "Parody"],
        "copy": "Fast jokes, absurd energy and shows that know how weird anime can get.",
    },
    "✨ Otherworldly": {
        "genres": ["Fantasy", "Magic", "Supernatural"],
        "copy": "Magic systems, strange worlds and supernatural rules.",
    },
    "🤖 Future shock": {
        "genres": ["Sci-Fi", "Mecha"],
        "copy": "Technology, dystopias, machines and speculative worlds.",
    },
    "🍵 Cozy & healing": {
        "genres": ["Slice of Life", "Comedy"],
        "copy": "Lower stakes, comfortable pacing and characters you want to hang out with.",
    },
    "♟️ Mind games": {
        "genres": ["Psychological", "Game", "Mystery"],
        "copy": "Strategies, gambits, deception and outsmarting the room.",
    },
    "🏀 Sports rush": {
        "genres": ["Sports", "School"],
        "copy": "Competition, teamwork, training arcs and clutch moments.",
    },
    "🩸 Nightmare fuel": {
        "genres": ["Horror", "Supernatural", "Thriller"],
        "copy": "Unease, monsters, dread and stories that get under your skin.",
    },
    "🏯 Historical": {
        "genres": ["Historical", "Samurai", "Military"],
        "copy": "Period settings, war, politics and sword-era drama.",
    },
    "🎭 Character drama": {
        "genres": ["Drama", "Slice of Life"],
        "copy": "Emotionally driven stories where people matter more than spectacle.",
    },
}
