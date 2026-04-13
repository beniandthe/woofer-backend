# Alpha Sprint 15.2 - Feed Modes And Shortlist

## Goal
Deepen Woofer's discovery loop by giving users clearer ways to browse the feed and a stronger shortlist flow they can actually use while deciding.

## Branch Stack
- `main`
  - latest merged product baseline
- `codex-db-hardening-and-profiling`
  - DB workflow hardening checkpoint
- `alpha-sprint-15.1-preferences-foundation`
  - personalized feed foundation checkpoint
- `alpha-sprint-15.2-feed-modes-and-shortlist`
  - current product sprint branch

## Scope
### In
- multiple feed modes on the backend and web
- web shortlist route and UI
- remove-from-shortlist flow
- tracked apply action from pet detail
- live smoke coverage for feed modes and shortlist

### Out
- pass reasons
- compare flow
- saved search alerts
- application status tracking
- real notification delivery

## Deliverables
1. Feed mode support
   - `best_match`
   - `newest`
   - `overlooked`
   - `nearby`
2. Discovery UI upgrade
   - visible browse modes on the home page
   - clear mode copy
   - graceful nearby fallback when no ZIP code is set
3. Shortlist flow
   - dedicated `/shortlist/` route
   - remove-from-shortlist action
   - legacy `/interests/` redirect
4. Product consistency
   - pet detail uses Woofer's tracked apply flow
   - navigation and naming updated from "Saved" to "Shortlist"
   - real smoke test touches the new pages

## Acceptance Criteria
- the API rejects invalid feed modes and returns the selected mode in successful responses
- the web home page can browse `best_match`, `newest`, `overlooked`, and `nearby`
- the nearby mode falls back cleanly when the user has not set a ZIP code
- users can remove pets from their shortlist from both the shortlist page and pet detail
- pet detail applies through Woofer instead of bypassing the app with a direct external link
- focused backend and web tests cover the new mode and shortlist behaviors

## Required Sprint Exit Checks
- feature-specific backend tests pass
- feature-specific web tests pass
- full backend suite passes
- backend and web `manage.py check` pass
- alpha sprint live smoke script passes
- backend and web are opened locally for a live spot-check before merge

## Next Planned Branches
- `alpha-sprint-15.3-pass-reasons-and-compare`
- `alpha-sprint-15.4-application-journey`
- `alpha-sprint-15.5-return-loops-and-alerts`
