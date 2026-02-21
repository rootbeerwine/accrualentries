# QBO Accrual Entries (Expense-Side MVP)

This app adds a small **in-QBO monitoring/settings surface** and automates prepaid accrual Journal Entries for **Bills, Expenses, and Checks** (QBO Purchase for Expense/Check).

## What it does (for accountants)
When a user writes this strict phrase in a **line description**:

- `for the period 2026-01-01 - 2026-03-31`
- `for the period 01/01/2026 - 03/31/2026`

the app:
1. Detects that exact trigger (case-insensitive, strict formats).
2. Validates full-month boundaries (start must be day 1, end must be month-end).
3. Creates:
   - 1 reclass JE on transaction date (Dr Prepaid, Cr original expense account)
   - monthly recognition JEs on each month-end in the range (Dr expense, Cr Prepaid)
4. Uses equal monthly amounts with last-month true-up.
5. If edited, it reverses prior generated JEs and regenerates schedule.

If not valid, it records **Needs review** and posts no JE.

---

## Intuit Developer setup
1. Create an Intuit app (QuickBooks Online + Payments not required).
2. Add redirect URI: `https://<your-host>/auth/callback`.
3. Add webhook URL: `https://<your-host>/webhooks`.
4. Copy Client ID / Client Secret.
5. In app settings, set scopes to include `com.intuit.quickbooks.accounting`.
6. Install app to your QBO sandbox company.

Reference docs:
- OAuth 2.0: https://developer.intuit.com/app/developer/qbo/docs/develop/authentication-and-authorization/oauth-2.0
- Webhooks: https://developer.intuit.com/app/developer/qbo/docs/develop/webhooks
- JournalEntry API: https://developer.intuit.com/app/developer/qbo/docs/api/accounting/all-entities/journalentry

## Environment variables
Copy `.env.example` to `.env` and fill:
- `DATABASE_URL`
- `REDIS_URL`
- `TOKEN_ENCRYPTION_KEY` (Fernet key)
- `INTUIT_CLIENT_ID`
- `INTUIT_CLIENT_SECRET`
- `INTUIT_REDIRECT_URI`
- `INTUIT_WEBHOOK_VERIFIER_TOKEN`

Generate Fernet key:
```bash
python - <<'PY'
from cryptography.fernet import Fernet
print(Fernet.generate_key().decode())
PY
```

## Run locally with Docker
```bash
docker compose up --build
```
App: `http://localhost:8000`

## Migrations
```bash
docker compose run --rm web alembic upgrade head
```

## ngrok for OAuth + webhooks
1. Start app locally on port 8000.
2. Start ngrok:
```bash
ngrok http 8000
```
3. Use the https ngrok URL in Intuit redirect URI and webhook URL.
4. Update `.env` with the same callback URL and restart app.

## Install into sandbox company
1. Open `http://localhost:8000/auth/start`.
2. Authorize against sandbox company.
3. You are redirected to `/dashboard`.

## End-to-end testing steps
1. In QBO sandbox, create Bill/Expense/Check.
2. Add trigger phrase on one line description.
3. Save transaction.
4. Ensure webhook arrives (HTTP 200 at `/webhooks`).
5. Check `/dashboard` for `Applied` and JE ids in DB (`accrual_entries`).

## Troubleshooting
- OAuth redirect mismatch: ensure URI exactly matches Intuit app config.
- Webhook signature fails: verify `INTUIT_WEBHOOK_VERIFIER_TOKEN`.
- Missing permissions: ensure accounting scope granted.
- Rate limits / 429: worker should retry (TODO extension for backoff policy).
- No JEs created: inspect `Needs review` reason on dashboard.

## Security notes
- Tokens are encrypted at rest using Fernet (`TOKEN_ENCRYPTION_KEY`).
- Do not log raw QBO payloads in production.
- Rotate encryption keys with planned token re-encryption runbook.

## MVP acceptance checklist
- [ ] Create expense with trigger line => JEs created correctly.
- [ ] Edit amount => old JEs reversed + new JEs posted.
- [ ] Remove trigger => JEs reversed and no recreation.
- [ ] Partial-month range => Needs review, no JEs.
- [ ] Duplicate webhook => no duplicate JEs.

## Project layout
- `app/` FastAPI app, QBO integration, accrual engine, templates
- `migrations/` Alembic migrations
- `tests/` unit tests for parser/math/hash/idempotency/JE payload builders
- `docker-compose.yml` app + postgres + redis + worker
