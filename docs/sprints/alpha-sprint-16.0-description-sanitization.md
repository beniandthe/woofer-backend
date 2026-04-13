# Alpha Sprint 16.0: Description Sanitization

## Goal

Clean pet descriptions at ingest so Woofer stops surfacing HTML fragments, encoded entities, mojibake, zero-width junk, and other garbled provider text.

## Scope

- add a reusable description sanitization service
- sanitize raw descriptions and description-like text during ingestion
- make enrichment generate summaries from the cleaned text
- add a backfill command for existing stored pet descriptions
- cover HTML entities, mojibake, and list markup in tests

## Success Bar

- no visible `&nbsp;`, `&#39;`, stray tags, or common mojibake like `â€™` in stored raw pet descriptions
- existing local data can be cleaned in place
- generated summaries stay aligned with the sanitized descriptions
