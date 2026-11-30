
from __future__ import annotations

import html
import math
import os
import random
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from artwork_service import ArtworkManager
from sugoi_core import (
    AnimeEngine,
    VIBES,
    clean_genres,
    human_members,
    safe_episodes,
    safe_rating,
)


APP_DIR = Path(__file__).resolve().parent
DATA_PATH = APP_DIR / "anime_df.pkl"
ART_CACHE_PATH = APP_DIR / "artwork_cache.json"

# Friendly English search aliases for well-known dataset titles. The engine
# still uses the original local row name, so recommendations remain stable.
TITLE_ALIASES = {
    "Shingeki no Kyojin": "Attack on Titan — Shingeki no Kyojin",
}

st.set_page_config(
    page_title="SUGOI//RECS — Anime Discovery",
    page_icon="⛩️",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ============================================================
# RESOURCES
# ============================================================

@st.cache_resource(show_spinner=False)
def get_engine():
    return AnimeEngine(DATA_PATH)


@st.cache_resource(show_spinner=False)
def get_artwork_manager():
    return ArtworkManager(ART_CACHE_PATH, max_workers=2)


engine = get_engine()
artwork = get_artwork_manager()
df = engine.df
artwork.register_titles(zip(df["anime_id"], df["name"]))


# ============================================================
# VISUAL SYSTEM
# ============================================================

st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Space+Grotesk:wght@500;600;700&display=swap');

:root {
  --bg:#070912; --bg2:#0b0e1a; --panel:#121626; --panel2:#0d1120;
  --border:rgba(255,255,255,.085); --text:#f7f7fb; --muted:#98a0b5;
  --violet:#9c6cff; --pink:#ff4fa3; --cyan:#4ee7ff; --green:#8effb0;
  --gold:#ffd166; --red:#ff5c71;
}

html, body, [class*="css"] { font-family:"DM Sans",sans-serif; }

.stApp {
  color:var(--text);
  background:
    radial-gradient(circle at 13% 9%,rgba(156,108,255,.18),transparent 25rem),
    radial-gradient(circle at 87% 18%,rgba(255,79,163,.12),transparent 29rem),
    radial-gradient(circle at 52% 94%,rgba(78,231,255,.07),transparent 28rem),
    linear-gradient(160deg,#060810 0%,#0a0d18 47%,#070912 100%);
}

.stApp:before {
  content:""; position:fixed; inset:0; pointer-events:none; opacity:.2;
  background-image:linear-gradient(rgba(255,255,255,.018) 1px,transparent 1px),
                   linear-gradient(90deg,rgba(255,255,255,.018) 1px,transparent 1px);
  background-size:42px 42px; mask-image:linear-gradient(to bottom,black,transparent 84%);
}

[data-testid="stHeader"] { background:rgba(7,9,18,.4); backdrop-filter:blur(18px); }
[data-testid="stToolbar"] { opacity:.4; }
[data-testid="stSidebar"] {
  background:rgba(7,9,18,.88); border-right:1px solid var(--border); backdrop-filter:blur(24px);
}
.block-container {
  width:100%; max-width:1500px; box-sizing:border-box;
  padding:1.15rem 1.5rem 4rem;
}

h1,h2,h3 { font-family:"Space Grotesk",sans-serif !important; letter-spacing:-.035em; }

.hero {
  position:relative; overflow:hidden; border:1px solid rgba(255,255,255,.09);
  background:linear-gradient(120deg,rgba(156,108,255,.17),rgba(255,79,163,.055) 46%,rgba(78,231,255,.055)),
             rgba(14,17,29,.8);
  border-radius:30px; padding:34px 36px 31px; box-shadow:0 30px 90px rgba(0,0,0,.28); margin-bottom:18px;
}
.hero:after {
  content:"スゴイ"; position:absolute; right:30px; top:-35px; font-size:155px; line-height:1;
  font-family:"Space Grotesk"; font-weight:800; color:rgba(255,255,255,.022); transform:rotate(-5deg);
}
.kicker {
  display:inline-flex; align-items:center; gap:8px; border:1px solid rgba(156,108,255,.35);
  background:rgba(156,108,255,.10); color:#dacdff; padding:7px 12px; border-radius:999px;
  font-size:.72rem; font-weight:800; letter-spacing:.13em; text-transform:uppercase;
}
.hero-title {
  font-family:"Space Grotesk",sans-serif; font-size:clamp(2.35rem,5vw,4.8rem); line-height:.94;
  letter-spacing:-.06em; font-weight:800; margin:18px 0 14px; max-width:970px;
}
.gradient-text {
  background:linear-gradient(90deg,#fff 0%,#cbbcff 31%,#ff8cc4 66%,#82efff 100%);
  -webkit-background-clip:text; -webkit-text-fill-color:transparent;
}
.hero-copy { color:#b1b8ca; font-size:1.03rem; max-width:840px; line-height:1.72; }
.stat-row { display:flex; flex-wrap:wrap; gap:9px; margin-top:19px; }
.stat-pill {
  border:1px solid var(--border); background:rgba(255,255,255,.035); color:#cbd0de;
  padding:8px 11px; border-radius:999px; font-size:.77rem; font-weight:650;
}

.section-kicker { color:#7f889e; text-transform:uppercase; letter-spacing:.15em; font-size:.67rem; font-weight:800; margin-bottom:5px; }
.section-title { font-family:"Space Grotesk"; font-weight:800; letter-spacing:-.04em; font-size:1.85rem; margin:0 0 6px; }
.section-sub { color:#919aae; font-size:.89rem; margin-bottom:16px; max-width:900px; line-height:1.55; }

.sidebar-brand { font-family:"Space Grotesk"; font-weight:800; font-size:1.2rem; letter-spacing:-.04em; }
.sidebar-muted { color:#7f879b; font-size:.76rem; line-height:1.5; margin-top:3px; }
.mini-stats { display:grid; grid-template-columns:1fr 1fr; gap:9px; margin:8px 0 4px; }
.mini-stat { border:1px solid var(--border); background:rgba(255,255,255,.03); border-radius:15px; padding:11px 12px; }
.mini-label { color:#727b91; font-size:.63rem; text-transform:uppercase; letter-spacing:.1em; font-weight:800; }
.mini-value { color:#f6f7fb; font-family:"Space Grotesk"; font-size:1.16rem; font-weight:800; margin-top:2px; }

.selected-card {
  min-height:330px; border-radius:27px; overflow:hidden; border:1px solid var(--border);
  background:linear-gradient(90deg,rgba(8,10,19,.97) 0%,rgba(8,10,19,.86) 38%,rgba(8,10,19,.22) 75%),
             var(--hero-image), linear-gradient(135deg,#221743,#111727);
  background-size:cover; background-position:center 28%; position:relative; padding:31px; display:flex; align-items:flex-end;
  box-shadow:0 28px 70px rgba(0,0,0,.3);
}
.selected-card:after { content:""; position:absolute; inset:0; background:linear-gradient(to top,rgba(5,7,13,.92),transparent 58%); }
.selected-content { position:relative; z-index:1; max-width:720px; }
.selected-title { font-family:"Space Grotesk"; font-size:2.2rem; line-height:1.06; font-weight:800; letter-spacing:-.045em; }
.meta { display:flex; gap:8px; flex-wrap:wrap; margin:12px 0; }
.meta span,.chip {
  display:inline-block; border:1px solid rgba(255,255,255,.1); background:rgba(10,12,20,.58); border-radius:999px;
  padding:5px 9px; color:#d6d9e5; font-size:.72rem; backdrop-filter:blur(10px);
}
.genre-chip {
  display:inline-block; padding:5px 9px; margin:0 5px 5px 0; border-radius:999px; font-size:.69rem; font-weight:700;
  color:#d9caff; border:1px solid rgba(156,108,255,.28); background:rgba(156,108,255,.09);
}

.rec-card {
  height:100%; overflow:hidden; border:1px solid var(--border);
  background:linear-gradient(160deg,rgba(24,29,49,.94),rgba(11,14,25,.94));
  border-radius:22px; box-shadow:0 18px 52px rgba(0,0,0,.24);
  transition:transform .22s ease,border-color .22s ease,box-shadow .22s ease;
}
.rec-card:hover { transform:translateY(-4px); border-color:rgba(156,108,255,.42); box-shadow:0 26px 70px rgba(0,0,0,.34); }
.poster { width:100%; aspect-ratio:16/10; background-size:cover; background-position:center 28%; position:relative; }
.poster:after { content:""; position:absolute; inset:0; background:linear-gradient(to top,rgba(9,11,20,.92),transparent 66%); }
.poster-fallback {
  width:100%; aspect-ratio:16/10; position:relative; display:flex; flex-direction:column; align-items:center; justify-content:center;
  background:var(--fallback-bg); overflow:hidden;
}
.poster-fallback:after {
  content:""; position:absolute; inset:-40%; background:radial-gradient(circle,rgba(255,255,255,.08),transparent 42%);
  animation:fallbackFloat 8s ease-in-out infinite alternate;
}
@keyframes fallbackFloat { from{transform:translate(-8%,-4%)} to{transform:translate(12%,8%)} }
.fallback-mark { position:relative; z-index:1; font-family:"Space Grotesk"; font-size:2.1rem; font-weight:800; color:rgba(255,255,255,.82); }
.fallback-sub { position:relative; z-index:1; color:rgba(255,255,255,.45); font-size:.64rem; letter-spacing:.14em; margin-top:5px; }

.shimmer-poster {
  width:100%; aspect-ratio:16/10; position:relative; overflow:hidden;
  background:linear-gradient(120deg,#151a2a 25%,#242945 40%,#151a2a 58%);
  background-size:260% 100%; animation:shimmer 1.25s linear infinite;
}
.shimmer-poster:after {
  content:"LOADING ARTWORK"; position:absolute; inset:0; display:flex; align-items:center; justify-content:center;
  color:rgba(255,255,255,.33); font-size:.65rem; letter-spacing:.14em; font-weight:800;
}
@keyframes shimmer { 0%{background-position:110% 0} 100%{background-position:-110% 0} }

.match {
  position:absolute; z-index:3; top:12px; right:12px; border:1px solid rgba(142,255,176,.28);
  background:rgba(9,18,15,.78); color:#a9ffc2; border-radius:999px; padding:6px 9px; font-size:.70rem; font-weight:800;
  backdrop-filter:blur(10px);
}
.card-body { padding:15px 16px 17px; }
.rank { color:#777f94; font-size:.68rem; font-weight:800; letter-spacing:.09em; }
.card-title { font-family:"Space Grotesk"; font-size:1.04rem; font-weight:800; line-height:1.2; min-height:2.45em; margin:3px 0 9px; }
.card-info { color:#929bad; font-size:.76rem; margin-bottom:9px; }
.why { border-top:1px solid rgba(255,255,255,.07); padding-top:9px; color:#aab2c3; font-size:.74rem; line-height:1.45; }

.vibe-card {
  border:1px solid var(--border); background:linear-gradient(145deg,rgba(255,255,255,.05),rgba(255,255,255,.02));
  border-radius:18px; padding:14px 15px; min-height:92px;
}
.vibe-name { font-family:"Space Grotesk"; font-weight:800; font-size:.98rem; }
.vibe-copy { color:#858ea3; font-size:.73rem; line-height:1.42; margin-top:4px; }

.compare-summary {
  border:1px solid var(--border); border-radius:20px; background:rgba(255,255,255,.03); padding:18px 19px;
}
.compare-big { font-family:"Space Grotesk"; font-size:1.65rem; font-weight:800; letter-spacing:-.035em; }
.compare-copy { color:#929bad; font-size:.83rem; line-height:1.55; margin-top:5px; }

.dna-row { display:grid; grid-template-columns:1fr auto 1fr; gap:12px; align-items:start; margin:8px 0 16px; }
.dna-box { border:1px solid var(--border); border-radius:17px; background:rgba(255,255,255,.025); padding:14px; min-height:112px; }
.dna-center { color:#696f82; font-size:.8rem; padding-top:34px; }

.lab-panel { border:1px solid var(--border); border-radius:20px; background:rgba(255,255,255,.025); padding:16px; }

[data-testid="stSidebar"] hr, hr { border-color:rgba(255,255,255,.07) !important; }
div[data-baseweb="select"] > div, div[data-baseweb="input"] > div {
  background:rgba(18,22,38,.88) !important; border-color:rgba(255,255,255,.10) !important; border-radius:13px !important;
}
.stButton > button {
  border:none !important; border-radius:13px !important; min-height:42px; font-weight:800 !important;
  background:linear-gradient(100deg,#8d61ff,#c94dff 48%,#ff4f9b) !important; color:white !important;
  box-shadow:0 9px 27px rgba(157,80,255,.16); transition:transform .17s ease,filter .17s ease;
}
.stButton > button:hover { transform:translateY(-2px); filter:brightness(1.07); }

[data-testid="stSegmentedControl"] {
  background:rgba(255,255,255,.022); border:1px solid var(--border); border-radius:16px; padding:5px;
}
[data-testid="stSegmentedControl"] button { font-weight:750; }

[data-testid="stMetric"] { background:rgba(255,255,255,.03); border:1px solid var(--border); border-radius:16px; padding:12px 14px; }
[data-testid="stMetricLabel"] { color:#8e96aa; }
[data-testid="stMetricValue"] { font-family:"Space Grotesk"; }
[data-testid="stExpander"] { background:rgba(255,255,255,.025); border:1px solid var(--border); border-radius:15px; overflow:hidden; }
[data-testid="stPlotlyChart"] { border:1px solid var(--border); border-radius:20px; overflow:hidden; background:rgba(255,255,255,.02); }

div[data-testid="stDataFrame"] { border:1px solid var(--border); border-radius:17px; overflow:hidden; }

::-webkit-scrollbar{width:9px;height:9px} ::-webkit-scrollbar-track{background:#090b14}
::-webkit-scrollbar-thumb{background:#343a4e;border-radius:12px} ::-webkit-scrollbar-thumb:hover{background:#4b526b}

@media (max-width:900px) {
  .block-container{padding-left:1rem;padding-right:1rem}
  .hero{padding:25px 22px}.hero:after{font-size:90px}.selected-card{min-height:280px;padding:22px}
  .selected-title{font-size:1.7rem}.dna-row{grid-template-columns:1fr}.dna-center{display:none}
}
</style>
""",
    unsafe_allow_html=True,
)


# ============================================================
# SMALL UI HELPERS
# ============================================================

def genres_html(value, limit=5):
    return "".join(
        f'<span class="genre-chip">{html.escape(g)}</span>'
        for g in clean_genres(value)[:limit]
    )


def fallback_gradient(genres):
    palette = {
        "Action": ("#541d38", "#1b2346"),
        "Romance": ("#63244d", "#251b4d"),
        "Sci-Fi": ("#123c52", "#25194f"),
        "Fantasy": ("#3f235f", "#123953"),
        "Mystery": ("#182441", "#43264c"),
        "Comedy": ("#57321b", "#532449"),
        "Horror": ("#421820", "#171629"),
        "Sports": ("#18443b", "#183253"),
        "Slice of Life": ("#24414f", "#3d2b58"),
    }
    for genre in clean_genres(genres):
        if genre in palette:
            a, b = palette[genre]
            return f"linear-gradient(135deg,{a},{b})"
    return "linear-gradient(135deg,#2b1d55,#123b51)"


def card_html(row, live=None, *, loading=False, match=None, rank=None, reason=None):
    """Return minified HTML so Markdown never interprets nested divs as code."""
    live = live or {}
    title = html.escape(str(row["name"]))
    image = live.get("image")

    if loading:
        poster = '<div class="shimmer-poster"></div>'
    elif image:
        poster = (
            '<div class="poster" style="background-image:url(&quot;'
            + html.escape(str(image), quote=True)
            + '&quot;)"></div>'
        )
    else:
        initials = "".join(word[:1] for word in str(row["name"]).split()[:3]).upper() or "S"
        poster = (
            '<div class="poster-fallback" style="--fallback-bg:'
            + fallback_gradient(row["genre"])
            + '"><div class="fallback-mark">'
            + html.escape(initials)
            + '</div><div class="fallback-sub">SUGOI ARCHIVE</div></div>'
        )

    badge = f'<div class="match">{int(match)}% MATCH</div>' if match is not None else ""
    rank_html = f'<div class="rank">PICK {int(rank):02d}</div>' if rank is not None else ""
    why = f'<div class="why">✦ {html.escape(str(reason))}</div>' if reason else ""

    # The badge needs to overlay the poster, so wrap the poster in a relative div.
    return (
        '<div class="rec-card">'
        '<div style="position:relative">'
        + poster
        + badge
        + '</div>'
        '<div class="card-body">'
        + rank_html
        + '<div class="card-title">'
        + title
        + '</div>'
        + '<div class="card-info">★ '
        + safe_rating(row["rating"])
        + ' &nbsp;·&nbsp; '
        + html.escape(str(row["type"] or "Unknown"))
        + ' &nbsp;·&nbsp; '
        + safe_episodes(row["episodes"])
        + ' eps</div>'
        + '<div>'
        + genres_html(row["genre"], 4)
        + '</div>'
        + why
        + '</div></div>'
    )


def selected_html(row, live):
    live = live or {}
    image = live.get("banner") or live.get("image")
    if image:
        image_css = f'url("{html.escape(str(image), quote=True)}")'
    else:
        image_css = fallback_gradient(row["genre"])

    synopsis = live.get("synopsis") or (
        "A strong signal from your local anime library. Generate recommendations to "
        "find titles with similar genre DNA, format and audience patterns."
    )
    synopsis = html.escape(str(synopsis)[:430] + ("…" if len(str(synopsis)) > 430 else ""))

    meta = [
        f"★ {safe_rating(row['rating'])}",
        str(row["type"] or "Unknown"),
        f"{safe_episodes(row['episodes'])} eps",
        f"{human_members(row['members'])} members",
    ]
    if live.get("year"):
        meta.append(str(live["year"]))

    meta_html = "".join(f"<span>{html.escape(x)}</span>" for x in meta)
    return (
        '<div class="selected-card" style="--hero-image:'
        + image_css
        + '"><div class="selected-content">'
        + '<span class="kicker">CURRENT SIGNAL</span>'
        + '<div class="selected-title">'
        + html.escape(str(row["name"]))
        + '</div><div class="meta">'
        + meta_html
        + '</div><div>'
        + genres_html(row["genre"], 8)
        + '</div><p style="color:#aeb4c5;line-height:1.58;max-width:680px;margin:13px 0 0">'
        + synopsis
        + '</p></div></div>'
    )


def section_header(kicker, title, subtitle):
    st.markdown(
        f'<div class="section-kicker">{html.escape(kicker)}</div>'
        f'<div class="section-title">{html.escape(title)}</div>'
        f'<div class="section-sub">{html.escape(subtitle)}</div>',
        unsafe_allow_html=True,
    )


def display_title(name):
    return TITLE_ALIASES.get(str(name), str(name))


def artwork_status_note(ids):
    if not st.session_state.get("live_art", True):
        return
    ready = artwork.ready_count(ids)
    pending = artwork.pending_count(ids)
    if pending:
        st.caption(f"Artwork is loading quietly in the background · {ready}/{len(ids)} ready")


def render_selected_feature(row):
    anime_id = int(row["anime_id"])
    if st.session_state.get("live_art", True):
        artwork.request([anime_id])

    needs_poll = (
        st.session_state.get("live_art", True)
        and artwork.state(anime_id) in {"pending", "missing"}
    )

    @st.fragment(run_every="900ms" if needs_poll else None)
    def _hero_fragment():
        if st.session_state.get("live_art", True):
            artwork.request([anime_id])
            live = artwork.get(anime_id)
            state = artwork.state(anime_id)
        else:
            live = {}
            state = "disabled"

        st.markdown(selected_html(row, live), unsafe_allow_html=True)

        if state == "pending":
            st.caption("✦ Hero artwork and synopsis are loading in the background.")
        elif state == "cooldown":
            st.caption("Artwork service is retrying later; the local recommendation engine is unaffected.")

        if needs_poll and artwork.state(anime_id) not in {"pending", "missing"}:
            st.rerun()

    _hero_fragment()


def use_as_seed(name):
    # Queue the change so widget state is updated before the selectbox is
    # instantiated on the next run (avoids Streamlit widget-state conflicts).
    st.session_state["next_seed"] = name
    st.session_state["nav"] = "✦ Recommend"


# ============================================================
# ARTWORK FRAGMENTS
# ============================================================

def render_card_grid(items, *, fragment_key, details=True, columns=3):
    """
    items: list of dictionaries:
      {"index": int, "match": optional, "rank": optional, "reason": optional}
    """
    ids = [int(df.iloc[item["index"]]["anime_id"]) for item in items]
    if st.session_state.get("live_art", True):
        artwork.request(ids)

    needs_poll = (
        st.session_state.get("live_art", True)
        and artwork.ready_count(ids) < len(ids)
        and artwork.pending_count(ids) > 0
    )

    @st.fragment(run_every="900ms" if needs_poll else None)
    def _grid():
        if st.session_state.get("live_art", True):
            artwork.request(ids)

        for start in range(0, len(items), columns):
            chunk = items[start:start + columns]
            cols = st.columns(columns)
            for col, item in zip(cols, chunk):
                row = df.iloc[item["index"]]
                state = artwork.state(row["anime_id"]) if st.session_state.get("live_art", True) else "disabled"
                live = artwork.get(row["anime_id"]) if st.session_state.get("live_art", True) else {}
                loading = state in {"pending", "missing"}

                with col:
                    st.markdown(
                        card_html(
                            row,
                            live,
                            loading=loading,
                            match=item.get("match"),
                            rank=item.get("rank"),
                            reason=item.get("reason"),
                        ),
                        unsafe_allow_html=True,
                    )
                    if details:
                        with st.expander("Details"):
                            st.write(f"**Genres:** {row['genre'] or 'Unknown'}")
                            st.write(f"**Rating:** {safe_rating(row['rating'])}")
                            st.write(f"**Members:** {human_members(row['members'])}")
                            if live.get("synopsis"):
                                st.write(live["synopsis"])
                            if live.get("url"):
                                st.link_button("Open anime page ↗", live["url"], width="stretch")
            st.write("")

        if st.session_state.get("live_art", True):
            ready = artwork.ready_count(ids)
            pending = artwork.pending_count(ids)
            if pending:
                st.caption(f"✦ Loading artwork in the background · {ready}/{len(ids)} ready")
            elif ready < len(ids):
                st.caption(
                    "Some older/obscure entries don't currently have retrievable artwork. "
                    "They use a designed SUGOI Archive card instead."
                )

        # Stop automatic polling once this page's work is complete.
        if needs_poll and artwork.pending_count(ids) == 0:
            st.rerun()

    _grid()


# ============================================================
# SIDEBAR
# ============================================================

with st.sidebar:
    st.markdown('<div class="sidebar-brand">⛩️ SUGOI//RECS</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="sidebar-muted">Anime discovery for the “what do I watch next?” problem.</div>',
        unsafe_allow_html=True,
    )
    st.divider()

    if "live_art" not in st.session_state:
        # Useful for travel/offline use and deterministic local QA:
        #   set SUGOI_OFFLINE=1
        st.session_state["live_art"] = os.environ.get("SUGOI_OFFLINE") != "1"
    live_art = st.toggle(
        "Load poster artwork",
        key="live_art",
        persist_state="session",
        help="Artwork loads in background fragments. Core recommendations always run locally.",
    )

    variety = st.slider(
        "Recommendation variety",
        0.0, 1.0, 0.68, 0.05,
        help="Higher values reduce sequel/franchise repetition while preserving relevance.",
    )
    type_filter = st.selectbox(
        "Recommend format", ["All"] + engine.types,
        key="recommend_type", persist_state="session",
    )
    min_rating = st.slider(
        "Recommend minimum rating", 0.0, 9.0, 0.0, 0.5,
        key="recommend_min_rating", persist_state="session",
    )

    st.divider()
    st.markdown(
        f'<div class="mini-stats">'
        f'<div class="mini-stat"><div class="mini-label">Titles</div><div class="mini-value">{engine.title_count:,}</div></div>'
        f'<div class="mini-stat"><div class="mini-label">Genres</div><div class="mini-value">{len(engine.genres)}</div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    if artwork.pending_count():
        st.caption(f"Artwork queue: {artwork.pending_count()} loading")

    if st.button("↻ Retry missing artwork", width="stretch"):
        artwork.retry_now()
        st.toast("Artwork retries unlocked.")

    st.caption(
        "Recommendations, Discover, Compare and Taste Lab work from the local dataset. "
        "Artwork/synopsis enrichment is optional."
    )


# ============================================================
# HERO + NAV
# ============================================================

st.markdown(
    f"""
<div class="hero">
  <span class="kicker">ANIME DISCOVERY ENGINE</span>
  <div class="hero-title"><span class="gradient-text">Your watchlist shouldn't stop at the obvious picks.</span></div>
  <div class="hero-copy">
    Start with one anime you genuinely like. SUGOI maps its genre DNA, format, rating and audience signals,
    filters weak matches, and surfaces the titles actually worth considering next — from obvious hits to
    strong deeper cuts.
  </div>
  <div class="stat-row">
    <span class="stat-pill">{engine.title_count:,} titles indexed</span>
    <span class="stat-pill">High-confidence filtering</span>
    <span class="stat-pill">Diversity-aware ranking</span>
    <span class="stat-pill">Mood discovery</span>
    <span class="stat-pill">Head-to-head comparison</span>
  </div>
</div>
""",
    unsafe_allow_html=True,
)

NAV_OPTIONS = ["✦ Recommend", "◈ Discover", "⇄ Compare", "⌁ Taste Lab"]
if st.session_state.get("nav") not in NAV_OPTIONS:
    st.session_state["nav"] = NAV_OPTIONS[0]

nav = st.segmented_control(
    "Navigation",
    NAV_OPTIONS,
    key="nav",
    required=True,
    width="stretch",
    label_visibility="collapsed",
)


# ============================================================
# RECOMMEND
# ============================================================

if nav == "✦ Recommend":
    section_header(
        "START WITH A SIGNAL",
        "Tell us one anime you already like",
        "The engine ranks against the full local catalog, rejects weak candidates, then shows the strongest matches first.",
    )

    def surprise_pick():
        pool = df[(df["rating"] >= 7.4) & (df["members"] >= 5000)]
        if len(pool):
            st.session_state["next_seed"] = pool.sample(1).iloc[0]["name"]

    if st.session_state.get("next_seed") in engine.name_to_index:
        queued = st.session_state.pop("next_seed")
        st.session_state["selected_anime"] = queued
        st.session_state["anime_selector"] = queued

    left, right = st.columns([5, 1.25], vertical_alignment="bottom")
    with left:
        default_name = st.session_state.get("selected_anime", "One Punch Man")
        if default_name not in engine.name_to_index:
            default_name = engine.names[0]

        if st.session_state.get("anime_selector") not in engine.name_to_index:
            st.session_state["anime_selector"] = default_name
        selected_name = st.selectbox(
            "Anime",
            engine.names,
            key="anime_selector",
            format_func=display_title,
            persist_state="session",
            label_visibility="collapsed",
        )
        st.session_state["selected_anime"] = selected_name

    with right:
        st.button("🎲 Surprise me", width="stretch", on_click=surprise_pick)

    selected_idx = engine.index_for_name(st.session_state.get("selected_anime", selected_name))
    selected_row = df.iloc[selected_idx]

    render_selected_feature(selected_row)

    action_col, note_col = st.columns([1.45, 4.55], vertical_alignment="center")
    with action_col:
        generate = st.button("⚡ Generate my picks", width="stretch", type="primary")
    with note_col:
        st.caption("Match % is a query-relative confidence indicator, not a probability that you'll like the show.")

    signature = (
        selected_idx,
        round(float(variety), 2),
        type_filter,
        float(min_rating),
    )

    if (
        generate
        or "recommendations" not in st.session_state
        or st.session_state.get("rec_signature") != signature
    ):
        st.session_state["recommendations"] = engine.recommend(
            selected_idx,
            count=36,
            variety=variety,
            type_filter=type_filter,
            min_rating=min_rating,
        )
        st.session_state["rec_signature"] = signature
        st.session_state["visible_recs"] = 6

    recs = st.session_state.get("recommendations", [])
    if not recs:
        st.warning("No high-confidence matches survived the current filters. Try All formats or lower the minimum rating.")
    else:
        visible = min(int(st.session_state.get("visible_recs", 6)), len(recs))
        section_header(
            "CURATED FOR YOU",
            "High-confidence matches",
            f"Showing {visible} of {len(recs)} relevant matches. Results stay ordered from strongest to weaker confidence; the engine never pads the list just to hit a quota.",
        )

        visible_items = recs[:visible]
        render_card_grid(visible_items, fragment_key=f"recs_{selected_idx}_{visible}", details=True, columns=3)

        if visible < len(recs):
            c1, c2, c3 = st.columns([1.1, 1, 1.1])
            with c2:
                if st.button(
                    f"View more · {len(recs) - visible} remaining",
                    key="view_more_recs",
                    width="stretch",
                ):
                    st.session_state["visible_recs"] = min(visible + 6, len(recs))
                    st.rerun()
        elif len(recs) > 6:
            st.caption(f"✓ End of the {len(recs)} high-confidence matches for this query.")

        # Taste DNA from the current pool.
        genre_scores = {}
        for item in recs[: min(18, len(recs))]:
            row = df.iloc[item["index"]]
            weight = item["match"] / 100
            for genre in clean_genres(row["genre"]):
                genre_scores[genre] = genre_scores.get(genre, 0) + weight

        for genre in clean_genres(selected_row["genre"]):
            genre_scores[genre] = genre_scores.get(genre, 0) + 1.35

        top = sorted(genre_scores.items(), key=lambda x: x[1], reverse=True)[:9]
        if top:
            section_header(
                "SIGNAL BREAKDOWN",
                "Taste DNA for this session",
                "The genre signals that are doing the most work behind your current recommendation set.",
            )
            fig = go.Figure(
                go.Bar(
                    x=[v for _, v in top][::-1],
                    y=[g for g, _ in top][::-1],
                    orientation="h",
                    marker=dict(
                        color=[v for _, v in top][::-1],
                        colorscale=[[0, "#6f53ff"], [0.55, "#c24cff"], [1, "#ff4f9b"]],
                    ),
                    hovertemplate="%{y}: %{x:.2f}<extra></extra>",
                )
            )
            fig.update_layout(
                height=340,
                margin=dict(l=15, r=18, t=10, b=15),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font=dict(color="#b7bece", family="DM Sans"),
                xaxis=dict(showgrid=False, showticklabels=False, zeroline=False),
                yaxis=dict(showgrid=False),
                showlegend=False,
            )
            st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


# ============================================================
# DISCOVER
# ============================================================

elif nav == "◈ Discover":
    section_header(
        "NO STARTING TITLE REQUIRED",
        "Pick a vibe, not a title",
        "Explore the catalog by mood and genre. The ranking still rewards relevance and quality, while franchise repetition is capped.",
    )

    vibe_names = list(VIBES.keys())
    if st.session_state.get("discover_vibe") not in vibe_names:
        st.session_state["discover_vibe"] = vibe_names[1]

    # 12 presets, 4 per row.
    for start in range(0, len(vibe_names), 4):
        cols = st.columns(4)
        for col, vibe in zip(cols, vibe_names[start:start + 4]):
            with col:
                info = VIBES[vibe]
                st.markdown(
                    f'<div class="vibe-card"><div class="vibe-name">{html.escape(vibe)}</div>'
                    f'<div class="vibe-copy">{html.escape(info["copy"])}</div></div>',
                    unsafe_allow_html=True,
                )
                if st.button("Explore", key=f"vibe_btn_{vibe}", width="stretch"):
                    st.session_state["discover_vibe"] = vibe
                    st.session_state["discover_visible"] = 12
                    st.rerun()

    st.write("")
    selected_vibe = st.session_state["discover_vibe"]
    vibe_info = VIBES[selected_vibe]

    custom_on = st.toggle(
        "Build a custom vibe", value=False, key="custom_vibe_on",
        persist_state="session",
    )
    if custom_on:
        custom_genres = st.multiselect(
            "Choose up to 4 genres",
            engine.genres,
            default=vibe_info["genres"][:2],
            max_selections=4,
            key="custom_vibe_genres",
            persist_state="session",
        )
        active_genres = custom_genres or vibe_info["genres"]
        active_label = "Custom vibe"
    else:
        active_genres = vibe_info["genres"]
        active_label = selected_vibe

    f1, f2, f3 = st.columns([1, 1, 1])
    with f1:
        discover_sort = st.selectbox(
            "Discovery ranking",
            ["Best overall", "Hidden gems", "Highest rated", "Most popular"],
            key="discover_sort",
            persist_state="session",
        )
    with f2:
        discover_type = st.selectbox(
            "Format", ["All"] + engine.types, key="discover_type",
            persist_state="session",
        )
    with f3:
        discover_min = st.slider(
            "Minimum rating", 0.0, 9.0, 6.0, 0.5, key="discover_min",
            persist_state="session",
        )

    discover_signature = (
        tuple(active_genres),
        discover_sort,
        discover_type,
        discover_min,
    )
    if st.session_state.get("discover_signature") != discover_signature:
        st.session_state["discover_signature"] = discover_signature
        st.session_state["discover_visible"] = 12

    pool = engine.discover(
        active_genres,
        count=36,
        sort_mode=discover_sort,
        type_filter=discover_type,
        min_rating=discover_min,
    )

    section_header(
        "CURRENT VIBE",
        active_label,
        f"{', '.join(active_genres)} · {len(pool)} strong catalog picks available with the current filters.",
    )

    if not pool:
        st.info("Nothing survived those discovery filters. Lower the rating floor or choose a broader vibe.")
    else:
        visible = min(st.session_state.get("discover_visible", 12), len(pool))
        items = [{"index": idx, "rank": rank} for rank, idx in enumerate(pool[:visible], start=1)]
        render_card_grid(items, fragment_key=f"discover_{hash(discover_signature)}_{visible}", details=True, columns=3)

        if visible < len(pool):
            c1, c2, c3 = st.columns([1.1, 1, 1.1])
            with c2:
                if st.button(
                    f"Explore more · {len(pool) - visible} remaining",
                    key="discover_more",
                    width="stretch",
                ):
                    st.session_state["discover_visible"] = min(visible + 6, len(pool))
                    st.rerun()


# ============================================================
# COMPARE
# ============================================================

elif nav == "⇄ Compare":
    section_header(
        "HEAD-TO-HEAD",
        "Compare two anime properly",
        "Not just a single compatibility number: compare genre DNA, rating, audience size, format, episode count and semantic similarity side by side.",
    )

    ca, cb = st.columns(2)
    with ca:
        a_default = "Naruto" if "Naruto" in engine.name_to_index else engine.names[0]
        a_name = st.selectbox(
            "Anime A",
            engine.names,
            index=engine.index_for_name(a_default),
            key="compare_a",
            format_func=display_title,
            persist_state="session",
        )
    with cb:
        b_default = "Death Note" if "Death Note" in engine.name_to_index else engine.names[1]
        b_name = st.selectbox(
            "Anime B",
            engine.names,
            index=engine.index_for_name(b_default),
            key="compare_b",
            format_func=display_title,
            persist_state="session",
        )

    ai, bi = engine.index_for_name(a_name), engine.index_for_name(b_name)
    ar, br = df.iloc[ai], df.iloc[bi]

    if ai == bi:
        st.warning("Choose two different anime to get a meaningful comparison.")
    else:
        comp = engine.compare(ai, bi)

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Compatibility", f"{comp['compatibility']}%")
        m2.metric("Shared genres", len(comp["shared_genres"]))
        m3.metric("Rating gap", f"{comp['rating_gap']:.2f}")
        m4.metric("Audience gap", f"{comp['audience_gap']:,}")

        st.markdown(
            f'<div class="compare-summary"><div class="compare-big">{html.escape(comp["relationship"])}</div>'
            f'<div class="compare-copy">{html.escape(comp["relationship_copy"])}</div></div>',
            unsafe_allow_html=True,
        )
        st.write("")

        compare_items = [{"index": ai}, {"index": bi}]
        render_card_grid(compare_items, fragment_key=f"compare_{ai}_{bi}", details=True, columns=2)

        # Core facts table.
        facts = pd.DataFrame(
            {
                "Metric": ["Rating", "Format", "Episodes", "Members", "Genre count"],
                a_name: [
                    safe_rating(ar["rating"]),
                    ar["type"] or "Unknown",
                    safe_episodes(ar["episodes"]),
                    f"{int(ar['members']):,}",
                    str(len(clean_genres(ar["genre"]))),
                ],
                b_name: [
                    safe_rating(br["rating"]),
                    br["type"] or "Unknown",
                    safe_episodes(br["episodes"]),
                    f"{int(br['members']):,}",
                    str(len(clean_genres(br["genre"]))),
                ],
            }
        )
        st.dataframe(facts, width="stretch", hide_index=True)

        # Genre DNA.
        shared = comp["shared_genres"]
        only_a = comp["only_a"]
        only_b = comp["only_b"]

        st.markdown(
            '<div class="dna-row">'
            '<div class="dna-box"><div class="section-kicker">ONLY IN A</div>'
            + (genres_html(", ".join(only_a), 12) if only_a else '<span style="color:#747c90">No unique genre labels</span>')
            + '</div><div class="dna-center">⇄</div><div class="dna-box"><div class="section-kicker">ONLY IN B</div>'
            + (genres_html(", ".join(only_b), 12) if only_b else '<span style="color:#747c90">No unique genre labels</span>')
            + '</div></div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            '<div class="dna-box"><div class="section-kicker">SHARED DNA</div>'
            + (genres_html(", ".join(shared), 14) if shared else '<span style="color:#747c90">No shared genre labels</span>')
            + '</div>',
            unsafe_allow_html=True,
        )

        st.write("")
        verdicts = []
        if float(ar["rating"]) > float(br["rating"]):
            verdicts.append(f"⭐ **{a_name}** has the higher dataset rating.")
        elif float(br["rating"]) > float(ar["rating"]):
            verdicts.append(f"⭐ **{b_name}** has the higher dataset rating.")
        else:
            verdicts.append("⭐ Their dataset ratings are tied.")

        if int(ar["members"]) > int(br["members"]):
            verdicts.append(f"👥 **{a_name}** has the larger recorded audience.")
        else:
            verdicts.append(f"👥 **{b_name}** has the larger recorded audience.")

        ea, eb = comp["episodes_a"], comp["episodes_b"]
        if ea and eb and ea != eb:
            shorter = a_name if ea < eb else b_name
            verdicts.append(f"⏱️ **{shorter}** is the shorter TV commitment by episode count.")

        verdicts.append(f"🧬 Direct content-vector similarity: **{comp['semantic'] * 100:.1f}%**.")
        st.markdown("  \n".join(verdicts))

        b1, b2, spacer = st.columns([1, 1, 2])
        with b1:
            st.button(
                f"Recommend from {a_name[:18]}",
                key="seed_a",
                width="stretch",
                on_click=use_as_seed,
                args=(a_name,),
            )
        with b2:
            st.button(
                f"Recommend from {b_name[:18]}",
                key="seed_b",
                width="stretch",
                on_click=use_as_seed,
                args=(b_name,),
            )


# ============================================================
# TASTE LAB
# ============================================================

elif nav == "⌁ Taste Lab":
    section_header(
        "DATA PLAYGROUND",
        "Explore the library",
        "Search, filter and inspect the local catalog directly. This section never waits for artwork APIs, so it stays fast even while another page is loading posters.",
    )

    r1c1, r1c2 = st.columns([1.5, 1])
    with r1c1:
        lab_search = st.text_input(
            "Search title", placeholder="Try: Naruto, Gundam, Gintama…",
            key="lab_search", persist_state="session",
        )
    with r1c2:
        lab_sort = st.selectbox(
            "Sort",
            ["Highest rated", "Most popular", "Shortest first", "Longest first", "Title A–Z"],
            key="lab_sort",
            persist_state="session",
        )

    r2c1, r2c2, r2c3 = st.columns([1.3, 1, 1])
    with r2c1:
        lab_genres = st.multiselect(
            "Genres (must include all)", engine.genres, max_selections=4,
            key="lab_genres", persist_state="session",
        )
    with r2c2:
        lab_types = st.multiselect(
            "Formats", engine.types, key="lab_types", persist_state="session",
        )
    with r2c3:
        lab_rating = st.slider(
            "Rating range", 0.0, 10.0, (6.0, 10.0), 0.1,
            key="lab_rating", persist_state="session",
        )

    min_members_options = {
        "Any audience": 0,
        "1K+": 1_000,
        "10K+": 10_000,
        "50K+": 50_000,
        "100K+": 100_000,
        "500K+": 500_000,
    }
    c_a, c_b = st.columns([1, 2])
    with c_a:
        members_label = st.selectbox(
            "Minimum members", list(min_members_options.keys()),
            key="lab_members", persist_state="session",
        )
    with c_b:
        lab_show = st.slider(
            "Rows to show", 10, 100, 30, 10,
            key="lab_show", persist_state="session",
        )

    filtered = engine.library_filter(
        search=lab_search,
        genres=lab_genres,
        types=lab_types,
        rating_range=lab_rating,
        min_members=min_members_options[members_label],
        sort_mode=lab_sort,
    )

    if filtered.empty:
        st.info("No anime match those filters.")
    else:
        avg_rating = filtered["rating"].replace(0, np.nan).mean()
        median_eps = filtered["episodes_num"].median()
        total_members = int(filtered["members"].sum())

        s1, s2, s3, s4 = st.columns(4)
        s1.metric("Matching titles", f"{len(filtered):,}")
        s2.metric("Average rating", f"{avg_rating:.2f}" if not pd.isna(avg_rating) else "N/A")
        s3.metric("Median episodes", f"{int(median_eps)}" if not pd.isna(median_eps) else "N/A")
        s4.metric("Audience sum", human_members(total_members))

        shown = filtered.head(lab_show).copy()
        table = shown[["name", "type", "episodes", "rating", "members", "genre"]].copy()
        table.columns = ["Anime", "Type", "Episodes", "Rating", "Members", "Genres"]

        st.dataframe(
            table,
            width="stretch",
            hide_index=True,
            column_config={
                "Rating": st.column_config.ProgressColumn(
                    "Rating", min_value=0.0, max_value=10.0, format="%.2f"
                ),
                "Members": st.column_config.NumberColumn("Members", format="%d"),
            },
        )
        st.caption(f"Showing {min(lab_show, len(filtered))} of {len(filtered):,} matching titles.")

        # Charts use the full filtered population, not only visible rows.
        chart_left, chart_right = st.columns(2)

        with chart_left:
            ratings = filtered.loc[filtered["rating"] > 0, "rating"]
            hist = go.Figure(
                go.Histogram(
                    x=ratings,
                    nbinsx=22,
                    marker=dict(color="#9c6cff"),
                    hovertemplate="Rating %{x:.1f}<br>%{y} titles<extra></extra>",
                )
            )
            hist.update_layout(
                title="Rating distribution",
                height=320,
                margin=dict(l=25, r=20, t=45, b=30),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font=dict(color="#aeb5c7", family="DM Sans"),
                xaxis=dict(gridcolor="rgba(255,255,255,.05)"),
                yaxis=dict(gridcolor="rgba(255,255,255,.05)"),
            )
            st.plotly_chart(hist, width="stretch", config={"displayModeBar": False})

        with chart_right:
            counts = filtered["type"].replace("", "Unknown").value_counts().head(8)
            type_chart = go.Figure(
                go.Bar(
                    x=counts.values,
                    y=counts.index,
                    orientation="h",
                    marker=dict(color="#ff4fa3"),
                    hovertemplate="%{y}: %{x} titles<extra></extra>",
                )
            )
            type_chart.update_layout(
                title="Format mix",
                height=320,
                margin=dict(l=25, r=20, t=45, b=30),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font=dict(color="#aeb5c7", family="DM Sans"),
                xaxis=dict(gridcolor="rgba(255,255,255,.05)"),
                yaxis=dict(autorange="reversed", gridcolor="rgba(255,255,255,0)"),
            )
            st.plotly_chart(type_chart, width="stretch", config={"displayModeBar": False})


# ============================================================
# FOOTER
# ============================================================

st.markdown(
    """
<div style="text-align:center;color:#626b80;font-size:.72rem;padding:38px 0 10px">
  SUGOI//RECS · local recommendation engine · background artwork enrichment via AniList + Jikan + Kitsu
</div>
""",
    unsafe_allow_html=True,
)
