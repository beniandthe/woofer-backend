# Beta Sprint 17.5: Brand System and Logo Direction

## Goal
Give Woofer a clear visual identity and brand foundation so the upcoming web overhaul has a real system to build on instead of just a prettier version of the current UI.

## Scope
- establish the first Woofer brand system document
- define a logo direction and shared wordmark treatment
- set brand typography, color tokens, and tone principles
- apply a light identity pass to the shared shell without turning this into the full 17.6 redesign

## Initial Targets
- a documented brand system covering logo, palette, typography, and voice
- a reusable Woofer mark or wordmark asset in the web app
- shared brand tokens in the CSS foundation
- a more distinctive top-level shell that still keeps the app calm and uncluttered

## Boundaries
- do not redesign every page in depth yet
- do not add decorative chrome that fights the product
- do not overload the app with multiple accent colors or noisy branding devices
- keep the identity warm, modern, and welcoming rather than overly playful or juvenile

## Deliverables
- Woofer brand system doc
- initial logo or wordmark asset
- shared shell branding updates in the web app
- tests and smoke coverage to confirm the shell still behaves cleanly

## Implementation Notes
- the settled logo direction is a lowercase wordmark with a larger navy paw followed by a smaller teal paw in place of the `oo`
- the shell refresh is intentionally restrained so 17.6 still owns the deeper visual overhaul
- brand expression currently lives in the top bar, typography, palette tokens, and shared documentation
- the tone stays welcoming and premium without drifting into mascot-heavy or overly cute branding
- typography now follows the logo direction: rounded brand/display styling with a calmer UI/body companion
- hierarchy is being codified with a limited font set, clearer size roles, and more readable text spacing

## Verification
- web tests
- backend and web `manage.py check`
- live smoke against the normal web flow
