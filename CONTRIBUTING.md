# Contributing to CivicLens

Thank you for considering a contribution. CivicLens uses React/Vite on the frontend and FastAPI/SQLAlchemy on the backend.

## Development setup

1. Read [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).
2. Create `backend/.env` from `backend/.env.example`.
3. Use mock AI mode unless live Gemini behavior is part of the change.
4. Keep API keys and local databases out of commits.

## Before submitting

Run the smallest relevant test suite, then:

```powershell
cd backend
python -m pytest -v

cd ../frontend
npm test
npm run build
npm run test:contract
```

The contract tests require a running backend in mock mode with seeded demo data.

## Pull requests

- Keep changes focused and preserve existing behavior.
- Add tests for bug fixes and new behavior.
- Update API documentation when endpoints or response shapes change.
- Do not replace intentional mock/demo behavior with hardcoded frontend data.
- Never include credentials, private uploads or local database files.
- Describe manual verification in the pull request.

## Reporting

Use the GitHub issue templates for bugs and feature requests. For security-sensitive findings, follow [SECURITY.md](SECURITY.md) instead of opening a public issue.
