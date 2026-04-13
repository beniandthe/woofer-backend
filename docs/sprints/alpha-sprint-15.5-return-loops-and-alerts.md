# Alpha Sprint 15.5 - Return Loops And Alerts

## Goal
Give users a real reason to come back between browse sessions. Woofer should help them pick up where they left off, notice new relevant pets, and keep momentum alive across shortlist and application activity.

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
  - current product sprint branch

## Scope
### In
- a stronger return state on home
- “new since last visit” or equivalent return-aware feed guidance
- resurfacing action-needed applications and shortlist momentum
- cleaner in-product return prompts without adding home-page clutter
- live smoke coverage for the new return surfaces

### Out
- email or SMS notification delivery
- rescue-side status integrations
- multi-channel alert preferences
- full recommendation digest infrastructure

## Candidate First Slice
1. Home return dashboard
   - show action-needed applications
   - show shortlist momentum
   - highlight fresh pets since the user’s last visit
2. Return-aware prompts
   - connect foster, learn, stories, and community back into active adoption intent rather than leaving them as detached pages

## Acceptance Direction
- returning users should see something meaningfully different from a first-time user
- Woofer should help users resume action, not just restart browsing
- any alert concept should stay honest, lightweight, and secondary to the core browse experience
