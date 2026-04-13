# Alpha Sprint 16.4: Media And Card Hygiene

## Goal

Tighten the feed so pet cards feel cleaner and more trustworthy without adding visual weight.

## Scope

- Deduplicate and normalize photo URLs before they reach the product.
- Improve feed-card summaries when provider AI copy is too generic.
- Normalize card labels like size and age into human-readable text.
- Keep the existing home/feed layout light and uncluttered.

## Notes

- This sprint avoids new badges, cards, or controls.
- The goal is quieter polish: cleaner copy, cleaner media, and more consistent card presentation.

## Verification

- Backend unit tests for media hygiene and feed-card presentation.
- Feed API regression coverage for display summaries and cleaned photos.
- Web home tests for the updated card display copy.
- Full backend/web test and smoke pass before checkpointing.
