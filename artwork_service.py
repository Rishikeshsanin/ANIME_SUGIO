
from __future__ import annotations

import html
import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from pathlib import Path

import requests


ANILIST_URL = "https://graphql.anilist.co"
JIKAN_BASE = "https://api.jikan.moe/v4"
KITSU_BASE = "https://kitsu.io/api/edge"


def clean_description(value):
    if not value:
        return None
    value = html.unescape(str(value))
    value = re.sub(r"<br\s*/?>", "\n", value, flags=re.I)
    value = re.sub(r"<[^>]+>", "", value)
    return re.sub(r"\n{3,}", "\n\n", value).strip()


class ArtworkManager:
    """
    Background artwork/metadata fetcher.

    Design goals:
    - UI never waits for network calls.
    - Successful lookups persist to disk.
    - Transient failures are retried later, not cached forever.
    - AniList is queried in small batches; Jikan and Kitsu are fallbacks.
    """

    def __init__(self, cache_path: str | Path, max_workers: int = 2):
        self.cache_path = Path(cache_path)
        self._lock = threading.RLock()
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="sugoi-art")
        self._cache: dict[int, dict] = {}
        self._titles: dict[int, str] = {}
        self._pending: set[int] = set()
        self._retry_after: dict[int, float] = {}
        self._last_anilist_call = 0.0
        self._last_jikan_call = 0.0
        self._last_kitsu_call = 0.0
        self._load_disk_cache()

    def _load_disk_cache(self):
        if not self.cache_path.exists():
            return
        try:
            raw = json.loads(self.cache_path.read_text(encoding="utf-8"))
            for key, value in raw.items():
                if isinstance(value, dict) and value.get("image"):
                    self._cache[int(key)] = value
        except Exception:
            # A corrupt optional cache must never break the app.
            self._cache = {}

    def _save_disk_cache(self):
        try:
            tmp = self.cache_path.with_suffix(".tmp")
            with self._lock:
                payload = {str(k): v for k, v in self._cache.items() if v.get("image")}
            tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self.cache_path)
        except Exception:
            pass

    @staticmethod
    def _normalize_ids(ids):
        seen = []
        for value in ids:
            try:
                value = int(value)
            except Exception:
                continue
            if value >= 0 and value not in seen:
                seen.append(value)
        return seen

    def get(self, anime_id):
        try:
            anime_id = int(anime_id)
        except Exception:
            return {}
        with self._lock:
            return dict(self._cache.get(anime_id, {}))

    def register_titles(self, records):
        """Register local catalog titles used for safe Kitsu fallbacks."""
        titles = {}
        for anime_id, title in records:
            try:
                anime_id = int(anime_id)
            except Exception:
                continue
            title = str(title or "").strip()
            if title:
                titles[anime_id] = title
        with self._lock:
            self._titles.update(titles)

    def state(self, anime_id) -> str:
        try:
            anime_id = int(anime_id)
        except Exception:
            return "failed"
        now = time.time()
        with self._lock:
            if anime_id in self._cache:
                return "ready"
            if anime_id in self._pending:
                return "pending"
            if self._retry_after.get(anime_id, 0) > now:
                return "cooldown"
        return "missing"

    def pending_count(self, ids=None) -> int:
        with self._lock:
            if ids is None:
                return len(self._pending)
            wanted = set(self._normalize_ids(ids))
            return len(wanted & self._pending)

    def ready_count(self, ids) -> int:
        wanted = self._normalize_ids(ids)
        with self._lock:
            return sum(1 for anime_id in wanted if anime_id in self._cache)

    def request(self, ids):
        ids = self._normalize_ids(ids)
        now = time.time()

        with self._lock:
            missing = [
                anime_id
                for anime_id in ids
                if anime_id not in self._cache
                and anime_id not in self._pending
                and self._retry_after.get(anime_id, 0) <= now
            ]

            # Six is deliberately aligned with one "View more" page.
            for start in range(0, len(missing), 6):
                chunk = missing[start:start + 6]
                self._pending.update(chunk)
                self._executor.submit(self._load_chunk, chunk)

    def retry_now(self, ids=None):
        with self._lock:
            if ids is None:
                self._retry_after.clear()
            else:
                for anime_id in self._normalize_ids(ids):
                    self._retry_after.pop(anime_id, None)

    def clear_cache(self):
        with self._lock:
            self._cache.clear()
            self._retry_after.clear()
        try:
            self.cache_path.unlink(missing_ok=True)
        except Exception:
            pass

    def _throttle_anilist(self):
        with self._lock:
            wait = max(0.0, 0.9 - (time.monotonic() - self._last_anilist_call))
        if wait:
            time.sleep(wait)
        with self._lock:
            self._last_anilist_call = time.monotonic()

    def _throttle_jikan(self):
        with self._lock:
            wait = max(0.0, 0.42 - (time.monotonic() - self._last_jikan_call))
        if wait:
            time.sleep(wait)
        with self._lock:
            self._last_jikan_call = time.monotonic()

    def _throttle_kitsu(self):
        with self._lock:
            wait = max(0.0, 0.35 - (time.monotonic() - self._last_kitsu_call))
        if wait:
            time.sleep(wait)
        with self._lock:
            self._last_kitsu_call = time.monotonic()

    def _load_chunk(self, chunk):
        resolved = {}
        unresolved = list(chunk)
        transient_failure = False

        try:
            anilist_results, anilist_reachable = self._fetch_anilist_batch(chunk)
            resolved.update(anilist_results)
            unresolved = [anime_id for anime_id in chunk if anime_id not in resolved]
            if not anilist_reachable:
                transient_failure = True

            # If AniList returned any HTTP response (including service-level
            # 403/429/5xx), the network is available and a throttled Jikan
            # fallback is safe. If AniList could not connect at all, skip the
            # per-card fan-out so true offline mode settles quickly.
            if anilist_reachable:
                for anime_id in unresolved:
                    result, definitive = self._fetch_jikan(anime_id)
                    if not result:
                        kitsu_result, kitsu_definitive = self._fetch_kitsu(anime_id)
                        result = kitsu_result
                        definitive = definitive and kitsu_definitive
                    if result:
                        resolved[anime_id] = result
                    elif not definitive:
                        transient_failure = True

            with self._lock:
                self._cache.update(resolved)
                for anime_id in chunk:
                    self._pending.discard(anime_id)

                for anime_id in chunk:
                    if anime_id not in resolved:
                        # Short cooldown on transient trouble; longer when both
                        # services definitively have no usable artwork.
                        self._retry_after[anime_id] = time.time() + (30 if transient_failure else 3600)

            if resolved:
                self._save_disk_cache()

        except Exception:
            with self._lock:
                for anime_id in chunk:
                    self._pending.discard(anime_id)
                    self._retry_after[anime_id] = time.time() + 30

    def _fetch_anilist_batch(self, chunk):
        fields = []
        for pos, mal_id in enumerate(chunk):
            fields.append(
                f"a{pos}: Media(idMal: {mal_id}, type: ANIME) {{ "
                "idMal siteUrl status seasonYear "
                "title { english romaji } "
                "coverImage { extraLarge large medium color } "
                "bannerImage description(asHtml: false) "
                "format episodes duration averageScore popularity "
                "}"
            )
        query = "query { " + " ".join(fields) + " }"

        http_reached = False
        for attempt in range(2):
            self._throttle_anilist()
            try:
                response = requests.post(
                    ANILIST_URL,
                    json={"query": query},
                    headers={
                        "Accept": "application/json",
                        "Content-Type": "application/json",
                        "User-Agent": "SugoiAnimeDiscovery/1.0",
                    },
                    timeout=(3.05, 5.0),
                )
            except requests.RequestException:
                time.sleep(0.7 * (attempt + 1))
                continue

            http_reached = True

            if response.status_code == 200:
                try:
                    payload = response.json()
                except Exception:
                    return {}, True

                data = payload.get("data") or {}
                results = {}
                for pos, mal_id in enumerate(chunk):
                    media = data.get(f"a{pos}")
                    if not media:
                        continue
                    cover = media.get("coverImage") or {}
                    image = cover.get("extraLarge") or cover.get("large") or cover.get("medium")
                    if not image:
                        continue
                    title = media.get("title") or {}
                    results[int(mal_id)] = {
                        "image": image,
                        "banner": media.get("bannerImage"),
                        "synopsis": clean_description(media.get("description")),
                        "year": media.get("seasonYear"),
                        "status": media.get("status"),
                        "url": media.get("siteUrl"),
                        "source": "AniList",
                        "accent": cover.get("color"),
                        "title_english": title.get("english") or title.get("romaji"),
                        "live_format": media.get("format"),
                        "live_episodes": media.get("episodes"),
                        "duration": media.get("duration"),
                        "average_score": media.get("averageScore"),
                        "live_popularity": media.get("popularity"),
                    }
                return results, True

            if response.status_code == 429:
                retry = response.headers.get("Retry-After")
                try:
                    delay = float(retry)
                except Exception:
                    delay = 1.2 * (attempt + 1)
                time.sleep(min(max(delay, 0.8), 5.0))
                continue

            if 500 <= response.status_code < 600:
                time.sleep(0.9 * (attempt + 1))
                continue

            # Other HTTP errors are unlikely to resolve immediately.
            return {}, True

        return {}, http_reached

    def _fetch_jikan(self, anime_id):
        # A failed card is retried by the manager after its short cooldown.
        # Keep one request attempt here so six unavailable cards cannot leave a
        # section shimmering for a full minute while Jikan's upstream is slow.
        for attempt in range(1):
            self._throttle_jikan()
            try:
                response = requests.get(
                    f"{JIKAN_BASE}/anime/{int(anime_id)}",
                    headers={"User-Agent": "SugoiAnimeDiscovery/1.0"},
                    timeout=(2.5, 3.5),
                )
            except requests.RequestException:
                time.sleep(0.6 * (attempt + 1))
                continue

            if response.status_code == 200:
                try:
                    data = response.json().get("data") or {}
                except Exception:
                    return None, False

                images = data.get("images") or {}
                jpg = images.get("jpg") or {}
                webp = images.get("webp") or {}
                image = (
                    jpg.get("large_image_url")
                    or webp.get("large_image_url")
                    or jpg.get("image_url")
                    or webp.get("image_url")
                )
                if not image:
                    return None, True

                trailer = data.get("trailer") or {}
                return {
                    "image": image,
                    "banner": None,
                    "synopsis": data.get("synopsis"),
                    "year": data.get("year"),
                    "status": data.get("status"),
                    "url": data.get("url"),
                    "trailer": trailer.get("url"),
                    "source": "Jikan",
                    "title_english": data.get("title_english"),
                    "duration_text": data.get("duration"),
                    "live_episodes": data.get("episodes"),
                    "score": data.get("score"),
                    "rank": data.get("rank"),
                    "live_popularity": data.get("popularity"),
                }, True

            if response.status_code == 404:
                return None, True

            if response.status_code == 429:
                retry = response.headers.get("Retry-After")
                try:
                    delay = float(retry)
                except Exception:
                    delay = 1.0
                time.sleep(min(max(delay, 0.7), 4.0))
                continue

            if 500 <= response.status_code < 600:
                time.sleep(0.8 * (attempt + 1))
                continue

            return None, False

        return None, False

    @staticmethod
    def _normalize_title(value):
        value = html.unescape(str(value or "")).casefold()
        value = re.sub(r"[^\w]+", " ", value, flags=re.UNICODE)
        return " ".join(value.split())

    @classmethod
    def _title_match_score(cls, expected, candidate):
        expected = cls._normalize_title(expected)
        candidate = cls._normalize_title(candidate)
        if not expected or not candidate:
            return 0.0
        if expected == candidate:
            return 1.0

        expected_tokens = set(expected.split())
        candidate_tokens = set(candidate.split())
        union = expected_tokens | candidate_tokens
        token_score = len(expected_tokens & candidate_tokens) / len(union) if union else 0.0
        sequence_score = SequenceMatcher(None, expected, candidate).ratio()

        # A search result is accepted only when both the wording and tokens are
        # nearly identical. This prevents a base series, sequel or remake from
        # borrowing another entry's poster.
        if token_score >= 0.80 and sequence_score >= 0.94:
            return (token_score + sequence_score) / 2
        return 0.0

    def _fetch_kitsu(self, anime_id):
        with self._lock:
            expected_title = self._titles.get(int(anime_id))
        if not expected_title:
            return None, True

        self._throttle_kitsu()
        try:
            response = requests.get(
                f"{KITSU_BASE}/anime",
                params={"filter[text]": expected_title, "page[limit]": 10},
                headers={
                    "Accept": "application/vnd.api+json",
                    "User-Agent": "SugoiAnimeDiscovery/1.1",
                },
                timeout=(3.05, 7.0),
            )
        except requests.RequestException:
            return None, False

        if response.status_code == 429 or 500 <= response.status_code < 600:
            return None, False
        if response.status_code != 200:
            return None, True

        try:
            candidates = response.json().get("data") or []
        except Exception:
            return None, False

        best = None
        best_score = 0.0
        for item in candidates:
            attributes = item.get("attributes") or {}
            candidate_titles = [attributes.get("canonicalTitle")]
            candidate_titles.extend((attributes.get("titles") or {}).values())
            candidate_titles.extend(attributes.get("abbreviatedTitles") or [])
            score = max(
                (self._title_match_score(expected_title, title) for title in candidate_titles),
                default=0.0,
            )
            if score > best_score:
                best = item
                best_score = score

        if not best or best_score <= 0:
            return None, True

        attributes = best.get("attributes") or {}
        poster = attributes.get("posterImage") or {}
        image = poster.get("original") or poster.get("large") or poster.get("medium") or poster.get("small")
        if not image:
            return None, True

        cover = attributes.get("coverImage") or {}
        start_date = str(attributes.get("startDate") or "")
        year = int(start_date[:4]) if start_date[:4].isdigit() else None
        rating = attributes.get("averageRating")
        try:
            rating = float(rating)
        except (TypeError, ValueError):
            rating = None

        slug = attributes.get("slug") or best.get("id")
        return {
            "image": image,
            "banner": cover.get("original") or cover.get("large") or cover.get("small"),
            "synopsis": clean_description(attributes.get("synopsis") or attributes.get("description")),
            "year": year,
            "status": attributes.get("status"),
            "url": f"https://kitsu.app/anime/{slug}" if slug else None,
            "source": "Kitsu",
            "title_english": attributes.get("canonicalTitle"),
            "live_format": attributes.get("subtype"),
            "live_episodes": attributes.get("episodeCount"),
            "duration": attributes.get("episodeLength"),
            "average_score": rating,
            "live_popularity": attributes.get("userCount"),
        }, True
