# AI Integration

CivicLens keeps AI assessment separate from deterministic issue priority.

## Providers

### Mock provider

Enabled with `AI_MODE=mock`.

- Uses category and risk keywords.
- Does not inspect uploaded photos.
- Generates provenance `mock_ai`.
- Can generate deterministic mock embeddings and template briefs.
- Clearly labels mock output in API metadata and the UI.

### Live Gemini provider

Enabled with `AI_MODE=live`.

- Requires `GEMINI_API_KEY`.
- Refuses to start if the key is missing.
- Uses the configured model for report analysis.
- Uses an embedding model for duplicate comparison.
- Does not silently switch to mock mode on provider failure.

## Citizen pipeline

```mermaid
sequenceDiagram
    participant Citizen
    participant API
    participant Provider
    participant Database

    Citizen->>API: POST multipart report draft
    API->>API: Validate and re-encode image
    API->>Provider: Analyze note and optional image
    Provider-->>API: Structured assessment
    API->>Provider: Embed report text
    Provider-->>API: Embedding
    API->>Database: Search nearby reports
    API-->>Citizen: Draft plus duplicate candidates
    Citizen->>API: Confirm create or support existing
    API->>Database: Persist report and audit event
```

## Priority separation

Category, severity and reasoning are assessment outputs. Priority is calculated independently from severity, sensitive location, community support and report age.

## Verification

```powershell
python -m app.cli check-ai
python -m app.cli check-ai --image C:\path\to\photo.jpg --language mr
```

The Gemini key and submitted content stay in the backend process. Review the provider terms and privacy implications before submitting identifiable photos.
