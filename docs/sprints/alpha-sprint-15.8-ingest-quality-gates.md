# Alpha Sprint 15.8: Ingest Quality Gates

## Goal

Keep Woofer's adoption experience clean and trustworthy by storing questionable provider listings without publishing them into the pet feed until they meet a minimum quality bar.

## Scope

- classify incoming listings as adoptable, incomplete, foster appeal, or org promo
- persist provider listing snapshots for auditability and later reuse
- hide held and alternate-usage listings from public feed and detail surfaces
- support automatic promotion when upstream listing quality improves
- backfill existing local records so the current app experience is cleaner right away

## Key Changes

- added listing quality state directly on `Pet`
- added `ProviderPetListing` snapshot storage for upstream payload traceability
- added `ListingQualityService` for ingest-time and backfill-time classification
- updated public pet access paths to require `publish_state=PUBLISHED`
- added `backfill_listing_quality` to classify legacy records already in the database

## Initial Quality Rules

- no photos -> hold
- empty or extremely thin details -> hold
- weak placeholder names -> hold
- explicit foster appeals -> alternate usage
- obvious org promo / donation copy -> alternate usage

## Verification Plan

- focused backend tests for classification, ingest promotion, and public visibility gates
- migration + backfill against the local dev database
- backend checks and full backend suite before sprint checkpoint
