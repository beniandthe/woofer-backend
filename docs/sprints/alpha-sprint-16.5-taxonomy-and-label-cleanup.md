# Alpha Sprint 16.5: Taxonomy And Label Cleanup

## Goal

Make Woofer's facts and labels read naturally everywhere by normalizing provider taxonomy more aggressively.

## Scope

- Clean awkward breed, size, sex, and age labels before they hit the product.
- Reduce inconsistent provider naming and abbreviations that leak into the UI.
- Tighten pet facts so feed cards, detail pages, compare, and shortlist all read the same way.
- Keep the presentation light: no extra UI blocks, just cleaner language.

## Notes

- This sprint is about readability and consistency, not new features.
- Any normalization should preserve raw provider payloads in snapshots while improving Woofer's canonical display fields.

## Verification

- Backend tests around taxonomy normalization and label rendering.
- Web coverage for the updated fact labels where they surface in the product.
- Full backend/web verification and a live smoke pass before checkpointing.
