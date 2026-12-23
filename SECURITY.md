# Security Policy

## Supported versions

Security fixes are applied to the latest default branch. No released versions are currently published.

## Reporting a vulnerability

Do not open a public issue for a suspected vulnerability.

Please report suspected vulnerabilities privately by using GitHub's private vulnerability reporting for this repository, when enabled, or contact the repository maintainer through their GitHub profile.

Include:

- affected component and route;
- reproduction steps;
- relevant logs or request/response details;
- impact assessment;
- suggested remediation, if known.

Do not access other users' data or disrupt the service while verifying a finding.

## Secret handling

Never commit `backend/.env`, database files, upload directories, Gemini API keys or JWT signing secrets. If a key is exposed:

1. revoke or rotate it;
2. remove it from source and Git history;
3. regenerate local environment files;
4. review service/provider logs for misuse.

This repository does not guarantee production readiness or security certification.
