# Portable VPS staging (no AWS required)

This standalone Compose profile targets a small isolated Linux staging instance on any provider (or local Docker). It uses Caddy TLS, the Next.js frontend, a non-root FastAPI process, PostgreSQL and Redis quotas. Only the reverse proxy binds host ports. It does not provision a VPS, activate billing, deploy live AI, enable public registration, or include background OCR workers, object storage, monitoring or learned retrieval. Do not merge it with local overlays. Use synthetic data only.

## Local TLS validation

```bash
cp infrastructure/staging/example.env .env.staging
chmod 600 .env.staging
# Replace POSTGRES_PASSWORD in .env.staging with output of:
openssl rand -hex 32
docker compose --env-file .env.staging -f compose.staging.yaml up -d --build
docker compose --env-file .env.staging -f compose.staging.yaml exec web python -m scripts.provision_account demo@example.test
```

The operator CLI prompts for a password and refuses to replace an existing account. Registration is disabled. Caddy issues a local certificate for localhost; trust only the local test CA on your own test machine, or use curl with its CA file. Never bypass certificate verification for a real deployment. The CI smoke test copies the local CA and verifies TLS, cookie security, account login, registration denial, protected data access and demo creation.

```bash
docker compose --env-file .env.staging -f compose.staging.yaml cp edge:/data/caddy/pki/authorities/local/root.crt ./local-staging-ca.crt
curl --cacert ./local-staging-ca.crt https://localhost/api/health
```

## Before deploying on a VPS

Use a dedicated synthetic staging server, choose a budget, ensure firewall limits access, point a DNS hostname at the server if needed, and review remaining advisory matches and identity controls. Change XPORTREADY_HOST to the verified hostname and choose XPORTREADY_BIND deliberately. Keep the default loopback binding for local testing; public port binding is not automatic. Caddy can obtain a trusted certificate for a suitable public DNS hostname if its ACME challenge requirements are met. Do not expose PostgreSQL, Redis or FastAPI directly. Use a fresh random hex DB password and maintain protected backups. No credentials in repository, command-line arguments or client build variables.

The current API intentionally does not trust forwarding headers; auth quotas behind Caddy share the direct proxy peer. This is suitable for small operator-controlled staging but not a public multi-user availability guarantee. Before public full-stack use, add reviewed edge rate limiting, verified identity, file malware checks, resource limits/monitoring, backup scheduling, and a full security review. Live Gemini and optional services require separate explicit configuration and testing.

```bash
docker compose --env-file .env.staging -f compose.staging.yaml down
```

This stops containers but retains data volumes. Do not add -v unless intentionally deleting the staging database and certificates. Billing is controlled by the hosting provider, not Compose.
