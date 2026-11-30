# ANIME SUGIO · 2.0 development

Independent upgrade of [Sugoi-recs](https://github.com/Rishikeshsanin/Sugoi-recs) at exact source commit `635c455d6a1a927d40bd154ce8502f18cf272ed4`. All 14 original file hashes verified at import commit `fe14a47d788fb40f06fde14e31fb59c4b0108c0e`. Original repo and deployment untouched. Legacy app and historical QA remain for comparison, not v2 acceptance.

## Run the new product locally

**Windows:** install Python 3.12 and double-click `RUN_SUGIO_V2.bat`. It creates an isolated environment, installs exact runtime package versions, imports the pinned open catalog once, enables optional loopback-only accounts and runs on http://127.0.0.1:8000. The original `RUN_SUGOI.bat` is intentionally preserved for legacy Streamlit only.

**Linux/macOS:** run `sh run_v2.sh` with Python 3.12 available, or:

```sh
python -m venv .venv-v2
# Activate the environment for your OS.
python -m pip install -r requirements-runtime.lock.txt
python tools/import_open_catalog.py
python -m uvicorn sugio.api:app --host 127.0.0.1 --port 8000
```

The default runtime accepts only CSV; it uses the newer attributed catalog if present. The legacy regression catalog can be explicitly converted with `python tools/convert_catalog.py` in a disposable environment, then selected via `SUGIO_CATALOG=data/catalog.csv`. Legacy Streamlit and source snapshot are preserved, but not used by the new production-candidate container. Do not expose local accounts publicly.

## Implemented in this iteration

Independent responsive browser UI, FastAPI, CPU-only multi-seed TF-IDF discovery, stable catalog IDs, negative preferences, watched exclusions, episode filters, diversity-aware ranking, unnormalized similarity and reasons, catalog search/filter/pagination, curated moods, comparison, local guest library, episode progress, JSON import/export, taste statistics, adult genre exclusion (not a complete parental-control system). No third-party requests or artwork in v2 yet; original fallback artwork code retained but not invoked. No cloud account, streaming playback or fresh release claims. No GPU or paid API.

## Data and release gates

The copied catalog is static; original provenance, snapshot date and redistribution rights are unresolved. MIT covers original code, not third-party content. Do not publish a new commercial service until data/API rights are established. The explicit migration uses the pinned legacy pickle only inside disposable development/CI; do not accept arbitrary pickles. Dependency ranges are bounded but not fully locked; resolve and audit before release. CI runs migration, syntax and unit/API tests. Real-device/browser acceptance, quality benchmarks, current catalog ingestion, licensed artwork, authenticated multi-device sync, backups, monitoring, and load tests remain required. Scores are content similarity, not a probability.

See QA_REPORT.md for historical legacy evidence, not current v2 evidence.

Second iteration adds normalized title search, filter-before-candidate-cutoff, genuine descriptive genre taste metrics, native accessible details dialog, recommendation controls and Chromium smoke across 320/390/768/1366 widths. First CI 46480738562 converted 12,017 rows / 12,015 unique titles and passed 4 tests; second iteration requires fresh verification. No licensed poster provider enabled.

## Optional newer catalog (separate licensed source)

```sh
python tools/import_open_catalog.py
# Linux/macOS:
SUGIO_CATALOG=data/catalog-current.csv python -m uvicorn sugio.api:app --host 127.0.0.1 --port 8000
# PowerShell: set $env:SUGIO_CATALOG="data/catalog-current.csv" before starting uvicorn.
```

The pinned 2026-47 upstream snapshot is a separate ODbL/DbCL database, not a merge with legacy data. See [data/ATTRIBUTION.md](data/ATTRIBUTION.md). The new catalog has synonyms, first-release season/year, status, studio and related title IDs. No fake ratings, audience figures, exact episode schedules or unlicensed artwork. Current import and tests require fresh CI; no release claim.

Quality iteration: exact resolved version lock from green Chromium run 46481095516 (not a hash lock); request-body and ranking concurrency bounds; separate favorites and watch status, personal ratings, cross-tab sync and clear/export controls; comparison excludes missing signals; reproducible runner benchmark (not a user relevance study). Fresh CI required.

## Release-candidate container (local, no deployment)

```sh
docker build -t anime-sugio .
docker run --rm --cpus=2 --memory=768m -p 127.0.0.1:8000:8000 anime-sugio
```

The non-root image excludes legacy pickle, old artwork and test/browser dependencies. It imports only the pinned attributed catalog at build time; the API requires that catalog in production mode. The license, manifest and derived database are downloadable for source attribution and share-alike access. Browser app shell is cached for offline local library access only; API results and profile requests are not cached, so discovery still needs the local server. Installability on every platform is not yet verified. Full public-release security/license review remains required. Docker base version tag is not digest-pinned. No public deployment or shared infrastructure modification performed.

## Optional local-only accounts

Set `SUGIO_LOCAL_ACCOUNTS=1` before starting the local loopback server. Accounts are disabled by default and forcibly disabled in production mode. A private SQLite file under `data/private/` is ignored by Git; no cloud services, email or password recovery. Passwords use memory-hard scrypt, sessions use opaque hashed tokens and HttpOnly SameSite cookies, same-origin writes are required, and account library revisions prevent lost updates. Explicit Save persists the active account library; guest profile remains in localStorage and never uploads automatically. Account deletion revokes sessions. Export before deleting or discarding changes. This feature is not a managed production identity system; do not expose loopback accounts to a public network. Fresh API and browser tests required.

Cross-tab safety: account save, sign-out and delete require the immutable account ID in addition to the authenticated cookie; stale tabs cannot act on a replacement login. Revision conflicts preserve unsaved client state for export. SQLite local account storage is not enabled in production.

Smart discovery supports a bounded, inspectable prompt grammar, e.g. `Like Cowboy Bebop; under 30 episodes; without Romance`; optional time budget uses known episode duration only. Watch Together accepts 2–4 viewers with 1–6 exact titles each, balances mean and minimum content affinity, excludes seeds and explains per-viewer scores. No LLM or user identity is sent to third parties. Personal rating and favorite signals support explicit taste-based seed selection. Fresh API/real-catalog/browser verification required.

Integration decision: incorporated the independently green specialist Watch Together implementation from #2 / bec5bfc (exact group.py and group tests), replacing overlapping text-based group route with stable catalog-ID selection, time filters, equal-person weighting (65% weakest + 35% mean) and per-person meters. Smart Discovery and account fences retained. Source branch #2 preserved unchanged; fresh combined CI required.

## Public hobby preview (isolated Render service)

A `render.yaml` blueprint defines a new Docker service on the free plan in Singapore, health check `/api/health`, manual deployments only, no disks or database. It must be explicitly authorized in the owner's Render workspace; review existing shared free hours and outbound/build quotas before creating. No cloud accounts in this preview. Free instances sleep and are not a production SLA. The image uses one worker, one concurrent expensive ranking request in production, single-thread BLAS and bounded HTTP concurrency, honors PORT, and is tested in CI at 0.1 CPU/512 MiB. Actual deployed endpoint must be separately smoke-tested before announcing it live. Original archive artwork is CSS-only, not licensed anime posters.

Related Anime release timeline uses only attributed, untyped catalog relationships; stable IDs, names, year/season ordering, missing date disclosure, alternate title details and estimated viewing time. It does not infer sequel/prequel direction or claim canon order. External catalog links open only on user action; no external scraping.

`python -m tools.evaluate_related data/catalog-current.csv` measures Hit@24, Recall@24 and MRR@24 on 48 fixed-seed catalog-related-title retrieval cases against a genre-only baseline. The relationship metadata is used solely as the test label, not a ranking feature. The evaluation measures related-title retrieval, not user satisfaction, and does not claim a passing quality threshold. CI archives the per-seed report and runs a separate strict PyPI vulnerability scan of exact runtime pins.

## Hosted startup repair

Render logs showed the first `/api/health` request completed about 25 seconds after the shell loaded. Production now initializes the catalog during ASGI startup before accepting traffic, with exact readiness logged. The browser uses a single `/api/bootstrap` response for health, filters and first results; explicit loading, timeout, retry and local-library access replace the empty discovery screen. Correct PORT-aware Docker health check; no-cache shell assets and versioned service worker. Added injected-503 retry regression and one-shot public HTTPS Chromium test. No keepalive or quota bypass.

## Release center and catalog discovery refinements

Browse actual snapshot release periods and status counts, alphabetic/newest/shortest ordering, studio search and known-duration limits. Rating filters appear only for catalogs with observed ratings; unknown durations are excluded when a time limit is requested. Release status is snapshot-derived, not an exact live airing calendar. Existing API defaults and legacy behavior retained; fresh CI required.
