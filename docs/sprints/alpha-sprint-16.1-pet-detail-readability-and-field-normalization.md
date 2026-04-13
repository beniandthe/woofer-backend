# Alpha Sprint 16.1 - Pet Detail Readability And Field Normalization

## Goal

Make Woofer pet detail pages feel cleaner and more intentional by:

- normalizing noisy provider fields during ingest
- backfilling existing stored pet and organization fields
- reducing low-signal rescue boilerplate in pet descriptions
- presenting pet detail content in a calmer, easier-to-scan structure

## Scope

- add a shared field normalization service for pet and organization text
- normalize pet names, breed names, fees, requirement chips, and long-form copy
- strip obvious sponsor, contact, and apply-now boilerplate from rescue copy
- add a pet-detail presentation layer with:
  - a stronger lead summary
  - structured at-a-glance facts
  - cleaner rescue notes
- refine application details to use normalized process paragraphs and fit notes
- add a backfill command so existing local data benefits immediately

## Verification

- focused backend tests for:
  - field normalization
  - ingest normalization
  - pet detail serializer output
  - backfill command behavior
- web tests for updated pet-detail rendering
- full backend suite
- backend and web `manage.py check`
- live alpha smoke after backfill
