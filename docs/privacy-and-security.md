# Privacy and Security Guidelines

> **Status:** Baseline policy aligned with [PROJECT_CONTEXT.md](../PROJECT_CONTEXT.md). Enforcement will be implemented across upcoming feature phases.

## 1. Data Collection & Consent

- Obtain explicit, recorded consent before collecting or processing borrower financial evidence.
- Collect only information necessary for profile building and verification (data minimization).
- Do not implement continuous location tracking.

## 2. Access Control & Document Protection

- Enforce strict **Role-Based Access Control (RBAC)** separating `Borrower` and `Administrator` capabilities, plus ownership checks so borrowers can only access their own records and files.
- Store uploaded evidence documents in a **private local backend directory** (`backend/private_uploads/`), completely outside static/public web roots.
- Serve document downloads exclusively through authenticated, role-authorized backend endpoints.
- Validate uploaded file types, sizes, and sanitized storage filenames before persisting to disk.

## 3. Auditability & Secrets Hygiene

- Maintain audit log entries for consent events, evidence verification decisions, and sensitive administrative actions.
- Keep secrets, `.env` files, credentials, and uploaded user documents out of Git history via `.gitignore`.
- Do not assume local processing alone guarantees privacy; apply authentication, authorization, and secure transport practices consistently.
