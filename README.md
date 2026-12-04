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

Create a Django admin account when needed:

```powershell
docker compose run --rm backend python manage.py createsuperuser
```

The current frontend is a presentation preview with clearly labeled sample data; it is not connected to live BSK City records or frontend authentication.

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

Run backend schema and test checks from the repository root:

```powershell
docker compose run --rm backend python manage.py check
docker compose run --rm backend python manage.py makemigrations --check --dry-run
docker compose run --rm backend python manage.py migrate
docker compose run --rm backend python manage.py test tests
```

The Django test runner creates an isolated database and applies migrations to it. Do not edit migrations that have already been applied; create a new migration for schema changes. See [backend/README.md](./backend/README.md) for backend, API, authentication, and upload details.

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
