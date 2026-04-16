# Beta Sprint 17.1: Beta Foundation and AI Roadmap

## Goal
Start Beta with a clean operating framework and a concrete AI plan so future enrichment, design, and deployment work builds on shared contracts instead of ad hoc decisions.

## Scope
- establish Beta sprint conventions in-repo
- define the Beta workstreams and sprint sequence
- define the first AI enrichment surfaces Woofer should support
- outline the canonical rules for storing, reviewing, and exposing generated content

## AI Surfaces To Target First
- concise pet summaries grounded in provider description and canonical pet facts
- structured fit signals that explain likely match strengths or tradeoffs
- photo understanding metadata to support cleaner media presentation later

## Boundaries
- generated content should never overwrite raw provider payloads
- generated content should remain optional until evaluation proves it useful
- prompts and models should stay behind service boundaries, not leak into templates or web logic
- the product should always have a deterministic fallback when AI output is missing or rejected

## Deliverables
- `docs/process/beta-sprint-workflow.md`
- `docs/sprints/beta-program-roadmap.md`
- this sprint spec as the starting point for Beta execution

## Next Recommended Build
`beta-sprint-17.2-ai-enrichment-foundation`

That sprint should implement the first canonical enrichment model and service path, using real provider-backed fixtures and explicit evaluation coverage before any generated copy becomes a primary product surface.

## Verification
- confirm `main` is clean before branching
- keep Beta structure changes isolated on a new Beta branch
- ensure roadmap and workflow docs reflect the current product direction: AI, full data integration, brand, and web-first deployment
