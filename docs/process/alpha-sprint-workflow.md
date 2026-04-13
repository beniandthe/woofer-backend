# Alpha Sprint Workflow

## Branch Naming
After MVP, product branches use this format:

- `alpha-sprint-<major>.<minor>-<short-scope>`

Examples:
- `alpha-sprint-15.1-preferences-foundation`
- `alpha-sprint-15.2-feed-modes-and-shortlist`
- `alpha-sprint-16.1-application-tracker`

## Required Work Per Feature
Every feature should land with the tests needed to keep the suite trustworthy.

### Backend changes
- add or update focused backend tests for the new behavior
- keep serializers, service logic, and endpoint behavior covered

### Web changes
- add or update web tests for page rendering, form behavior, and API payload shaping
- avoid shipping new UI flows without at least one happy-path test

## Sprint Exit Checklist
Before a sprint branch is treated as a clean checkpoint:

1. Run targeted backend tests for the sprint feature area.
2. Run targeted web tests for the sprint feature area.
3. Run the full backend suite.
4. Run `manage.py check` for backend and web.
5. Run the live alpha sprint smoke script against real data only.
6. Open the running backend and web locally for a real spot-check.
7. Confirm the live check covers the new sprint surface area, not just the older MVP pages.
8. Only then commit, push, and branch the next sprint.

## Canonical Commands
### Backend targeted tests
`cd backend`

`.\.venv\Scripts\python manage.py test adoption.api.tests.test_profile adoption.api.tests.test_pets_feed --keepdb`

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

### Live smoke and local run
`cd C:\Users\rossm\woofer`

`.\backend\scripts\alpha_sprint_live_smoke.ps1 -KeepRunning`

When the smoke passes, open:
- `http://127.0.0.1:8000/api/health`
- `http://127.0.0.1:8001/`
- `http://127.0.0.1:8001/?mode=newest`
- `http://127.0.0.1:8001/profile/`
- `http://127.0.0.1:8001/applications/`
- `http://127.0.0.1:8001/shortlist/`

When finished:

`.\backend\scripts\alpha_sprint_stop_live_smoke.ps1`
