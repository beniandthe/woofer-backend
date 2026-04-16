# Beta Sprint 17.4: Enrichment Persistence and Review Loop

## Goal
Turn Woofer's new AI enrichment layers into a durable review system so generated summaries and photo intelligence can be approved, rejected, refreshed, and surfaced intentionally as provider data changes.

## Scope
- add a shared review loop for text enrichment and photo intelligence
- support explicit approval and rejection actions without mutating raw provider data
- add refresh logic for stale or source-changed enrichment records
- expose operator-facing visibility into enrichment status and review state
- keep public product exposure gated behind approved content only

## Initial Targets
- a small operator review API or internal review surface for pending enrichment
- approval and rejection write paths for `PetAIEnrichment` and `PetPhotoIntelligence`
- shared status summaries such as pending, approved, rejected, failed, and stale
- reprocessing rules when provider text or photo inputs change

## Boundaries
- do not make AI output public by default just because review tooling exists
- do not overwrite canonical provider fields during review actions
- do not add heavy admin UX or cluttered product UI just to support review
- keep the first review loop lightweight and internal-facing

## Deliverables
- enrichment review service layer shared across AI text and photo records
- API endpoints or internal operator actions for approve, reject, and refresh
- status helpers for stale/generated/failed records
- tests for approval, rejection, and refresh behavior

## Implementation Notes
- approved text enrichment is now hidden from public pet surfaces if it has gone stale against current provider data
- the first operator surface lives at `/review/enrichment/` and stays separate from adopter navigation
- stale enrichment can be reviewed visually, but approval is blocked until a fresh generation run replaces it
- review actions stay lightweight: approve and reject now, with refresh continuing through the generation pipeline

## Verification
- focused backend tests for review lifecycle and stale-refresh behavior
- backend `manage.py check`
- full backend suite
- live smoke against the normal web flow to confirm no regressions
