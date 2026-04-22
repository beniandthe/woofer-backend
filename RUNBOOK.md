# Woofer Runbook (MVP)

This doc describes the canonical operational workflow for keeping pets fresh.

We ingest real RescueGroups listings into canonical models.
We can safely test via dry-run, then run a write sync that refreshes and deactivates stale listings.
The feed reflects real data, risk-adjusted ranking, and controlled application handoff.

-------------------------
## Environment variables

## Canonical local env (`C:\Users\rossm\woofer\.env`)
Woofer now treats the repo-root `.env` as the canonical local env file for Docker, backend, and web.
Legacy `.env.dev` files are still supported as fallback, but they should stay placeholder-only.
New secrets and passwords should be added to `.env`.

Bootstrap:
- Copy `.env.example` to `.env` if the file is missing
- Keep local-only secrets in `.env` because it is gitignored

## Backend (`.env`, `backend/.env`, or shell env)
Required for real data:
- `RESCUEGROUPS_API_KEY=...`
Optional / defaults:
- `RESCUEGROUPS_API_BASE_URL=https://api.rescuegroups.org/v5`

Recommended local dev:
- `ENVIRONMENT=dev`
- `DJANGO_DEBUG=1`
- `DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1`

Notifications (MVP stub):
- `WOOFER_NOTIFICATIONS_ENABLED=1`
- `WOOFER_NOTIFICATIONS_FORCE_FAIL=0` (set to 1 to simulate failure paths)
- `WOOFER_FEED_MAX_CANDIDATES=500` (optional tuning knob for feed candidate breadth)

## Web (`.env`, `web/.env`, or shell env)
- `WOOFER_API_BASE_URL=http://127.0.0.1:8000`
- `WOOFER_DEV_USER=web_smoke_user` (optional; sets X-Woofer-Dev-User header for API calls)

## Docker / Postgres (`.env`)
- `POSTGRES_DB=woofer`
- `POSTGRES_USER=woofer`
- `POSTGRES_PASSWORD=...`
- `POSTGRES_HOST=127.0.0.1`
- `POSTGRES_PORT=5432`
- `POSTGRES_TEST_DB=test_woofer` (optional but recommended so tests use a clearly named DB)

Test runner note:
- If you preserve the test database with `python manage.py test --keepdb`, the next plain `python manage.py test` may prompt before recreating `test_woofer`
- Use `python manage.py test --keepdb` to reuse it, or `python manage.py test --noinput` for a non-interactive rebuild

_______________________________
### Local dev: start services

### Database first
Use the DB doctor script to align Docker, env vars, role password, and migrations:

    cd C:\Users\rossm\woofer
    .\backend\scripts\db_doctor.ps1

What it does:
- starts `docker compose` postgres
- repairs the local role password to match `.env`
- verifies host-side connectivity
- runs backend migrations

If you intentionally want to keep the current DB password unchanged:

    .\backend\scripts\db_doctor.ps1 -SkipPasswordRepair

If you want connectivity only and no migrations:

    .\backend\scripts\db_doctor.ps1 -SkipMigrate

### Inspect DB health and config drift
Use the DB status script when you want a quick read on env alignment, Docker health, connectivity, migrations, and recent backups:

    cd C:\Users\rossm\woofer
    .\backend\scripts\db_status.ps1

What it reports:
- canonical `.env` presence
- resolved DB target and test DB name
- Docker postgres status + health
- host-side connectivity
- pending backend migrations
- recent backups
- legacy `.env.dev` drift or placeholder notes

### Rotate local secrets safely
Use the rotation script when you want a stronger local DB password and Django secret without editing `.env` by hand:

    cd C:\Users\rossm\woofer
    .\backend\scripts\db_rotate_secrets.ps1

Default behavior:
- updates `POSTGRES_PASSWORD` in the repo-root `.env`
- adds `POSTGRES_TEST_DB` to `.env` if needed
- rotates `DJANGO_SECRET_KEY` unless you pass `-SkipDjangoSecret`
- syncs the live postgres role password with `db_doctor.ps1`
- leaves tracked legacy `.env.dev` files untouched unless you pass `-SyncLegacyFallbacks`

### Profile app-backed query paths
Use the profiler command when you want a DB baseline for the current web-backed experience without hand-counting queries:

    cd C:\Users\rossm\woofer\backend
    python manage.py profile_app_queries --seed-pets 300 --seed-orgs 18 --feed-limit 20

What it does:
- optionally seeds benchmark `BENCH` organizations, pets, interests, and applications
- profiles the backend paths used by profile, feed, detail, interests, and applications pages
- reports query counts and wall-clock timings for each path
- rolls benchmark seed data back by default so synthetic pets do not leak into the real local app

Useful flags:
- `--include-sql` to print the captured SQL for each measured path
- `--sample-sql 4` to limit how many SQL statements are shown per path
- `--seed-pets 0` to profile the current local dataset without adding benchmark records
- `--candidate-cap 100` to compare smaller or larger feed candidate pools without editing settings files
- `--persist-seed` only if you explicitly want benchmark rows to remain in the local DB

### Purge synthetic local pet data
If benchmark, demo, or debug pets ever leak into the local app database:

    cd C:\Users\rossm\woofer\backend
    .\.venv\Scripts\python manage.py purge_synthetic_data --yes

Default sources purged:
- `BENCH`
- `DEMO`
- `DBG`

### Create a local backup
Backups are written under `backend\tmp\db\` and are gitignored.

    cd C:\Users\rossm\woofer
    .\backend\scripts\db_backup.ps1 -Label before_feature_work

What it does:
- ensures postgres is running
- creates a timestamped `pg_dump` custom-format backup
- writes a small JSON manifest next to the dump

### Restore a local backup
Restore is intentionally guarded because it overwrites the current local database.

    cd C:\Users\rossm\woofer
    .\backend\scripts\db_restore.ps1 -BackupPath .\backend\tmp\db\woofer_before_feature_work_YYYYMMDD_HHMMSS.dump -Force

Default behavior:
- creates a safety backup first
- recreates the target local database
- restores the selected dump
- verifies connectivity
- runs backend migrations

Optional:
- Skip the pre-restore safety backup:

    .\backend\scripts\db_restore.ps1 -BackupPath .\backend\tmp\db\your.dump -Force -SkipSafetyBackup

### Guarded local reset
Reset is the destructive recovery path when you want a truly clean Postgres volume.

    cd C:\Users\rossm\woofer
    .\backend\scripts\db_reset.ps1 -Force

Default behavior:
- creates a safety backup first
- runs `docker compose down -v`
- rebuilds the local DB with `db_doctor.ps1`

Optional:
- Skip the safety backup only if you already have a fresh backup:

    .\backend\scripts\db_reset.ps1 -Force -SkipBackup

### Backend
powershell
cd C:\Users\rossm\woofer\backend
.\.venv\Scripts\Activate.ps1
python manage.py runserver 8000

### Web
cd C:\Users\rossm\woofer\web
.\.venv\Scripts\Activate.ps1
python manage.py runserver 8001

### Production configuration baseline
Woofer now has a first web deployment shape built around:

- `backend/Dockerfile`
- `web/Dockerfile`
- `docker-compose.prod.yml`
- backend settings module: `config.settings.prod`
- web settings module: `woofer_web.settings_prod`

Recommended production env additions:
- `DJANGO_ALLOWED_HOSTS=your-domain.example,www.your-domain.example`
- `DJANGO_CSRF_TRUSTED_ORIGINS=https://your-domain.example,https://www.your-domain.example`
- `DJANGO_SECRET_KEY=<long random secret>`
- `DJANGO_SECURE_SSL_REDIRECT=1`
- `DJANGO_SESSION_COOKIE_SECURE=1`
- `DJANGO_CSRF_COOKIE_SECURE=1`

Validate backend production settings:

    cd C:\Users\rossm\woofer\backend
    $env:DJANGO_SECRET_KEY='replace-with-a-real-long-secret'
    $env:DJANGO_ALLOWED_HOSTS='woofer.example'
    $env:DJANGO_CSRF_TRUSTED_ORIGINS='https://woofer.example'
    .\.venv\Scripts\python manage.py check --deploy --settings config.settings.prod

Validate web production settings:

    cd C:\Users\rossm\woofer\web
    $env:DJANGO_SECRET_KEY='replace-with-a-real-long-secret'
    $env:DJANGO_ALLOWED_HOSTS='woofer.example'
    $env:DJANGO_CSRF_TRUSTED_ORIGINS='https://woofer.example'
    .\.venv\Scripts\python manage.py check --deploy --settings woofer_web.settings_prod

Validate the production compose file:

    cd C:\Users\rossm\woofer
    docker compose -f docker-compose.prod.yml config

Notes:
- the production compose path keeps Postgres internal to the Docker network
- the web container points to the backend container at `http://backend:8000`
- local dev scripts remain the preferred path for everyday development

### OpenAI pet summary generation
Woofer can now generate approved OpenAI feed summaries for launch-visible pets without touching the wider national dataset.

Required:
- `OPENAI_API_KEY` in the repo-root `.env`

Recommended:
- `WOOFER_AI_ENRICHMENT_ENABLED=1`
- `WOOFER_AI_PUBLIC_READ_ENABLED=1`
- `WOOFER_AI_OPENAI_USE_ENV_PROXY=0`

Generate approved summaries for the current launch market:

    cd C:\Users\rossm\woofer
    .\backend\scripts\generate_launch_market_ai.ps1

Optional:
- force-refresh existing summaries:

    .\backend\scripts\generate_launch_market_ai.ps1 -Force

- run against a single pet first:

    .\backend\scripts\generate_launch_market_ai.ps1 -PetId <pet-uuid>

- dry-run the request path without writing:

    .\backend\scripts\generate_launch_market_ai.ps1 -DryRun

- verify wiring without spending tokens:

    .\backend\scripts\check_openai_readiness.ps1

### Woofer payments, trust, and rescue payouts
Woofer's current payment model is intentionally one-time and optional:

- `Application-ready` is the free application floor
- `Woofer Verified` is the one-time paid trust upgrade that runs through Stripe Identity
- donations are separate one-time support payments
- rescue adoption payments route through Woofer only after the rescue completes Stripe Connect payout onboarding

Recommended env:
- `STRIPE_SECRET_KEY`
- `STRIPE_WEBHOOK_SECRET`
- `WOOFER_STRIPE_USE_ENV_PROXY=0` unless you intentionally need Stripe to honor local proxy env vars
- `STRIPE_FULL_VERIFICATION_PRICE_ID`
- `WOOFER_FULL_VERIFICATION_PRICE_CENTS=1200`
- `WOOFER_DONATION_AMOUNTS=500,1500,3000`
- `STRIPE_DONATION_PRICE_IDS=500=price_x,1500=price_y,3000=price_z`
- `STRIPE_DONATION_PAYMENT_LINKS=500=https://buy.stripe.com/...,1500=https://buy.stripe.com/...`
- `WOOFER_PAYMENT_CURRENCY=usd`
- `WOOFER_PUBLIC_WEB_BASE_URL=http://127.0.0.1:8001`

When Stripe product/price IDs are available, Woofer should use those canonical Stripe catalog objects rather than ad-hoc inline `price_data`.
When donation payment links are available, prefer those for lightweight public support surfaces.

Current web surfaces:
- `/account/verification/` for the application-ready checklist and optional Woofer Verified upgrade
- `/support/` for one-time Woofer donations
- `/applications/respond/<application_id>/<token>/` for the rescue-side Woofer org portal

Stripe webhook endpoint:
- `POST /api/v1/stripe/webhook`

Recommended Stripe events:
- `identity.verification_session.processing`
- `identity.verification_session.verified`
- `identity.verification_session.requires_input`
- `identity.verification_session.canceled`
- `checkout.session.completed`
- `checkout.session.async_payment_succeeded`
- `checkout.session.async_payment_failed`
- `checkout.session.expired`

Product meaning:
- `Application-ready` is the free application unlock and requires complete contact details, proof of residence, and at least one home photo
- `Woofer Verified` is the one-time paid identity trust layer and higher application tier
- background checks remain a future product and should stay out of current copy

### Rescue payout onboarding
Woofer now includes a Stripe Connect rescue-onboarding layer so adoption payments stay inside Woofer instead of leaking out to direct email.

Current rescue-side behavior:
- each application email includes a Woofer org portal link
- the org portal exposes a `Woofer payouts` section
- that section creates a Stripe Connect connected account if one does not exist
- Woofer opens Stripe-hosted onboarding/update links for the rescue
- Woofer syncs the account state on return
- adoption payment requests stay locked until the rescue account is payout-ready

Current readiness rules:
- `stripe_connected_account_id` must exist
- Stripe transfer capability must be active
- Stripe payout capability must be active
- only then can the org create an adoption payment request in Woofer

Recommended live validation:
1. open an org portal link from a real application
2. click `Set up Woofer payouts`
3. finish Stripe onboarding in test mode
4. return to Woofer and confirm the portal shows `Woofer payouts ready`
5. create an adoption payment request and verify the adopter sees it in the application hub

Reference docs:
- [Stripe Connect marketplace onboarding](https://docs.stripe.com/connect/marketplace/tasks/create)
- [Stripe Account Links v2](https://docs.stripe.com/api/v2/core/account-links/create)
- [Stripe destination charges](https://docs.stripe.com/connect/destination-charges)

### Beta release gate
Use the Beta release gate when you want one publish-readiness pass instead of running production checks by hand:

    cd C:\Users\rossm\woofer
    .\backend\scripts\beta_release_gate.ps1

Default behavior:
- runs backend prod settings tests
- runs web prod settings tests
- runs backend `check --deploy`
- runs web `check --deploy`
- runs backend `collectstatic --dry-run`
- runs web `collectstatic --dry-run`
- validates `docker-compose.prod.yml`

Optional:
- include container builds too:

    .\backend\scripts\beta_release_gate.ps1 -IncludeDockerBuild

### Destructive local reset
If the local Postgres volume is beyond repair and you are okay losing local data:

    cd C:\Users\rossm\woofer
    docker compose down -v
    .\backend\scripts\db_doctor.ps1

_________________________________
#### Data refresh workflow (MVP)
-Woofer uses canonical models (Organization, Pet) and ingests via provider adapters.
 RescueGroups ingestion supports dry-run and write modes.
-Provider locking (safety)
 ingest_provider uses a DB lock record (ProviderSyncState) to prevent overlapping runs.
 If you see an error that the provider is locked, 
 it means another run is active (or a prior run crashed).

#### DRY RUN
1.) Sync all (DRY RUN) — safe (no DB writes)
-Exercises full ingestion + enrichment codepaths inside a transaction, then rolls back.

-Expected output: organizations_created | pets_created / updated | pets_deactivated (simulated)
		risk_backfilled | mode=DRY_RUN | No database changes are persisted.

	cd C:\Users\rossm\woofer\backend
	.\.venv\Scripts\Activate.ps1
	python manage.py sync_all --provider rescuegroups --limit 25 --dry-run

#### WRITE
2.) Sync all (WRITE) — real DB writes
Fetches, ingests, deactivates missing pets, backfills risk flags,
**backfills organization geos (ZIP → lat/lon)**, then enriches missing AI descriptions.

-This will:
- Fetch provider data
- Upsert organizations + pets
- Mark missing pets INACTIVE
- Update last_seen_at
- Backfill risk flags
- Backfill org latitude/longitude from postal_code (geo_source="ZIP")
- Enrich missing AI descriptions

-Expected output: pets_created / updated, pets_deactivated, risk_backfilled, mode=WRITE

    cd C:\Users\rossm\woofer\backend
    .\.venv\Scripts\Activate.ps1
    python manage.py sync_all --provider rescuegroups --limit 200

Optional:
- Disable geo backfill (rare; useful for debugging):
    python manage.py sync_all --provider rescuegroups --limit 200 --no-backfill-geo


#### Override lock (use cautiously)
3.) Use --force only when you are confident no other ingestion is running.

	python manage.py ingest_provider --provider rescuegroups --limit 200 --force --lock-owner manual_override


---------------------------------------
#### Geocoding (Offline ZIP centroids) 

Woofer now supports deterministic, offline geocoding for Organizations using ZIP centroids.

- Source of truth dataset: `backend/adoption/data/us_zip_centroids.csv`
- Lookup service: `ZipGeoService` (offline, deterministic, no network calls)

When geocoding runs:
- During ingestion/upsert, if an Organization has a valid `postal_code` and is missing lat/lon,
  we resolve ZIP → (lat, lon) from the offline dataset and store:
  - `latitude`, `longitude`
  - `geo_source="ZIP"`
  - `geo_updated_at=now()`

Overwrite rules (safety):
- We DO NOT overwrite existing non-ZIP geocoding.
  If `geo_source` is set to something other than "" or "ZIP", ingestion will leave lat/lon unchanged.

Why this matters:
- Distance filtering in the pets feed depends on org lat/lon for accurate radius filtering.


------------------
##### Smoke checks
-Backend: pets feed (enveloped)
-Expected: top-level ok: true | data.items array | each item has canonical fields (pet_id, name,			organization, etc.)

	curl.exe -H "X-Woofer-Dev-User: web_smoke_user" "http://127.0.0.1:8000/api/v1/pets?limit=5"

##### Geo sanity checks (MVP)
Verify org geos exist after sync_all:

    python manage.py shell
    >>> from adoption.models import Organization
    >>> Organization.objects.filter(latitude__isnull=False, longitude__isnull=False).count()


---------------------------------------
##### Web Demo Validation 
Open:
http://127.0.0.1:8001/

1.) Like a pet
2.) Apply to a pet

Visit:
/applications/
/interests/

Verify applications show:
Pet name - Organization name + location - Status - Submitted timestamp - Apply hint (if present)
 - Continue link (if apply_url exists) - Interests show saved pets list

---------------------------------------
##### Alpha Sprint Exit Flow
After MVP, sprint branches should use `alpha-sprint-<major>.<minor>-<scope>`.

Before starting the next alpha sprint branch:
- run focused backend tests for the sprint feature
- run focused web tests for the sprint feature
- run the full backend suite with `.\.venv\Scripts\python manage.py test --keepdb`
- run `manage.py check` in both `backend` and `web`
- run `.\backend\scripts\alpha_sprint_live_smoke.ps1 -KeepRunning`
- open the live local pages and do a real spot-check

Real-data rule:
- local alpha sprint validation should use real provider data only
- synthetic feeds should be purged with `python manage.py purge_synthetic_data --yes`
- `seed_demo` now requires `--allow-synthetic`

When finished with the live check:
- run `.\backend\scripts\alpha_sprint_stop_live_smoke.ps1`

