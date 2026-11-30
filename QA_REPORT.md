# SUGOI//RECS Final — QA report

Tested on Windows with Python 3.12 and a fresh Streamlit 1.61.1 environment on
2026-08-16.

## Passed

- Fresh virtual-environment dependency install and Streamlit startup health.
- `python -m compileall` for all application modules.
- Dataset validation: 12,017 rows, 12,015 unique titles, 43 genres.
- Recommendation generation for One Punch Man, Death Note, Naruto, Attack on
  Titan (`Shingeki no Kyojin` in the dataset), and Fullmetal Alchemist:
  Brotherhood.
- Match and adjusted relevance scores remain descending; every returned title
  passes the local semantic/genre relevance gate.
- View More paged One Punch Man and Death Note from 6 to 36 results without
  changing or resetting the ordered pool.
- All 12 curated Discover vibes and a three-genre custom vibe.
- Discover sorting, format, rating, and Explore More logic.
- Compare: Naruto/Death Note, Naruto/One Piece, Death Note/Monster, and One
  Punch Man/Mob Psycho 100, including both Recommend-from buttons.
- Taste Lab title search, genre/format filters, rating/audience filters, sorting,
  row count, metrics, and state preservation across navigation.
- Simulated total network failure: all local sections remained usable; artwork
  attempts settled into cooldown/fallback state without crashing.
- Live artwork View More stress at 6/12/18 visible cards: successful posters
  remained cached while new cards were requested; all 18 posters resolved and
  all requests settled without an infinite shimmer.
- Browser inspection at 1920×1080 and 1024px width: no raw HTML, horizontal
  overflow, or browser-console errors.

## External limitation observed during QA

AniList returned a service-disabled HTTP 403 during testing. Jikan remained
reachable but intermittently returned upstream 504 errors for some MAL IDs.
The app now handles that combination by searching Kitsu with the exact local
catalog title and accepting only exact or near-exact title matches. Browser QA
confirmed six visible recommendation cards rendered as six posters with zero
fallbacks and zero loading shimmers. Successful artwork remains cached, while
the local recommendation engine continues to work without these services.
