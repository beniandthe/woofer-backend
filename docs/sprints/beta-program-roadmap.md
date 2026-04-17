# Beta Program Roadmap

## Beta Goal
Take Woofer from a polished alpha into a launchable, intelligent web product with a clear brand, AI-assisted pet understanding, reliable data flow, and a repeatable deployment path.

Beta should make Woofer feel:

- smarter
- more trustworthy
- more branded
- easier to publish

## Guiding Principles
- Keep the product light and welcoming even as the system gets more capable.
- Use AI to improve clarity, fit, and trust, not to create noisy filler.
- Keep all generated output reviewable and grounded in canonical provider data.
- Ship web first. Use mobile as a second-stage consumer of the same product system.

## Core Workstreams
### 1. AI Pet Intelligence
- generate cleaner pet summaries and structured fit signals
- use photo understanding to improve media quality and pet context
- keep enrichment auditable, reversible, and testable

### 2. Data and Canonical Integration
- persist AI enrichment and review state cleanly in the core data model
- support re-enrichment as provider data changes
- keep operator review paths for held, promoted, or questionable content

### 3. Brand and UX Overhaul
- develop logo, tone, and visual identity
- overhaul the web UI without adding clutter
- keep interaction language warm, optimistic, and calm

### 4. Web Launch and Deployment
- harden production settings and runtime shape
- establish web publishing and deployment workflow
- treat mobile as a follow-on phase after the web product is stable

## Suggested Beta Sprint Sequence
### 17.1 Beta foundation and AI roadmap
- define Beta workflow, sprint sequencing, and AI boundaries
- identify canonical enrichment surfaces and evaluation approach

### 17.2 AI enrichment foundation
- add canonical storage and service boundaries for generated pet summaries and fit signals
- keep new enrichment off by default until evaluation passes

### 17.3 Photo intelligence and media review
- add AI-assisted photo captioning, quality tagging, and guardrails for weak or misleading imagery

### 17.4 Enrichment persistence and review loop
- add review state, reprocessing rules, and operator visibility for generated content

### 17.5 Brand system and logo direction
- establish identity system, typography, color language, and logo concepts

### 17.6 Web UX overhaul
- apply the new brand system to the core web flows without adding clutter

### 17.7 Web deployment and production integration
- lock production env flow, hosting path, health checks, static handling, and deployment steps

### 17.8 Landing, auth, account, and trust gating
- add public entry, sign-in, account creation, and a real account layer
- gate applications behind verification-ready trust signals
- make rescue handoff and acknowledgement feel intentional and reviewable

### 17.9 Publish readiness and release gates
- add release-grade health endpoints and production verification flow
- centralize deploy checks, static validation, and publish readiness commands
- make Beta release validation repeatable instead of manual

### 18.0 Mobile readiness
- prepare API and design system alignment for a later mobile client without splitting focus yet

## Beta Exit Criteria
Beta is ready to hand off to a fuller release cycle when:

- AI enrichments are useful, stable, and clearly bounded
- the web app has a distinct and coherent brand identity
- the database and sync pipeline support generated and canonical content together
- the product can be deployed repeatably on web
- the core adoption loop feels complete from discovery through application follow-up

## Beyond Beta
`v1.1` should start after Beta is stable and published, focusing on expansion rather than foundational cleanup.
