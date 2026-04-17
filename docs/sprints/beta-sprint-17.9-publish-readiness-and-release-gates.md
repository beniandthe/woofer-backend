# Beta Sprint 17.9: Publish Readiness and Release Gates

## Goal
Turn Woofer's production shape into a repeatable Beta release gate so publish readiness can be verified intentionally instead of remembered ad hoc.

## Scope
- add a stable web health endpoint for local and production runtime checks
- create a one-command Beta release gate for deploy checks and static validation
- tighten production settings coverage and docs
- update Beta sequencing docs so they match the current product arc

## First Slice
- add `/health/` on the web app
- point local/prod health checks at explicit health endpoints
- add `backend/scripts/beta_release_gate.ps1`
- expand production settings tests
- document the release-gate workflow in the repo docs

## Guardrails
- keep the production gate readable and low-ceremony
- do not require a real deploy target just to validate Beta readiness
- preserve the existing local stack workflow
- keep web-first publish readiness as the primary Beta exit path
