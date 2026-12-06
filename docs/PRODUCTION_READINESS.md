# BULK SHARE — Deployment & Production Readiness Runbook

**Status:** Development/demo platform. This document is a launch gate, not a claim of security certification.

## 1. Keep demo and real production completely separate

| Setting | Public evaluation demo | Real production |
|---|---|---|
| Backend `ENVIRONMENT` | `demo` | `production` |
| Backend `DEMO_MODE` | `true` | `false` |
| Backend `DEBUG` | `false` | `false` |
| Backend `DEMO_JWT_SECRET` | Fresh randomly generated, 32+ chars | Not used |
| Frontend `VITE_DEMO_MODE` | `true` | `false` |
| Database | Demo-only PostgreSQL/SQLite, no real PII | Dedicated, separately credentialed PostgreSQL |
| Payments/fulfillment | Clearly simulated | **Not supported yet** |
| Supabase Auth | Dedicated demo project (optional) | Dedicated production project, properly configured |

**Do not point the public demo role switcher or backend at a real-user database.**
The demo admin persona is a deliberate evaluation shortcut and must never reach real accounts.

## 2. Before you merge security changes

1. Back up the database; test a restoration on a disposable instance.
2. Inspect every pull request and ensure GitHub Actions (backend, frontend, browser) passes.
3. Review the current demo hosting settings: Render `ENVIRONMENT=demo` and `DEMO_MODE=true`; Render `DATABASE_URL` must refer to demo-only records.
4. Generate `DEMO_JWT_SECRET` in Render; never copy a sample secret to public hosting.
5. Set `VITE_DEMO_MODE=true` in the demo Vercel project to retain the demo switcher. New frontend builds default it to false.
6. Verify `CORS_ORIGINS` contains only approved frontend origins. Remove localhost in real production.
7. Configure Supabase Auth project URL and JWT verification on the backend. Verify issuer/audience and asymmetric JWKS, plus legacy HS256 when applicable.
8. In real production use `DEMO_MODE=false`, `DEBUG=false`, independent secrets, database, and Supabase project.

## 3. Smoke checks after deployment

```text
GET /api/v1/health -> 200
GET /api/v1/ready  -> 200 only when database is reachable
GET /api/v1/users/me without a token -> 401
GET /api/v1/admin/disputes as customer -> 403
POST /api/v1/users/demo-login in real production -> 403
```

Manual group journey:
- Create Akash Group, reload, change your profile neighborhood, confirm the group stays under My Buying Groups.
- Join with a second independent account, add sealed packs, verify price × quantity.
- Publish demand, collect valid supplier quote, accept households, lock order; confirm that incomplete confirmations cannot lock.
- Reload during every transition and confirm group timeline and order persist.
- Verify that users cannot retrieve another household's order allocation, address, disputes, or private audit log.

## 4. Database and operational continuity

- Choose managed Postgres with encrypted-at-rest storage and private network / restricted IP access.
- Set up automated backups with tested restore process. Record Recovery Point Objective and Recovery Time Objective.
- Keep Alembic migrations in version control. Take backup before migrating real database.
- Configure staging before production, and deploy only after checks pass.
- Set error tracking, API response-time metrics, HTTP 5xx alerts, login failure alerts, disk/database capacity monitoring, and audit-log retention rules.
- Never log passwords, access tokens, service-role keys, full shipping addresses or payment credentials.
- Use dedicated least-privilege environment secrets; rotate compromised keys.
- Enforce HTTPS and reviewed security headers, CSRF strategy if cookie-based sessions are introduced, and rate limits backed by a shared datastore for multi-instance deployments.
- Establish incident response and rollback process; document who can disable login, procurement and payments during an incident.

## 5. Security assessment and payments

Before any live transaction or real personal data:
- Complete an OWASP ASVS-aligned assessment for authentication, authorization, object ownership, XSS, CSRF, injection, file/URL handling and API abuse.
- Run dependency audits (`npm audit`, `pip-audit`), secret scanning and penetration testing. Fix high/critical findings and pin tested versions.
- Verify email/password and Google OAuth in a **real** Supabase project, including session refresh and logout.
- Complete requirements for Indian food commerce, supplier verification, consumer grievances, privacy and data retention with appropriate professionals.
- Integrate a legitimate payment provider **only after** legal and business setup; use gateway-hosted payment collection, signed webhook verification, idempotency keys, refunds and reconciliation.
- Define inventory/availability, delivery service levels, damaged items, customer support escalation and responsibility for grocery sales.
- Never store card details directly in BULK SHARE.

## 6. Rollback

- Halt new deployments and disable real-money actions when incidents occur.
- Roll back the frontend/backend together to their previous compatible releases.
- Avoid blindly rolling back destructive DB migrations. Restore from tested backup only after evaluating data created since the migration.
- Re-run readiness, protected API permission checks and a checkout smoke test before resuming service.

**Release policy:** no claim of production readiness until CI, browser journeys, security review, operational backup/recovery, and real hosting checks are complete.
