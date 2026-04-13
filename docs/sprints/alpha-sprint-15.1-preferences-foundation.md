# Alpha Sprint 15.1 - Preferences Foundation

## Goal
Turn Woofer's MVP feed into a more product-like discovery experience by letting users set clear match preferences and immediately see those preferences reflected in the feed.

## Branch Stack
- `main`
  - latest merged product baseline
- `codex-db-hardening-and-profiling`
  - DB workflow hardening checkpoint
- `alpha-sprint-15.1-preferences-foundation`
  - current product sprint branch

## Scope
### In
- structured match preferences on the adopter profile
- backend validation for profile preferences
- feed filtering for preferred species, size, age, and distance
- improved web profile page as a guided match setup flow
- wider home feed so the product feels like discovery, not a single-card demo
- visible feed context showing active match settings

### Out
- saved search alerts
- compare flow
- pass reasons
- application status tracking
- real notification delivery

## Deliverables
1. Profile preference schema
   - `preferred_species`
   - `preferred_sizes`
   - `preferred_age_groups`
   - `max_distance_miles`
   - `open_to_foster`
   - retain `hard_constraints` as legacy-compatible structured data
2. Guided match profile UI
   - pet type
   - size
   - age
   - household context
   - distance
3. Personalized feed foundation
   - apply structured preferences in feed selection
   - show more than one pet on the web home page
   - make active preferences visible from the main feed

## Acceptance Criteria
- a user can save match preferences from the web profile page
- invalid profile preference values are rejected by the backend
- species, size, and age preferences alter the feed results
- the home page shows a meaningful set of pets instead of a single item
- the home page shows the user's active match settings

## Required Sprint Exit Checks
- feature-specific backend tests pass
- feature-specific web tests pass
- full backend suite passes
- backend and web `manage.py check` pass
- alpha sprint live smoke script passes
- backend and web are opened locally for a live spot-check before merge

## Next Planned Branches
- `alpha-sprint-15.2-feed-modes-and-shortlist`
- `alpha-sprint-15.3-pass-reasons-and-compare`
- `alpha-sprint-15.4-application-journey`
