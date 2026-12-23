# Database Design

The application uses SQLAlchemy 2 models. SQLite is the default local database and is defined by `DATABASE_URL` in [backend/.env.example](../backend/.env.example).

## Entity overview

| Entity | Responsibility |
|---|---|
| `Department` | Civic department codes and display names |
| `User` | Citizen/officer identity, role, language and active state |
| `Report` | Public report identity, location, category, severity, status, priority and SLA |
| `ReportAnalysis` | One structured assessment and provenance/model metadata per report |
| `ReportEvent` | Public or internal audit timeline entries |
| `ReportSupporter` | Citizen support for a report |
| `AnalysisDraft` | Server-side pre-confirmation analysis and duplicate candidates |
| `AIBrief` | Stored officer brief content, language and source provenance |

## Relationships

```mermaid
erDiagram
    DEPARTMENT ||--o{ USER : contains
    DEPARTMENT ||--o{ REPORT : routes
    USER ||--o{ REPORT : reports
    USER o|--o{ REPORT : assigned
    REPORT ||--o| REPORT_ANALYSIS : has
    REPORT ||--o{ REPORT_EVENT : audited_by
    USER ||--o{ REPORT_EVENT : actor
    REPORT ||--o{ REPORT_SUPPORTER : supported_by
    USER ||--o{ REPORT_SUPPORTER : supports
    USER ||--o{ ANALYSIS_DRAFT : creates
    USER ||--o{ AI_BRIEF : creates
```

## Operational notes

- `Base.metadata.create_all` initializes tables.
- No migration framework is currently included.
- SQLite is appropriate for local development and small deployments.
- PostgreSQL or another SQL database can be selected through `DATABASE_URL`, subject to validation and a migration strategy.
- Local database files, WAL files and uploads must not be committed.
