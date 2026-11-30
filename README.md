<div align="center">

<sub>スゴイ・レコメンド</sub>

# ⛩ SUGOI//RECS

### Your next anime, ranked with reasons.

**A local-first anime discovery engine that searches beyond the obvious picks.**

Choose one anime you genuinely like. SUGOI//RECS maps its content signals across
12,000+ titles, rejects weak matches, controls franchise repetition, and explains why
every recommendation earned its place.

<p>
  <a href="https://sugoi-recs-rishikesh.streamlit.app/">
    <img src="https://img.shields.io/badge/▶_ENTER_SUGOI%2F%2FRECS-LIVE_APP-ff4b81?style=for-the-badge&labelColor=171425" alt="Launch SUGOI RECS">
  </a>
  <a href="https://github.com/Rishikeshsanin/Sugoi-recs">
    <img src="https://img.shields.io/badge/VIEW_SOURCE-GITHUB-9b5cff?style=for-the-badge&logo=github&logoColor=white&labelColor=171425" alt="View source on GitHub">
  </a>
</p>

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-Cloud-FF4B4B?style=flat-square&logo=streamlit&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-TF--IDF-F7931E?style=flat-square&logo=scikitlearn&logoColor=white)
![License](https://img.shields.io/github/license/Rishikeshsanin/Sugoi-recs?style=flat-square&color=22c55e)
![Status](https://img.shields.io/badge/status-stable-8b5cf6?style=flat-square)

`12,017 titles` · `43 genres` · `4 discovery modes` · `explainable ranking`

</div>

---

<p align="center">
  <img src="./Screenshot%20%28518%29.png" alt="SUGOI RECS anime discovery home screen" width="100%">
</p>

## ✦ The signal

Anime catalogs are excellent at giving you **more**. SUGOI//RECS is built to give you
**better next choices**.

It combines content similarity, genre overlap, format, rating, audience signals, and
diversity-aware reranking to produce a focused recommendation set. Stronger adjusted
matches appear first; weaker results remain relevant; filler never gets promoted just
to complete a page.

> **The goal is not an endless feed. It is a shorter path to something worth watching.**

### What makes it different

- **Ranked with intent** — results descend from the strongest adjusted match to weaker,
  still-relevant recommendations.
- **Reasons, not mystery** — cards explain shared genres, format alignment, rating
  proximity, or strong content similarity.
- **Diversity without randomness** — reranking reduces duplicate-heavy franchise pages
  while protecting relevance.
- **No mandatory cloud backend** — the recommendation model and catalog run locally.
- **Artwork cannot break discovery** — online enrichment runs separately from the core
  recommendation experience.
- **Useful beyond recommendations** — mood discovery, comparison, and catalog analysis
  turn it into a complete anime exploration tool.

## ◈ Recommendation experience

<p align="center">
  <img src="./Screenshot%20%28519%29.png" alt="SUGOI RECS high-confidence anime recommendations" width="100%">
</p>

Each result includes its rank, a query-relative match score, rating, format, episode
count, genres, and a short explanation of the signals it shares with the selected
anime.

> **Important:** Match % is a relative ranking indicator for the current query—not a
> probability that a person will enjoy the anime.

## 四 The four modes

| Mode | What it does | Best for |
|---|---|---|
| **✦ Recommend** | Starts from one anime and returns up to 36 relevance-gated, diversity-aware matches. | “I loved this—what next?” |
| **◈ Discover** | Explores 12 curated moods or a custom genre mix without requiring a starting title. | “I know the vibe, not the name.” |
| **⇄ Compare** | Places two anime side by side across semantic similarity, genre DNA, format, rating, episodes, and audience. | “How similar are these really?” |
| **⌁ Taste Lab** | Searches and filters the full catalog with rating, genre, format, popularity, sorting, and analytical summaries. | “Let me explore the data myself.” |

### Curated discovery signals

`Adrenaline` · `Dark & cerebral` · `Romance` · `Chaos comedy` · `Otherworldly` ·
`Future shock` · `Cozy & healing` · `Mind games` · `Sports rush` ·
`Nightmare fuel` · `Historical` · `Character drama`

## ⚡ How ranking works

SUGOI//RECS is a transparent **content-based recommendation system**. It does not call
an LLM to invent recommendations and it does not simply sort a popularity chart.

```mermaid
flowchart LR
    A["Selected anime"] --> B["Tags + genres + format"]
    B --> C["TF-IDF vectors"]
    C --> D["Cosine similarity"]
    D --> E["Adaptive relevance gates"]
    E --> F["Quality + audience signals"]
    F --> G["Diversity-aware reranking"]
    G --> H["Ordered, explainable matches"]
```

### Ranking stages

1. **Signal construction** — tags, genres, and format are combined into model text.
2. **Vectorization** — TF-IDF with unigram and bigram features creates a sparse vector
   representation for every title.
3. **Similarity** — cosine similarity measures closeness to the selected anime.
4. **Candidate quality** — rating and audience signals refine the base relevance score.
5. **Adaptive gates** — weak semantic matches and misleading genre overlaps are removed.
6. **Diversity control** — redundancy and franchise penalties prevent the first page
   from becoming a wall of near-identical sequels and specials.
7. **Final ordering** — eligible picks are sorted by their adjusted selection score and
   converted into a query-relative display percentage.

<details>
<summary><strong>Why the score is explainable</strong></summary>

The system can identify concrete reasons for each recommendation because its ranking
uses inspectable catalog features. A result can cite shared genres, the same anime
format, a similar audience rating, or very strong content similarity. The displayed
percentage is normalized within the selected recommendation pool so it should be read
as relative confidence, not personal-liking probability.

</details>

## 🖼 Artwork without blocking the experience

The local recommendation engine is the main system. Artwork and synopsis enrichment
are optional background enhancements requested only for currently visible cards.

```mermaid
flowchart LR
    A["Visible cards"] --> B["AniList batch lookup"]
    B -->|"Unavailable / missing"| C["Jikan MAL-ID fallback"]
    C -->|"Still unresolved"| D["Kitsu title search"]
    D --> E["Strict title validation"]
    E -->|"Safe match"| F["Poster + metadata cache"]
    E -->|"No safe match"| G["Designed archive card"]
```

- AniList requests are batched for visible recommendation pages.
- Jikan provides an individual MyAnimeList-ID fallback.
- Kitsu is accepted only after exact or near-exact title validation, reducing sequel,
  remake, and same-franchise poster mix-ups.
- Successful metadata is cached at runtime.
- Temporary service failures are retriable and are never treated as permanent misses.
- If every service is unavailable, the interface remains usable with local fallback
  cards.

## 🌐 Live deployment

The stable application is deployed on Streamlit Community Cloud:

### **[sugoi-recs-rishikesh.streamlit.app](https://sugoi-recs-rishikesh.streamlit.app/)**

The hosted app includes the same recommendation engine, 12 curated discovery moods,
comparison tools, Taste Lab, API fallback chain, and local catalog as the downloadable
version. On an inactive Streamlit deployment, the first visit may take a moment while
the app wakes up.

## 🛠 Run locally

### Windows — one click

1. Install [Python 3.10 or newer](https://www.python.org/downloads/).
2. Clone or download this repository.
3. Double-click `RUN_SUGOI.bat`.
4. Keep the launcher window open while using the app.

The launcher creates `.venv`, installs the dependencies, and starts Streamlit. Later
launches reuse the environment.

### Windows — terminal

```powershell
git clone https://github.com/Rishikeshsanin/Sugoi-recs.git
cd Sugoi-recs

py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

### macOS / Linux

```bash
git clone https://github.com/Rishikeshsanin/Sugoi-recs.git
cd Sugoi-recs

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

The local URL is normally `http://localhost:8501`.

## ☾ Offline mode

Recommendations, Discover, Compare, and Taste Lab use the bundled catalog and remain
available without the artwork services. To explicitly disable online enrichment in
PowerShell:

```powershell
$env:SUGOI_OFFLINE = "1"
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Unavailable posters become designed genre-colored archive cards rather than broken
images or permanently loading placeholders.

## 技 Tech stack

| Technology | Role |
|---|---|
| [Python](https://www.python.org/) | Application and recommendation logic |
| [Streamlit](https://streamlit.io/) | Interactive interface and cloud deployment |
| [pandas](https://pandas.pydata.org/) | Catalog cleaning, filtering, and exploration |
| [NumPy](https://numpy.org/) | Numerical scoring operations |
| [scikit-learn](https://scikit-learn.org/) | TF-IDF vectorization and cosine similarity |
| [Plotly](https://plotly.com/python/) | Taste Lab analytical visualizations |
| [Requests](https://requests.readthedocs.io/) | Optional API enrichment |

## Project map

```text
Sugoi-recs/
├── app.py                 # Streamlit UI, fragments, navigation and state
├── sugoi_core.py          # Recommendation, discovery, comparison and filtering
├── artwork_service.py     # Background API fallback and metadata cache
├── anime_df.pkl           # Bundled local catalog snapshot
├── requirements.txt       # Runtime dependencies
├── RUN_SUGOI.bat          # Windows one-click launcher
├── run_sugoi.ps1          # PowerShell launcher implementation
├── QA_REPORT.md           # Validation evidence and tested scenarios
├── Screenshot (518).png   # Main discovery interface
├── Screenshot (519).png   # High-confidence recommendation results
├── LICENSE
└── README.md
```

## API and website credits

The APIs below are used only for optional online enrichment.

### [AniList](https://anilist.co/)

- Documentation: [docs.anilist.co](https://docs.anilist.co/)
- GraphQL endpoint: `https://graphql.anilist.co`
- Role in SUGOI//RECS: primary batched artwork and metadata lookup

### [Jikan](https://jikan.moe/)

- Documentation: [docs.api.jikan.moe](https://docs.api.jikan.moe/)
- REST base URL: `https://api.jikan.moe/v4`
- Underlying website: [MyAnimeList](https://myanimelist.net/)
- Role in SUGOI//RECS: individual MyAnimeList-ID fallback

Jikan is an unofficial, read-only MyAnimeList API and is not affiliated with
MyAnimeList.

### [Kitsu](https://kitsu.io/)

- Documentation: [Kitsu JSON:API](https://hummingbird-me.github.io/api-docs/)
- JSON:API base URL: `https://kitsu.io/api/edge`
- Role in SUGOI//RECS: final title-validated artwork and metadata fallback

## Data note

The bundled catalog is a static local snapshot. It may not contain every recent anime
release, and its ratings or audience figures should not be interpreted as live values.
AniList, Jikan, and Kitsu enrich visible entries at runtime; they are not represented
as the source of the bundled recommendation dataset.

## 🧪 Quality assurance

SUGOI//RECS has been validated across recommendation quality, application state, live
artwork behavior, and offline resilience.

- 12,017 catalog rows, 12,015 unique titles, and 43 genres validated
- Descending match and adjusted relevance order checked
- Semantic and genre relevance gates checked across major seed titles
- View More tested from 6 through 36 recommendations without pool reordering
- All 12 discovery moods and custom genre discovery tested
- Compare and recommend-from-comparison paths tested
- Taste Lab filters, sorts, metrics, and state preservation tested
- Complete network failure tested without breaking local features
- Live artwork stress-tested at 6, 12, and 18 visible cards
- Desktop and narrower browser layouts inspected

Read the complete [`QA_REPORT.md`](QA_REPORT.md).

## Project status

> **Stable · deployed · actively maintained**

The core recommendation engine, all four exploration modes, artwork fallbacks, offline
behavior, Windows launcher, QA coverage, and public Streamlit deployment are complete.

## Roadmap

- [x] Local content-based recommendation engine
- [x] Relevance and diversity-aware reranking
- [x] Human-readable recommendation reasons
- [x] Twelve mood-based discovery paths
- [x] Custom vibe discovery
- [x] Head-to-head anime comparison
- [x] Taste Lab catalog explorer
- [x] Three-stage artwork fallback pipeline
- [x] Offline-safe core experience
- [x] Windows one-click launcher
- [x] Public Streamlit deployment
- [ ] On-demand local poster-file cache
- [ ] Multi-anime taste profiles
- [ ] Watchlist import and export
- [ ] “Not interested” feedback signal
- [ ] Seasonal catalog refresh pipeline
- [ ] Automated GitHub Actions test suite

## Contributing

Ideas, bug reports, and focused pull requests are welcome.

1. Fork the repository.
2. Create a branch: `git checkout -b feature/your-feature`.
3. Keep ranking behavior deterministic and explainable.
4. Verify local and offline behavior.
5. Include before/after screenshots for interface changes.
6. Open a pull request with a clear description of the user impact.

## License

The original source code in this repository is available under the
[MIT License](LICENSE).

Third-party anime names, artwork, descriptions, and metadata are supplied by their
respective services and rights holders and are not covered by this repository's code
license.

## Disclaimer

SUGOI//RECS is an independent, fan-made project. It is not affiliated with, endorsed
by, or sponsored by AniList, MyAnimeList, Jikan, Kitsu, any anime publisher, studio,
or rights holder.

---

<div align="center">

### 次に観る一本を、もっとスマートに。

**Stronger signals. Less scrolling.**

Built by [Rishikesh Sanin](https://github.com/Rishikeshsanin) for anime fans who want
a reason behind the recommendation.

<a href="https://sugoi-recs-rishikesh.streamlit.app/">Launch app</a>
·
<a href="https://github.com/Rishikeshsanin/Sugoi-recs/issues">Report an issue</a>
·
<a href="#-sugoirecs">Back to top</a>

</div>
