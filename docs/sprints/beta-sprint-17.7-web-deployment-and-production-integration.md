# Beta Sprint 17.7: Web Deployment and Production Integration

## Goal
Give Woofer a real production runtime shape for the web app so deployment stops being theoretical and starts becoming repeatable.

## Scope
- harden backend and web production settings
- add container runtime shape for backend, web, and postgres
- establish a production compose path and entrypoints
- document the deployment env contract and verification steps

## First Slice
- secure production defaults for Django backend and web
- gunicorn-based container entrypoints
- production `docker-compose` path for local deploy validation
- documentation updates for production envs and deploy checks

## Guardrails
- keep deployment config explicit and readable
- do not entangle production shape with dev-only auth shortcuts
- preserve the current local developer workflow
- keep web-first as the primary deployment target
