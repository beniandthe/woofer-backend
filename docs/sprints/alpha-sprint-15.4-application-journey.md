# Alpha Sprint 15.4 - Application Journey

## Goal
Turn apply from a simple handoff receipt into a more supportive, trackable part of the product. Woofer should help users understand what happens next and keep their momentum alive after they apply.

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
  - decision-support checkpoint
- `alpha-sprint-15.4-application-journey`
  - current product sprint branch

## Scope
### In
- derived application journey states from the current backend handoff data
- richer apply response contract
- applicant message capture during apply
- provider-supplied adoption fee, requirements, and process details where available
- stronger applications tracking page in the web app
- better apply confirmation with next-step guidance and keep-browsing momentum
- live smoke coverage for application journey pages

### Out
- rescue-managed status syncing
- adopter notifications or alerts beyond the current stub
- messaging inboxes
- shared household application collaboration
- rescue-admin tooling

## Deliverables
1. Backend journey contract
   - derive clear journey stages from current handoff state
   - expose next-step guidance in apply and applications serializers
   - keep the contract honest about what Woofer knows versus what rescues control
2. Web confirmation flow
   - add a dedicated apply page with room for a personal note
   - turn apply confirmation into a guided next-step screen
   - surface rescue-specific action when it exists
   - keep the user inside the product with follow-on matches
3. Application tracker
   - make the applications page feel like a real tracker, not a log dump
   - group attention by action-needed, waiting, and direct follow-up states
   - preserve links back to the pet and rescue flow
4. Sprint verification
   - focused backend and web tests for journey states and pages
   - live smoke touches applications and the web apply confirmation

## Acceptance Criteria
- apply responses include a derived journey object with a clear stage, label, and next-step checklist
- applications list responses expose the same journey framing without extra serializer queries
- the web apply confirmation tells the user what to do next and offers a path to keep browsing
- the apply flow supports a short applicant note
- pet detail and apply surfaces show provider-supplied fee, requirements, and process details when available
- the applications page shows which items need action versus waiting
- sprint exit checks include the new applications surfaces in smoke and live spot-checking

## Required Sprint Exit Checks
- feature-specific backend tests pass
- feature-specific web tests pass
- full backend suite passes
- backend and web `manage.py check` pass
- alpha sprint live smoke script passes
- backend and web are opened locally for a live spot-check before merge

## Next Planned Branches
- `alpha-sprint-15.5-return-loops-and-alerts`
- `alpha-sprint-16.1-dashboard-and-status`
