# Local Development

## Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -m app.cli seed
python -m uvicorn app.main:app_factory --factory --reload --port 8000
```

Set a secure local `SECRET_KEY` and leave `AI_MODE=mock` until a real Gemini key is available.

## Frontend

```powershell
cd frontend
npm install
npm run dev
```

Vite proxies `/api` to `http://127.0.0.1:8000` by default.

## Seeded accounts

The seeded demo password comes from `DEMO_PASSWORD` in `backend/.env`.

- Citizen: `citizen@civiclens.demo`
- Roads officer: `officer.roads@civiclens.demo`
- Waste: `officer.waste@civiclens.demo`
- Lighting: `officer.lighting@civiclens.demo`
- Drainage: `officer.drainage@civiclens.demo`
- Water: `officer.water@civiclens.demo`

Use demo accounts only in local or explicitly demo environments.

## Tests

```powershell
cd backend
python -m pytest -v

cd ../frontend
npm test
npm run build
```

With the backend running:

```powershell
cd frontend
npm run test:contract
```

## Cleaning local artifacts

Do not commit `.venv`, `node_modules`, `dist`, `.env`, SQLite databases or uploads.
