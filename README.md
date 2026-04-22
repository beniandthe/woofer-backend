Woofer is an ethical, AI-assisted pet adoption platform designed to reduce bias, prioritize overlooked pets, and simplify the adoption process.

Animal adoption today is fragmented, biased, and overwhelming — it buries shelters in manual work and keeps potential adopters at bay with messy and un-unified applications.  
  Woofer fixes this with a structured, canonical platform that:

- Ingests real provider data (RescueGroups)
- Applies fairness-aware ranking logic
- Surfaces overlooked pets responsibly
- Provides controlled application handoff
- Keeps API responses canonical and enveloped

------------------------------
# Architecture Overview (MVP)

Woofer consists of:

- **Backend (Django + DRF)**
  - Canonical models (`Pet`, `Organization`, `Application`, etc.)
  - Provider ingestion adapters
  - Risk classification + ranking engine
  - Canonical API envelope renderer
  - Controlled application handoff

- **Web (Thin Client)**
  - Calls backend API only
  - No provider schema leakage
  - Displays feed, interests, and applications

# Geocoding (Offline ZIP centroids)
Woofer uses a deterministic offline ZIP centroid dataset to support distance-based filtering:

- Dataset: `backend/adoption/data/us_zip_centroids.csv`
- Service: `ZipGeoService` (offline, no network calls)

Organizations are geocoded from `postal_code` during ingestion and can be backfilled via:
  python manage.py backfill_org_geos

# Real Data Validation (RescueGroups)
Woofer supports ingesting real adoptable pets from RescueGroups into canonical models.

--------------------------------------
## Required Backend Environment Variables
RESCUEGROUPS_API_KEY=...
RESCUEGROUPS_API_BASE_URL=https://api.rescuegroups.org/v5

## Web Environment Variable
WOOFER_API_BASE_URL=http://127.0.0.1:8000

## Local env workflow
- Canonical local env file: `.env` at the repo root
- Legacy `.env.dev` files are compatibility fallbacks only and should keep placeholder values
- New secrets and passwords should go in `.env`
- Copy `.env.example` to `.env` if you need to recreate local config

__________________________
### Quick Start (Local Dev)

### Start or repair the local database
cd C:\Users\rossm\woofer
.\backend\scripts\db_doctor.ps1

### Inspect DB health, drift, and recent backups
cd C:\Users\rossm\woofer
.\backend\scripts\db_status.ps1

### Rotate local DB and Django secrets safely
cd C:\Users\rossm\woofer
.\backend\scripts\db_rotate_secrets.ps1

### Profile app-backed DB query paths
cd C:\Users\rossm\woofer\backend
python manage.py profile_app_queries --seed-pets 300 --seed-orgs 18 --feed-limit 20

### Compare feed candidate caps safely
cd C:\Users\rossm\woofer\backend
python manage.py profile_app_queries --feed-limit 20 --candidate-cap 100

### Create a local backup before risky work
cd C:\Users\rossm\woofer
.\backend\scripts\db_backup.ps1 -Label before_changes

### Restore a local backup
cd C:\Users\rossm\woofer
.\backend\scripts\db_restore.ps1 -BackupPath .\backend\tmp\db\woofer_before_changes_YYYYMMDD_HHMMSS.dump -Force

### Reset local Postgres from scratch
cd C:\Users\rossm\woofer
.\backend\scripts\db_reset.ps1 -Force

### Start Backend
cd backend
.\.venv\Scripts\Activate.ps1
python manage.py runserver 8000

### Start Web
cd web
.\.venv\Scripts\Activate.ps1
python manage.py runserver 8001

### Local app entry paths
Once the web app is running on `http://127.0.0.1:8001`, Woofer now has two clear product lanes:

- Adopter app entry: `http://127.0.0.1:8001/`
- Organization app entry: `http://127.0.0.1:8001/org/`

Adopter auth stays under the public root flow:
- `http://127.0.0.1:8001/login/`
- `http://127.0.0.1:8001/signup/`

Organization auth and workspace entry live under the org namespace:
- `http://127.0.0.1:8001/org/login/`
- `http://127.0.0.1:8001/org/signup/`
- `http://127.0.0.1:8001/org/app/`

### Beta Sprint Workflow
See `docs/process/beta-sprint-workflow.md`.

Beta priorities:
- AI enrichment for pet text and media understanding
- canonical data and review integration
- web-first brand and UX overhaul
- publishing and deployment flow for the web app
- account trust and verification layering before rescue outreach

At the end of each beta sprint:
- add focused backend tests for the feature
- add focused web tests for the feature
- add AI or enrichment evaluation checks when the sprint touches generated content
- run the full backend suite
- run backend and web `manage.py check`
- run `.\backend\scripts\alpha_sprint_live_smoke.ps1 -KeepRunning`
- open the local web app and do a real spot-check before branching forward

Alpha process history remains documented in `docs/process/alpha-sprint-workflow.md`.

### Local Stack Workflow
Preferred local verification flow:

1. `.\backend\scripts\start_local_stack.ps1`
2. `.\backend\scripts\local_stack_smoke.ps1`
3. review the running app in the browser
4. `.\backend\scripts\stop_local_stack.ps1`

Compatibility alias:
- `.\backend\scripts\alpha_sprint_live_smoke.ps1` still works as a one-shot wrapper around the same flow

### Production Foundation (Beta 17.7)
Woofer now includes a first production runtime shape for web deployment:

- `backend/Dockerfile`
- `web/Dockerfile`
- `docker-compose.prod.yml`
- `backend/entrypoint.prod.sh`
- `web/entrypoint.prod.sh`
- `config.settings.prod` for the backend
- `woofer_web.settings_prod` for the web app

Baseline production validation commands:

```powershell
cd C:\Users\rossm\woofer\backend
$env:DJANGO_SECRET_KEY='replace-with-a-real-long-secret'
$env:DJANGO_ALLOWED_HOSTS='woofer.example'
$env:DJANGO_CSRF_TRUSTED_ORIGINS='https://woofer.example'
.\.venv\Scripts\python manage.py check --deploy --settings config.settings.prod
```

```powershell
cd C:\Users\rossm\woofer\web
$env:DJANGO_SECRET_KEY='replace-with-a-real-long-secret'
$env:DJANGO_ALLOWED_HOSTS='woofer.example'
$env:DJANGO_CSRF_TRUSTED_ORIGINS='https://woofer.example'
.\.venv\Scripts\python manage.py check --deploy --settings woofer_web.settings_prod
```

Compose validation:

```powershell
cd C:\Users\rossm\woofer
docker compose -f docker-compose.prod.yml config
```

### Beta Release Gate (Beta 17.9)
Woofer now also includes a one-command publish-readiness gate:

```powershell
cd C:\Users\rossm\woofer
.\backend\scripts\beta_release_gate.ps1
```

What it runs:
- backend production settings tests
- web production settings tests
- backend `check --deploy`
- web `check --deploy`
- backend `collectstatic --dry-run`
- web `collectstatic --dry-run`
- `docker compose -f docker-compose.prod.yml config`

Optional:
- include Docker image builds too:

```powershell
cd C:\Users\rossm\woofer
.\backend\scripts\beta_release_gate.ps1 -IncludeDockerBuild
```

Important:
- set real domains in `DJANGO_ALLOWED_HOSTS`
- set real origins in `DJANGO_CSRF_TRUSTED_ORIGINS`
- use a long random `DJANGO_SECRET_KEY`
- the production web container talks to the backend container over `http://backend:8000`

### OpenAI Feed Summaries
Woofer now prefers approved OpenAI enrichment summaries for feed cards when they exist.

Required local env:
- `OPENAI_API_KEY=...`

Recommended:
- `WOOFER_AI_ENRICHMENT_ENABLED=1`
- `WOOFER_AI_PUBLIC_READ_ENABLED=1`
- `WOOFER_AI_OPENAI_USE_ENV_PROXY=0`

Generate approved summaries for the current launch-visible market:

```powershell
cd C:\Users\rossm\woofer
.\backend\scripts\generate_launch_market_ai.ps1
```

Useful options:

```powershell
cd C:\Users\rossm\woofer
.\backend\scripts\generate_launch_market_ai.ps1 -Limit 10 -Force
.\backend\scripts\generate_launch_market_ai.ps1 -PetId <pet-uuid>
```

Check readiness without spending tokens:

```powershell
cd C:\Users\rossm\woofer
.\backend\scripts\check_openai_readiness.ps1
```

### Payments, verification, and rescue payouts
Woofer now supports a one-time payment foundation that keeps adoption access free while adding trust and rescue-side payout routing where it matters:

- applications unlock from the free `application-ready` profile
- `Woofer Verified` is the optional one-time Stripe Identity trust upgrade
- support donations are separate one-time checkouts
- rescue adoption payments stay inside Woofer only after the rescue finishes Stripe Connect payout onboarding

Required env for Stripe-hosted checkout:
- `STRIPE_SECRET_KEY`
- `STRIPE_WEBHOOK_SECRET`

Optional pricing env:
- `WOOFER_STRIPE_USE_ENV_PROXY=0` to bypass broken local proxy settings by default
- `STRIPE_FULL_VERIFICATION_PRICE_ID`
- `WOOFER_FULL_VERIFICATION_PRICE_CENTS=1200`
- `WOOFER_DONATION_AMOUNTS=500,1500,3000`
- `STRIPE_DONATION_PRICE_IDS=500=price_x,1500=price_y,3000=price_z`
- `STRIPE_DONATION_PAYMENT_LINKS=500=https://buy.stripe.com/...,1500=https://buy.stripe.com/...`
- `WOOFER_PAYMENT_CURRENCY=usd`
- `WOOFER_PUBLIC_WEB_BASE_URL=http://127.0.0.1:8001`

When Stripe price IDs are configured, Woofer prefers those canonical catalog objects over inline `price_data`, which keeps Stripe reporting and product management cleaner.
When donation payment links are configured, Woofer can also send optional support flows straight to Stripe-hosted checkout instead of routing them through an in-app session.

### Stripe Identity and webhooks
Woofer now treats `ID Verified` as a real Stripe Identity document + selfie flow, and uses Stripe webhooks so the account state updates even if the user does not return through the browser handoff.

Webhook endpoint:
- `POST /api/v1/stripe/webhook`

Minimum Stripe events to subscribe to:
- `identity.verification_session.processing`
- `identity.verification_session.verified`
- `identity.verification_session.requires_input`
- `identity.verification_session.canceled`
- `checkout.session.completed`
- `checkout.session.async_payment_succeeded`
- `checkout.session.async_payment_failed`
- `checkout.session.expired`

Current Woofer trust model:
- `Application-ready` is the free application floor and requires full contact details, proof of residence, and at least one home photo
- `Woofer Verified` is the optional one-time paid trust upgrade and raises the application limit
- background checks are not part of the current product

### Rescue-side Woofer payouts
Woofer now includes a rescue payout-readiness layer inside the organization application hub.

What it does:
- creates a Stripe Connect connected account for the rescue when needed
- opens Stripe-hosted onboarding from the org portal
- syncs payout readiness back into Woofer on return
- locks adoption payment requests until Stripe says payouts and transfers are ready

Current rescue-side flow:
1. adopter sends an application
2. rescue opens the Woofer org portal from the application email
3. rescue completes `Woofer payouts` through Stripe Connect
4. rescue sends an adoption payment request through Woofer
5. adopter pays inside Woofer, with Woofer retaining the configured application fee

Important:
- Woofer currently uses Stripe Connect destination-charge style routing with an application fee
- rescue payment requests stay disabled until Connect onboarding is complete
- if you use destination charges with a connected account, Stripe currently recommends Connect onboarding plus the right connected-account configuration for payouts and transfers

Sources:
- [Stripe Connect marketplace onboarding](https://docs.stripe.com/connect/marketplace/tasks/create)
- [Stripe Account Links v2](https://docs.stripe.com/api/v2/core/account-links/create)
- [Stripe destination charges](https://docs.stripe.com/connect/destination-charges)

### Safe Dry Run (No DB Writes)
cd backend
python manage.py sync_all --provider rescuegroups --limit 25 --dry-run

### Write Sync (Real Ingest + Enrichment)
cd backend
python manage.py sync_all --provider rescuegroups --limit 200

### For operational details see RUNBOOK.md for:
		Environment configuration
		Provider locking behavior
		Dry-run vs write modes
		Lock override safety
		Full demo validation flow

_________________________
#### Canonical Guarantees
Woofer enforces:
 - Enveloped API responses, No provider schema leakage, Deterministic ranking + diversity slotting, Idempotent interest application creation, Controlled application handoff payloads, Audit-safe provider sync state
	
 - ZIP-based geo backfill for organizations (enables distance filtering)








