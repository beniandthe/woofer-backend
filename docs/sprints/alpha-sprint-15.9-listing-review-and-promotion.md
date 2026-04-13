# Alpha Sprint 15.9: Listing Review And Promotion

## Goal

Turn Woofer's new ingest quality gate into an explainable operational workflow:

- review what got held or routed to alternate usage
- keep transition history instead of only the latest state
- promote incomplete listings automatically when they recover
- be more conservative about former foster/org listings before they re-enter the adoption feed

## Scope

- add transition history for provider listing state changes
- add smarter promotion and demotion rules on top of the 15.8 quality gate
- add a review dashboard endpoint and internal web page
- backfill event history for existing local listing snapshots

## Promotion Rules

- incomplete -> published as soon as the listing clears the quality bar
- foster/org promo -> requires two consecutive clean ingests before auto-publishing
- published -> demoted immediately if the provider data regresses below Woofer's bar

## Review Surface

- queue of held and alternate-use listings
- current quality flags
- latest transition note
- recent transition history
- pending-promotion count
