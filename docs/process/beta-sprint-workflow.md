# Beta Sprint Workflow

## Branch Naming
Beta product branches use this format:

- `beta-sprint-<major>.<minor>-<short-scope>`

Examples:
- `beta-sprint-17.1-beta-foundation-and-ai-roadmap`
- `beta-sprint-17.2-ai-enrichment-foundation`
- `beta-sprint-17.6-web-brand-overhaul`

## Beta Priorities
Beta work should stay inside one of these product tracks:

- AI pet intelligence and enrichment
- canonical data and review integration
- brand, logo, and web UX overhaul
- web-first deployment and launch hardening

## Required Work Per Feature
Every Beta feature should strengthen the product without making the app heavier or less trustworthy.

### Backend changes
- add or update focused backend tests for new models, services, serializers, and endpoints
- keep AI outputs behind canonical service boundaries instead of scattering prompt logic through views or templates
- preserve safe fallbacks when AI or provider data is missing

### Web changes
- add or update focused web tests for new pages, state changes, and payload rendering
- keep the interface light, warm, and streamlined
- prefer shared shells and shared UI patterns over one-off components

### AI changes
- define the canonical input and output shape before generated content is exposed in product flows
- add fixture-based evaluation coverage for prompt or enrichment changes where practical
- keep generated copy reviewable, reversible, and optional until quality is proven

### Brand and design changes
- apply visual changes through shared styles, shared layout primitives, and clear copy rules
- avoid adding extra cards, redundant controls, or decorative clutter

## Sprint Exit Checklist
Before a Beta sprint is treated as a clean checkpoint:

1. Run targeted backend tests for the sprint feature area.
2. Run targeted web tests for the sprint feature area.
3. Run AI or enrichment evaluation checks if the sprint touches generated content.
4. Run the full backend suite.
5. Run `manage.py check` for backend and web.
6. Run the live smoke script against real data only.
7. Open the running backend and web locally for a real spot-check.
8. Confirm the sprint surface feels production-grade, not just technically correct.
9. Only then commit, push, and branch the next sprint.

## Canonical Commands
### Backend targeted tests
`cd backend`

`.\.venv\Scripts\python manage.py test adoption.tests adoption.api.tests --keepdb`

### Web targeted tests
`cd web`

`.\.venv\Scripts\python manage.py test app.tests`

### Full backend suite
`cd backend`

`.\.venv\Scripts\python manage.py test --keepdb`

### Backend and web checks
`cd backend`

`.\.venv\Scripts\python manage.py check`

`cd web`

`.\.venv\Scripts\python manage.py check`

### Live stack and smoke
`cd C:\Users\rossm\woofer`

`.\backend\scripts\start_local_stack.ps1`

`.\backend\scripts\local_stack_smoke.ps1`

Then verify:
- `http://127.0.0.1:8000/api/health`
- `http://127.0.0.1:8001/`
- `http://127.0.0.1:8001/?mode=newest`
- `http://127.0.0.1:8001/profile/`
- `http://127.0.0.1:8001/applications/`
- `http://127.0.0.1:8001/likes/`

When finished:

`.\backend\scripts\stop_local_stack.ps1`

Compatibility alias:

`.\backend\scripts\alpha_sprint_live_smoke.ps1`
