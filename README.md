# BSK City Construction Operations

Development foundation for the BSK City construction and project management platform. The approved technical direction and project status are recorded in [architecture.md](./architecture.md), [implementation-plan.md](./implementation-plan.md), and [MASTER-TRACKER.md](./MASTER-TRACKER.md).

## Prerequisites

- Docker Desktop with Docker Compose v2 for the complete development stack.
- Optional local tools: Python 3.12 or newer, Node.js 24, and npm.

Docker Compose is the recommended setup: it runs Django, PostgreSQL, Redis, Celery, and the React development server together.

## Start the development stack

Run these commands from the repository root in PowerShell:

```powershell
if (-not (Test-Path .env)) {
  Copy-Item .env.example .env
}
docker compose config --quiet
docker compose up --build -d
docker compose run --rm backend python manage.py migrate
docker compose ps
```

The `.env` copy is optional if the local development defaults are suitable. This command preserves an existing `.env`; edit it if you need to change local settings. The Compose file uses a repository-specific project name to keep its containers and volumes separate from other Compose projects.

Open:

- Frontend: <http://localhost:5173>
- Django admin: <http://localhost:8000/admin>
- API route prefix: `http://localhost:8000/api/` (see the backend guide for available routes)

Create the initial platform administrator when needed:

```powershell
docker compose run --rm backend python manage.py createsuperuser
```

Before anyone can sign up, the administrator should create an active organization in Django admin at <http://localhost:8000/admin>. Local Compose enables public registration by default. The sign-in page then offers account creation for the seeded organization roles; Super Administrator accounts remain admin-provisioned. Set `ALLOW_PUBLIC_SIGNUP=false` to disable self-registration. New accounts receive the selected role in the selected organization immediately, so keep this setting enabled only in trusted development/test environments.

The frontend signs in to live project and operational APIs. See [frontend/README.md](./frontend/README.md) for connected workflows and remaining placeholders.

## Environment configuration

Compose reads the root `.env` file. `.env.example` contains local-only values and is ignored by Git after copying to `.env`.

| Variable | Development default | Purpose |
|---|---|---|
| `POSTGRES_DB` | `bsk_city` | PostgreSQL database name |
| `POSTGRES_USER` | `bsk_city` | PostgreSQL development account |
| `POSTGRES_PASSWORD` | `bsk-city-dev-password` | PostgreSQL development password |
| `DJANGO_SECRET_KEY` | Local-only placeholder | Django signing key; replace outside local development |
| `DJANGO_DEBUG` | `true` | Enables Django debug mode for local development |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1,backend` | Comma-separated hosts accepted by Django |
| `MAX_UPLOAD_SIZE_BYTES` | `10485760` | Provisional 10 MiB upload cap; permitted types and limits still require confirmation |

These settings are not a production configuration. Do not use the example credentials, development secret, or debug mode in a deployed environment. Production hosting, secret management, and the file-storage provider remain open project decisions.

## Production Docker deployment

The separate `docker-compose.production.yml` is the production-oriented stack; use it by itself, without `docker-compose.yml`. It builds Gunicorn backend and static frontend images, keeps PostgreSQL and Redis off published host ports, requires explicit Django/database/Redis secrets, disables public registration and debug mode, and persists uploads/static assets. On each deployment, a one-shot `setup` service waits for PostgreSQL and Redis, applies database migrations, collects static files, and optionally creates the initial Django superuser. The backend and worker wait for setup to complete successfully. The frontend listens on internal port 8080 for Coolify or another TLS-terminating reverse proxy; the port is not published directly on the host. The proxy must validate the host and overwrite `X-Forwarded-Proto` with `https` for TLS requests; Django redirects HTTP to HTTPS and trusts that header.

Prepare a production environment file and replace every placeholder with unique secrets. Use a URL-safe Redis password (letters, digits, `_`, `-`) because Redis also appears in Django/Celery connection URLs:

```powershell
Copy-Item .env.production.example .env.production
# Edit .env.production and replace all CHANGE_ME values.
docker compose -f docker-compose.production.yml --env-file .env.production config --quiet
docker compose -f docker-compose.production.yml --env-file .env.production build
docker compose -f docker-compose.production.yml --env-file .env.production run --rm backend python manage.py check --deploy
docker compose -f docker-compose.production.yml --env-file .env.production up -d
docker compose -f docker-compose.production.yml --env-file .env.production ps
```

For Coolify deployments where the terminal is unavailable, set `DJANGO_SUPERUSER_USERNAME`, `DJANGO_SUPERUSER_EMAIL`, and `DJANGO_SUPERUSER_PASSWORD` in the Coolify environment. The `setup` service automatically creates that account on first deployment. Leave all three blank to skip account creation. On later deployments an existing superuser is left untouched, including its password; rotate that password through Django admin or a secure management session. To run a one-off Django management command outside Coolify's terminal, run it in the backend container with `docker compose ... exec backend python manage.py <command>` from a host with Docker access.

Set `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS` to the real application hostname and HTTPS origin. HSTS defaults to one year; lower or disable it only when required for a controlled pre-production check. Terminate TLS at a managed load balancer or reverse proxy and keep its trust boundary restricted to this deployment. The checked-in example contains placeholders and must not be used to launch the stack.

`check --deploy` can report the remaining HSTS recommendations to enable `includeSubDomains` and preload. They are intentionally not enabled by default because they affect every subdomain and require confirmed HTTPS coverage and domain-owner approval.

This Compose profile is a production-ready container baseline, not a deployment to a specific host: image registry, TLS provider, external monitoring, off-host backup policy, and production storage provider still need environment-specific setup. Pin built images to immutable tags or digests in the release pipeline.

### Temporary HTTP testing with Coolify's generated URL

Coolify's generated `sslip.io` test URL is HTTP-only. Do not change it to HTTPS; Coolify notes that Let's Encrypt rate-limits the shared `sslip.io` zone. For a temporary demo only, set `DJANGO_ALLOW_INSECURE_HTTP_TESTING=true`, `DJANGO_SECURE_HSTS_SECONDS=0`, and `DJANGO_CSRF_TRUSTED_ORIGINS=http://<generated-hostname>`. Keep `DJANGO_ALLOWED_HOSTS` as the bare hostname. This disables HTTPS redirects and secure session/CSRF cookies; the app emits a startup warning. Do not use real accounts, passwords, confidential uploads, or operational data in this mode. Set the flag back to `false` and use HTTPS before any real use.

For the Coolify domain, select service `frontend`, use internal port `8080`, and keep the generated `http://` scheme. An `sslip.io` hostname resolves to the IP embedded in it; that address must be reachable from outside your network, and the Coolify proxy must receive inbound traffic on ports 80 and 443. If Coolify detected a private or carrier-NAT address, configure the actual public IP or use a tunnel/VPS.

### Runtime health, logs, and errors

`GET /health/` checks a live PostgreSQL query and a Redis write/read and returns `200 {"status":"ok"}` or `503 {"status":"unavailable"}` without exposing connection details. Compose uses this readiness check for the backend and frontend; Redis and PostgreSQL retain their native health checks, and the Celery worker periodically checks its broker response. Every Django response includes an `X-Request-ID`; backend logs record that ID, method, path, status, and duration. Gunicorn and Nginx write access and error logs to container output.

Inspect service state and follow logs with:

```powershell
docker compose -f docker-compose.production.yml --env-file .env.production ps
docker compose -f docker-compose.production.yml --env-file .env.production logs -f backend worker frontend
```

Unexpected API exceptions are logged with their traceback and request ID; clients receive only a generic 500 error envelope. Never add request bodies, authorization headers, or credentials to application logs. Forward container logs and health state to the selected host monitoring service for retention and alerting; automated external notifications and error tracking remain host-specific.

## Migrations and tests

## Local demo data

For visual development and role-by-role UI verification, seed a synthetic organization with the Django management command:

```powershell
docker compose run --rm backend python manage.py seed_demo
```

The command is repeatable and creates the `BSK City Demo Workspace` organization, demo role accounts, projects, hierarchy records, planning records, site reports, workers, contractors, supplier/catalogue records, stock balances, budgets, and expenses.

All seeded content is fictional and labeled `DEMO` or `Demo`. The default password for the demo accounts is `Demo-Access-2026`; override it with `--password <password>` if needed. Use only in local test environments.

Run backend schema and test checks from the repository root:

```powershell
docker compose run --rm backend python manage.py check
docker compose run --rm backend python manage.py makemigrations --check --dry-run
docker compose run --rm backend python manage.py migrate
.\test.ps1 tests.test_inventory_stock
.\test.ps1 -All
```

Use named test modules or test methods for routine changes; run the full suite with `-All` at phase or release checkpoints. The helper requires an explicit target and will not default to all tests. The Django runner creates an isolated test database and applies migrations to it. Do not edit migrations that have already been applied; create a new migration for schema changes. See [backend/README.md](./backend/README.md) for focused test examples and backend details.

## Frontend checks

To run the frontend outside Docker:

```powershell
Set-Location frontend
npm ci
npm run dev
```

Run its validation commands from the `frontend` directory:

```powershell
npm run lint
npm run build
```

See [frontend/README.md](./frontend/README.md) for frontend-specific notes.

## Logs and shutdown

```powershell
docker compose logs -f backend
docker compose down
```

The PostgreSQL and media volumes persist when the stack is stopped. Avoid `docker compose down --volumes` unless you intentionally want to permanently delete the local database and uploaded files.

## Back up and restore local data

Back up both PostgreSQL and uploaded media; they are stored in separate Docker volumes. Run from PowerShell at the repository root. The example creates local-only archives under the ignored `backups` directory:

```powershell
$backupDir = Join-Path (Get-Location) "backups"
New-Item -ItemType Directory -Force $backupDir | Out-Null
docker compose exec -T db sh -lc 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom --no-owner --no-acl --file=/tmp/bsk-city-database.dump'
docker compose cp db:/tmp/bsk-city-database.dump (Join-Path $backupDir "database.dump")
docker compose exec -T backend tar -czf /tmp/bsk-city-media.tar.gz -C /app/media .
docker compose cp backend:/tmp/bsk-city-media.tar.gz (Join-Path $backupDir "media.tar.gz")
```

Keep the two archives together and store an additional copy outside this machine for disaster recovery. To verify a database archive without touching the working database, copy it into the database container, restore it to a new scratch database, inspect it, then drop only that scratch database:

```powershell
docker compose cp (Join-Path $backupDir "database.dump") db:/tmp/bsk-city-database.dump
docker compose exec -T db sh -lc 'createdb -U "$POSTGRES_USER" bsk_city_restore_test && pg_restore -U "$POSTGRES_USER" --dbname=bsk_city_restore_test --no-owner --no-acl --exit-on-error /tmp/bsk-city-database.dump'
docker compose exec -T db sh -lc 'psql -U "$POSTGRES_USER" -d bsk_city_restore_test -c "\\dt" && dropdb -U "$POSTGRES_USER" bsk_city_restore_test'
```

Restore media into a temporary directory for inspection; never extract a test restore over `/app/media`:

```powershell
docker compose cp (Join-Path $backupDir "media.tar.gz") backend:/tmp/bsk-city-media.tar.gz
docker compose exec -T backend sh -lc 'mkdir -p /tmp/bsk-city-media-restore && tar -xzf /tmp/bsk-city-media.tar.gz -C /tmp/bsk-city-media-restore && find /tmp/bsk-city-media-restore -type f -print'
docker compose exec -T backend rm -rf /tmp/bsk-city-media-restore /tmp/bsk-city-media.tar.gz
```

The P7-07 restore check used a custom-format PostgreSQL dump and compared row counts for all 73 public tables after restoring to a scratch database. It also extracted the media archive into a temporary directory and matched all 11 file paths and SHA-256 hashes. Temporary artifacts and the scratch database were removed afterward.

These steps are a tested local procedure, not a production backup service. Production still needs a confirmed storage provider, encrypted off-host retention, backup scheduling, and recovery objectives before deployment sign-off.


Organization: BSK City Demo Workspace
Password for all demo accounts: Demo-Access-2026
- demo.executive
- demo.manager
- demo.engineer
- demo.procurement
- demo.finance




sudo docker exec backend-ydxrlf11fextpkwvjepzgxfn-20261210T024700 python manage.py migrate --noinput
sudo docker exec backend-ydxrlf11fextpkwvjepzgxfn-20261210T024700 python manage.py collectstatic --noinput
sudo docker exec -it backend-ydxrlf11fextpkwvjepzgxfn-20261210T024700 python manage.py createsuperuser


DJANGO_SUPERUSER_USERNAME, 
DJANGO_SUPERUSER_EMAIL,
DJANGO_SUPERUSER_PASSWORD