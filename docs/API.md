# CivicLens — REST API contract

Base path `/api`. JSON everywhere except uploads (`multipart/form-data`) and images.
Auth: `Authorization: Bearer <jwt>`. Interactive docs while the backend runs: `http://localhost:8000/docs`.

**Error envelope** (all non-2xx):
```json
{ "error": { "code": "validation_error", "message": "Human readable", "details": [ ... ] } }
```
Common codes: `validation_error` 422 · `unauthorized` 401 · `forbidden` 403 · `not_found` 404 · `conflict` 409 ·
`rate_limited` 429 (with `Retry-After`) · `file_too_large` 413 · `invalid_image` 400 · `ai_unavailable` 503.

**Pagination**: `?page=1&page_size=20` (max 100) → `{ "items": [...], "total": n, "page": 1, "page_size": 20 }`.

## Public / meta
| Method & path | Auth | Description |
|---|---|---|
| `GET /api/health` | – | Liveness probe |
| `GET /health` | – | Application liveness and database connectivity probe |
| `GET /api/health/db` | – | Database readiness check |
| `GET /health/db` | – | Database readiness check |
| `GET /api/meta` | – | Enums, departments, limits, AI mode/model/readiness, demo-data flag |
| `GET /api/stats/public` | – | Open / resolved / total counts and category split (demo records flagged) |
| `GET /api/reports/public` | – | Map + feed list. Filters: `category`, `status`, `min_severity`, `q`, `limit` (≤ 500) |
| `GET /api/reports/{public_id}` | optional | Report detail; fields depend on viewer (public / owner / officer) |
| `GET /api/reports/{public_id}/image` | – | Re-encoded photo (404 if none) |

## Auth
| Method & path | Auth | Description |
|---|---|---|
| `POST /api/auth/register` | – | `{email, full_name, password, preferred_language}` → `{access_token, user}` (role is always `citizen`) |
| `POST /api/auth/login` | – | `{email, password}` → `{access_token, token_type, user}` (throttled) |
| `GET /api/auth/me` | any | Current user |
| `PATCH /api/auth/me` | any | `{full_name?, preferred_language?}` |

## Citizen workflow
| Method & path | Auth | Description |
|---|---|---|
| `POST /api/reports/drafts` | citizen | multipart: `image?`, `note`, `lat`, `lng`, `address_text?`, `location_tags?` (comma list), `locale`, `run_ai` → draft with AI analysis + duplicate candidates |
| `GET /api/reports/drafts/{draft_id}/image` | owner | Draft image preview |
| `POST /api/reports` | citizen | `{draft_id, decision: "create"|"support_existing", category?, existing_public_id?, confirm_not_civic?}` |
| `GET /api/reports/mine` | citizen | Reports I filed or support, with `my_role` |
| `POST /api/reports/{public_id}/support` | citizen | "I'm affected too" |
| `DELETE /api/reports/{public_id}/support` | citizen | Withdraw support |

## Officer workflow (role `officer`)
| Method & path | Description |
|---|---|
| `GET /api/officer/queue` | Filters: `status`, `category`, `department`, `min_severity`, `assignee` (`me`/`unassigned`/id), `q`, `sla` (`breached`), `sort` (`priority`/`newest`/`sla`), pagination |
| `GET /api/officer/officers` | Assignable officers |
| `POST /api/officer/reports/{public_id}/status` | `{status, note?}` — transition rules enforced; `resolved`/`rejected` require a note |
| `POST /api/officer/reports/{public_id}/assign` | `{officer_id|null, note?}` |
| `POST /api/officer/reports/{public_id}/category` | `{category, note?}` — re-routes department |
| `POST /api/officer/reports/{public_id}/severity` | `{severity 1-5, note}` |
| `POST /api/officer/reports/{public_id}/priority` | `{override_level|null, note?}` — `low/medium/high/critical` |
| `POST /api/officer/reports/{public_id}/notes` | `{note, visibility: "public"|"internal"}` |
| `POST /api/officer/reports/{public_id}/merge` | `{into_public_id, note?}` — marks as duplicate, moves supporters |
| `GET /api/officer/analytics?days=30` | Totals, status/category/severity split, daily trend, SLA, grid hotspots |
| `POST /api/officer/brief` | `{days, language}` → AI (or template) brief with provenance (throttled) |
| `GET /api/officer/brief/latest` | Most recent brief |

## Key response shapes
`ReportSummary`: `public_id, category, severity, severity_source, status, priority_level, supporters, lat, lng, address_text, summary, has_image, is_demo, created_at, updated_at, department, ai:{provenance, model_name, category_confidence}`.

`ReportDetail` = summary + `analysis` (AI assessment with reasoning), `priority` (rule-based breakdown), `timeline`, and for owner/officer `note_original`, `complaint_letter`.

`Draft`: `{id, expires_at, analysis, duplicates:[{public_id, similarity, distance_m, verdict, report}], ai:{provenance, model_name}}`.

`analysis.provenance` ∈ `live_ai | mock_ai | demo_seed | none` — the UI must display it.
