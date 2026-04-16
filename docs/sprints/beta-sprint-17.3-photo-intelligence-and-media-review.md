# Beta Sprint 17.3: Photo Intelligence and Media Review

## Goal
Use AI to make Woofer's photo layer more trustworthy by tagging weak, misleading, duplicate, or low-signal pet imagery without adding visual clutter to the product.

## Scope
- add a canonical photo-review path for pet images
- generate structured photo intelligence through a dedicated service boundary
- identify likely cover-photo candidates, duplicate images, and low-signal rescue/org promo imagery
- keep photo intelligence gated and reviewable before it affects public ranking or presentation

## Initial Targets
- short AI photo captions grounded in visible content
- image-level quality flags such as duplicate, logo-heavy, text-heavy, or low-confidence pet visibility
- a recommended cover-photo index when multiple photos exist

## Boundaries
- do not overwrite raw provider photos
- do not auto-hide images from public product flows until review and heuristics are proven
- keep AI outputs structured and tied to specific photos, not vague freeform analysis
- preserve deterministic media fallbacks when AI is disabled or missing

## Deliverables
- canonical model or storage path for photo intelligence
- photo enrichment service boundary
- reviewable generation command or batch path
- tests for image analysis parsing, storage, and gating behavior

## Implementation Notes
- store photo intelligence separately from raw provider photos
- keep review status pending by default, matching the text-enrichment safety model
- preserve current feed/detail/gallery behavior until a later sprint explicitly opts into approved photo intelligence
- keep the first version focused on captions, quality flags, and cover-photo recommendation rather than automatic hiding

## Verification
- focused backend tests for the new photo intelligence path
- backend `manage.py check`
- live smoke against the normal web flow to confirm no regressions
