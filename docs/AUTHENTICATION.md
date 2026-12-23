# Authentication and Authorization

## Authentication flow

```mermaid
sequenceDiagram
    participant Browser
    participant API
    participant Database

    Browser->>API: POST /api/auth/register or /api/auth/login
    API->>Database: Read or create user
    API-->>Browser: JWT access token and public user fields
    Browser->>API: Authorization: Bearer <JWT>
    API->>Database: Re-read active user and role
    API-->>Browser: Role-authorized response
```

## Passwords

- Public registration always creates a citizen.
- Passwords are validated for minimum length and character requirements.
- Stored passwords use bcrypt after the application's SHA-256 pre-hash flow.
- Officers are created through local tooling or database administration, not public registration.

## JWT behavior

- The backend signs JWTs using `SECRET_KEY`.
- Protected requests require `Authorization: Bearer <token>`.
- Role and active state are re-read from the database for each request.
- The frontend stores the token in `sessionStorage`; closing the tab removes it.

## Authorization

- Citizen-only routes reject officer accounts.
- Officer-only routes reject anonymous and citizen accounts.
- Public report responses do not include citizen-only notes or original complaint fields.
- Citizen-owned and officer-visible fields are selected by the report serializers.
