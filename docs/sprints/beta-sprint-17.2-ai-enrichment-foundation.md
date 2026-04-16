# Beta Sprint 17.2: AI Enrichment Foundation

## Goal
Create the first canonical AI enrichment layer for Woofer so generated pet summaries and fit signals can be stored, reviewed, and later exposed safely.

## Scope
- add a dedicated AI enrichment record linked to each pet
- generate structured summary and fit-signal output through a single OpenAI service boundary
- keep generated content pending review by default
- gate public API exposure behind an explicit Beta setting
- add backend tests for generation, parsing, command behavior, and API gating

## Boundaries
- provider descriptions remain the raw source of truth
- generated content does not overwrite provider text
- generated content may exist in the database before it is shown in the product
- all enrichment should fall back cleanly when AI is disabled, missing, or rejected

## Deliverables
- `PetAIEnrichment` canonical model
- OpenAI Responses client for structured enrichment output
- generation command for published pets with real descriptions
- optional API field for approved enrichment payloads
- env and workflow updates for the new AI path

## Verification
- focused backend tests for the new model, client, service, and command
- updated serializer tests for gating behavior
- backend `manage.py check`
- migration created and applied locally before checkpointing
