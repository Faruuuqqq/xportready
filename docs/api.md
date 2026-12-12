# Interactive API walkthrough

Run the authenticated local profile from the README. Open http://localhost:8000/docs for Swagger UI or http://localhost:8000/redoc for reference documentation. The same-origin frontend proxies API calls. Use synthetic data only; the local HTTP origin is http://localhost:3000 for the Compose frontend profile.

```bash
BASE=http://localhost:3000
ORIGIN=http://localhost:3000
# Run in a private directory; the cookie file is a credential. Demo credentials only.
umask 077
curl -fsS -c cookies.txt -H "Origin: $ORIGIN" -H 'Content-Type: application/json' \
  -d '{"email":"demo@example.test","password":"synthetic-password"}' "$BASE/api/auth/register"
# If already registered, use /api/auth/login with the same body.
PID=$(curl -fsS -b cookies.txt -H "Origin: $ORIGIN" -H 'Content-Type: application/json' \
  -d '{}' "$BASE/api/projects/demo" | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')
curl -fsS -b cookies.txt "$BASE/api/projects/$PID/report"
curl -fsS -b cookies.txt -H "Origin: $ORIGIN" -H 'Content-Type: application/json' \
  -d '{"question":"Apa dokumen pelengkap PEB?"}' "$BASE/api/projects/$PID/advisor"
curl -fsS -b cookies.txt -H "Origin: $ORIGIN" -X POST "$BASE/api/projects/$PID/assessments"
curl -fsS -b cookies.txt -H "Origin: $ORIGIN" -X POST "$BASE/api/auth/logout"
rm -f cookies.txt
```

For Swagger authenticated mutations, the browser origin must match the configured XPORTREADY_ORIGIN; use the same-origin API via the frontend or configure an isolated direct API profile before testing. Never disable origin validation for public deployment.

| Group | Representative routes |
|---|---|
| Auth | POST /api/auth/login, GET /api/auth/session, POST /api/auth/logout |
| Projects | POST /api/projects/demo, GET /api/projects/{pid}/report |
| Document | POST /api/projects/{pid}/documents/{kind}, PUT .../fields |
| Async jobs | POST /api/projects/{pid}/document-jobs/{kind}, GET .../{jid}, POST .../{jid}/retry, POST .../{jid}/apply |
| Advisor | POST /api/projects/{pid}/advisor |
| Assessment | POST /api/projects/{pid}/assessments, POST .../{rid}/review |
| Organization | GET /api/organizations, PUT /api/organizations/{oid}/members |

Optional jobs and PostgreSQL-only assessment/organization features need their respective profiles. Expected responses include 401 for missing authentication, 404 for inaccessible projects, 413 for oversized requests, 429 for rate limits, and 503 for unavailable rate protection. Status 202 means accepted for processing, not completed.
