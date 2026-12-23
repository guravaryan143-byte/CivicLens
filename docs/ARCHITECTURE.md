# CivicLens — Architecture

CivicLens turns a citizen's photo and short note (English, Hindi or Marathi) into a triaged, routed,
de-duplicated civic complaint, and gives officers a prioritised queue with explainable assessments.

SDG 11 — Sustainable Cities and Communities.

## 1. System overview

```
┌────────────────────────┐        REST/JSON (JWT)        ┌─────────────────────────────────────┐
│ React + Vite + Tailwind│ ────────────────────────────► │ FastAPI                              │
│  • Citizen: report,    │                               │  routers → services → SQLAlchemy     │
│    track, map          │ ◄──────────────────────────── │                                      │
│  • Officer: queue,     │                               │  ┌───────────── AI provider ───────┐ │
│    analytics, brief    │                               │  │ GeminiProvider  (AI_MODE=live)  │─┼─► Gemini API
│  • Leaflet + OSM tiles │                               │  │ MockProvider    (AI_MODE=mock)  │ │   (vision, text,
└──────────┬─────────────┘                               │  └──────────────────────────────────┘ │    embeddings)
           │ tiles                                       │  uploads/ (re-encoded JPEG, no EXIF)  │
           ▼                                             │  SQLite (civiclens.db)                │
   OpenStreetMap                                         └─────────────────────────────────────┘
```

The browser never talks to Gemini. The API key lives only in `backend/.env`.

## Mermaid system view

```mermaid
flowchart LR
    Citizen[Citizen browser] --> Frontend[React/Vite]
    Officer[Officer browser] --> Frontend
    Frontend -->|REST /api + Bearer JWT| API[FastAPI]
    API --> Auth[Auth and RBAC]
    API --> Services[Draft, report and analytics services]
    Services --> ORM[SQLAlchemy]
    ORM --> Database[(SQLite or configured SQL database)]
    Services --> Uploads[(Validated re-encoded uploads)]
    Services --> AI[AI provider factory]
    AI -->|mock| Mock[Mock keyword provider]
    AI -->|live| Gemini[Gemini API]
    Frontend -->|Map tiles| OSM[OpenStreetMap]
```

## 2. AI pipeline (one citizen submission)

1. **Draft** `POST /api/reports/drafts` — image is validated, re-encoded and stored; note + location saved.
2. **Vision + NLP** (one Gemini multimodal call, structured JSON): is it a civic issue, category, severity 1–5,
   reasoning for both (in the user's language and English), hazards, English summary of the note,
   detected language, draft formal complaint.
3. **Embedding** of `visual description + note summary + landmark` (`gemini-embedding-001`, 768 dims, L2-normalised).
4. **Duplicate search**: open reports within `DUPLICATE_RADIUS_M`, same category, cosine similarity
   ≥ threshold. Candidates are *suggestions*; the citizen decides ("support existing" vs "this is different").
5. **Confirm** `POST /api/reports` — the server uses the stored draft analysis (the client cannot forge AI output).
6. **Rule-based priority** is computed from severity, location sensitivity, community support and age.

### AI vs rule-based — kept separate everywhere
| Item | Produced by | Shown as |
|---|---|---|
| category, severity, reasoning, hazards, summary, complaint letter | Gemini (or Mock) | "AI assessment" + provenance badge |
| duplicate candidates | embeddings (Gemini) + geo rule | "Possible duplicate" with similarity and distance |
| priority score and level, SLA deadline | deterministic formula | "Rule-based priority" with a point breakdown |
| officer overrides | human | named in the timeline |

### Honesty model (provenance)
Every analysis row stores `provenance`: `live_ai` | `mock_ai` | `demo_seed` | `none`.
* `AI_MODE=live` requires `GEMINI_API_KEY`; the app refuses to start without it. **It never silently falls back to mock.**
* If a live call fails at runtime the API returns `503 ai_unavailable`; the citizen may continue *without* AI
  (manual category, provenance `none`).
* `AI_MODE=mock` shows a global banner and a "MOCK" badge on every AI field.
* Seeded records are `is_demo=true`, provenance `demo_seed`, and are labelled "Demo data".

## 3. Data model

| Table | Purpose |
|---|---|
| `users` | citizen / officer accounts (bcrypt over SHA-256 pre-hash), preferred language, department (officers) |
| `departments` | routing targets (roads, waste, lighting, drainage, water, general) |
| `reports` | the complaint: location, category (+source), severity (+source), status, SLA, priority cache, embedding |
| `report_analyses` | 1:1 AI (or demo) assessment: provenance, model, full structured result, latency |
| `report_events` | audit timeline; `visibility` = public / internal |
| `report_supporters` | "I'm affected too" (composite key) |
| `analysis_drafts` | server-side pre-submission analysis (expires in 2 h, consumed on confirm) |
| `ai_briefs` | generated officer briefs with provenance (`live_ai` or `template`) |

## 4. Security model

* Auth: JWT (HS256, 8 h) — role and active flag re-read from the database on every request.
* RBAC: `citizen` and `officer`; officer endpoints under `/api/officer/*` via a dependency.
* Passwords: ≥ 8 chars with a letter and a digit; login throttled per IP+email; AI endpoints throttled per user.
* Uploads: size cap while streaming, decoded with Pillow (JPEG/PNG/WebP only), pixel-bomb guard, orientation
  fixed, **EXIF/GPS stripped by re-encoding**, random file names, stored outside any static route.
* Prompt-injection hardening: the citizen note is wrapped as untrusted data, delimiter-stripped, and every AI output
  is schema-validated and clamped (category enum, severity 1–5); AI output never triggers actions.
* Secrets: `.env` only, `SecretStr` in settings, never logged or returned. CORS allow-list. Security headers.
* Privacy note: the Gemini free tier may use submitted content to improve Google products — do not upload
  photos of identifiable people.

## 5. Verification strategy
| Layer | Tooling | Notes |
|---|---|---|
| Backend | `pytest` (104 tests) | in-process app + mock provider; the Gemini provider is exercised with a **stubbed SDK client** |
| Frontend | Vitest + Testing Library (29 tests) | component and flow tests run on **real API payloads** exported by `backend/tools/export_fixtures.py` |
| Contract | `npm run test:contract` (4 tests) | the real client code against a running backend |
| Browser | headless Chromium script (not shipped) | both journeys, 12 screens, console/network errors captured |
| Live AI | `python -m app.cli check-ai` | the only way to verify real Gemini behaviour — it must be run with a real key |

## 6. Folder structure
See the project tree in the root `README.md`. Diagrams: `docs/images/architecture.png`, `docs/images/pipeline.png`.

![System architecture](images/architecture.png)

![AI vs rule-based pipeline](images/pipeline.png)
