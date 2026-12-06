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


Organization: BSK City Demo Workspace
Password for all demo accounts: Demo-Access-2026
- demo.executive
- demo.manager
- demo.engineer
- demo.procurement
- demo.finance