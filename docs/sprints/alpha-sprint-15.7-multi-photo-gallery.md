# Alpha Sprint 15.7 - Multi Photo Gallery

## Goal
Make pet photo navigation feel native to the product instead of kicking users into popup tabs. Multi-photo pets should support smooth in-page browsing with clear controls and a larger focused view when needed.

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
  - application journey checkpoint
- `alpha-sprint-15.5-return-loops-and-alerts`
  - return-loop checkpoint
- `alpha-sprint-15.6-ui-ux-unification`
  - UI system checkpoint
- `alpha-sprint-15.7-multi-photo-gallery`
  - current gallery sprint branch

## Scope
### In
- inline next and previous navigation for pet photos
- thumbnail switching without opening new tabs
- larger focused overlay view for multi-photo pets
- test coverage for the new gallery markup and behavior hooks

### Out
- backend media ingestion changes
- video support
- drag and drop media management
- global gallery components outside pet detail

## Acceptance Direction
- moving through pet photos should stay inside the page
- thumbnail clicks should update the main image immediately
- multi-photo pets should feel easier to inspect without cluttering the page
