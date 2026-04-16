## Beta Sprint 17.8: Landing, Auth, and Account Foundation

### Goal
Give Woofer a real public entry point and the first durable account layer for Beta web.

### Why This Sprint
Woofer's product loop now feels strong enough that the next missing layer is identity:
- a public landing page for first-time visitors
- real sign up and sign in
- a clean account-aware app shell
- a path away from dev-only assumptions

### Scope
- add a public landing page at `/`
- move the signed-in product surface to `/app/`
- add web sign up, sign in, and sign out flows
- pass backend session auth through the web layer
- redirect expired sessions back into sign in gracefully
- keep the shell light and brand-consistent

### Non-Goals
- rescue billing or payments
- full role/permissions matrix
- mobile-specific auth work
- removing local dev auth fallback entirely

### Implementation Notes
- backend session auth remains the source of truth
- web stores backend `sessionid` and `csrftoken` in its own session for pass-through requests
- public and app shells share one visual language, but use different nav density
- app routes should assume authenticated usage and return users to sign in when backend auth expires

### Exit Criteria
- `/` renders a public Woofer landing page
- `/app/` renders the signed-in feed experience
- users can sign up, sign in, and sign out from the web app
- account-aware nav and redirects behave cleanly
- targeted backend and web tests cover the new auth flow
- local smoke verifies landing, login shell, and app shell
