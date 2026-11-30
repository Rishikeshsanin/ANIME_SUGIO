# ANIME SUGIO development checkpoint

## Scope
Only Rishikeshsanin/ANIME_SUGIO was changed. Source Sugoi-recs main remained 635c455d6a1a927d40bd154ce8502f18cf272ed4; 14/14 source Git blob hashes matched at import fe14a47d788fb40f06fde14e31fb59c4b0108c0e, import CI 46480218442. The write-enabled one-time importer workflow is removed from the active tree after successful import. Historical copy remains recoverable. No paid resources, database project, cloud deployment, other repo or shared infrastructure modified.

## Verified checkpoints
- 46481095516: converted 12,017 legacy rows / 12,015 unique titles; 5 unit/API tests, native Chromium and 320/390/768/1366 widths passed.
- 46481607043: pinned 2026-47 public snapshot, exact SHA-256; source 38,519 rows, 31,011 unique MAL identities, 7,508 missing/ambiguous excluded; real-catalog and legacy browser tests passed.
- 46482100521: locked dependency install and pip check, 6 unit/API + 1 real catalog test, browser tests, measured runner performance.
- 46482678616: container under 2 CPU / 768 MiB with non-root UID 10001, actual catalog/recommendation; current browser seasons, details, attribution and offline guest library; browser artifact 15408017114.
- 46483279970: local account API tests, synthetic two-user separation, private saves, native guest/account browser reload and sign-out, container.
- 46483600696: account identity fencing and revision checks, both jobs passed.
- 46483908717: Smart Discovery, structured time limits, group prototype, 9 unit/API + 1 catalog test, 3 native browser flows and container.
- Specialist #2 bec5bfc, run 46483739852 passed both jobs. Selected stable ID picker + weakest-person-weighted algorithm (65/35) rather than overlapping free-text group UI. Source branch left unchanged. Combined e65e03c run 46484425311 passed 11 unit/API tests but real distinct-pair group assertion failed: the stricter floor legitimately produced no results. 4a59b88 added positive shared-favorite and exact negative empty-result cases; no threshold or acceptance gate weakened. Fresh combined CI required.
- Latest operational iteration: isolated v2 launchers, single cold-model initialization, remove temporary copy workflow. New commit needs full CI.

## Remaining release gates
1. Artwork/synopsis/streaming source rights and provider permissions. Current snapshot excludes images and ratings; no invented data. Archive art is original CSS, not anime posters. Current open-data license requires attribution and derived database access; API supplies manifest, license and CSV. No legal approval claimed.
2. Managed public identity, HTTPS, secure persistent cloud storage, backup/recovery and cross-device accounts. Optional local SQLite accounts are genuine but loopback-only and disabled in production. No shared Supabase touched.
3. Exact airing schedules and regional legal streaming links need a verified licensed source. Seasonal metadata is not live scheduling.
4. Independent relevance/user study, sustained concurrency/load, dependency vulnerability scan, broader accessibility/mobile/device review and monitoring. Runner benchmarks are not laptop or public-scale claims.
5. Production deployment only after isolated infrastructure and release review. The Docker image is a local release candidate, not a hosted product.

## Public preview hardening

Latest green baseline 776ccb6 (46484877790) verified 11 unit/API tests + 1 current-catalog test, four native Chromium flows and Docker. Release-hardening branch adds explicit Render blueprint, free-size container tests, bounded concurrent requests/recovery, one ranking slot in production, private-account and documentation exposure checks, and refined original archive UI. Fresh CI and explicit workspace authorization are required before actual public preview deployment. Not a full production release.

Verified 05828ee: run 46485974880 all 2 jobs successful; 12 unit/API + 1 current catalog test, four native Chromium flows; 0.1 CPU/512 MiB public-mode container, concurrent statuses 200/429/429/200 and subsequent recovery 0.906s. Screenshots artifact 15410226504. Main fast-forwarded to verified revision. Added offline held-fixed related-title proxy evaluation and strict runtime pin vulnerability scan in subsequent revision; new CI results required. This is not a user relevance study or public deployment.
