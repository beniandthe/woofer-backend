# Alpha Sprint 15.3 - Pass Reasons And Compare

## Goal
Make the product more helpful when a user is deciding, not just when they are browsing. Woofer should learn why a user passes and make it easier to compare shortlisted pets before applying.

## Branch Stack
- `main`
  - latest merged product baseline
- `codex-db-hardening-and-profiling`
  - DB workflow hardening checkpoint
- `alpha-sprint-15.1-preferences-foundation`
  - personalized feed foundation checkpoint
- `alpha-sprint-15.2-feed-modes-and-shortlist`
  - browse modes and shortlist checkpoint
- `alpha-sprint-15.3-pass-reasons-and-compare`
  - current product sprint branch

## Scope
### In
- structured pass reasons in the backend
- web pass reason capture flow
- compare API for selected pets
- shortlist-driven compare page
- live smoke coverage for compare and pass flows

### Out
- learned ranking from pass reasons
- saved search alerts
- application status tracking
- notifications beyond the existing stub
- multi-user collaboration on comparisons

## Deliverables
1. Pass reasons
   - store structured reason codes on `PetSeen`
   - support optional freeform note for `OTHER`
   - preserve idempotent feed exclusion behavior
2. Compare contract
   - backend compare endpoint for 2 to 4 pets
   - ordered response matching the requested selection
   - compare-ready pet fields and Woofer context
3. Web decision flow
   - dedicated pass page with reason selection
   - shortlist compare selection controls
   - compare page for side-by-side review before application
4. Sprint verification
   - focused tests for pass reasons and compare
   - live smoke touches shortlist, compare, pass, and apply

## Acceptance Criteria
- the pass endpoint still behaves idempotently and now persists reason data when provided
- invalid pass reason payloads are rejected
- the web pass flow captures a reason before redirecting back into the product
- users can select 2 to 4 pets from shortlist and compare them side by side
- compare results preserve the requested order
- focused backend and web tests cover the new pass and compare behaviors

## Required Sprint Exit Checks
- feature-specific backend tests pass
- feature-specific web tests pass
- full backend suite passes
- backend and web `manage.py check` pass
- alpha sprint live smoke script passes
- backend and web are opened locally for a live spot-check before merge

## Next Planned Branches
- `alpha-sprint-15.4-application-journey`
- `alpha-sprint-15.5-return-loops-and-alerts`
- `alpha-sprint-16.1-dashboard-and-status`
