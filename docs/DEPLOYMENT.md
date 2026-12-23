# Deployment Guidance

This repository is not a turnkey hosted deployment. Before a public deployment, select and configure production infrastructure for each component.

## Frontend

- Run `npm run build`.
- Serve `frontend/dist` from a static host or web server.
- Configure reverse proxy routing for `/api`.
- Set `VITE_API_BASE_URL` only when a direct API origin is intentionally used.
- GitHub Pages deployment is automated by `.github/workflows/pages.yml`; its project-site base path is `/CivicLens/`.
- The Pages site hosts only the frontend. Set the Actions variable `VITE_API_BASE_URL` to a publicly reachable backend API URL before building if using a separately hosted backend.

## Backend

- Run with an ASGI server such as Uvicorn behind HTTPS.
- Set `APP_ENV=production`.
- Set a high-entropy `SECRET_KEY`.
- Set an explicit allow-list for `CORS_ORIGINS`.
- Do not enable demo seeding in production.
- Provision persistent uploads and database storage.

## Database

SQLite is not suitable for every production workload. For multi-instance deployments, use a managed SQL database and introduce migrations before deploying schema changes.

## AI

- Store `GEMINI_API_KEY` in a secret manager or host environment.
- Never expose it through `VITE_*` variables.
- Choose mock or live AI explicitly.
- Monitor quotas and runtime provider failures.

## Operations

- Use HTTPS and an appropriate reverse proxy.
- Add centralized logs and metrics.
- Replace in-process rate limiting for multi-instance deployments.
- Back up the database and uploaded files.
- Use private vulnerability reporting and dependency update tooling.
