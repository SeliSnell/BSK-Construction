# Backend

Initial Django project scaffold for the BSK City Construction & Project Management Platform.

## Local development

Use Python 3.12+ and install the backend dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py check
python manage.py migrate
python manage.py runserver
```

Without `DB_ENGINE`, the backend uses SQLite for a lightweight local startup. Docker Compose configures PostgreSQL, Redis, and Celery for the application stack.

`DJANGO_DEBUG` defaults to enabled for local development. Before running with debug disabled, set `DJANGO_SECRET_KEY` to a secure environment-provided value and configure `DJANGO_ALLOWED_HOSTS`. Do not use the development fallback secret in a deployed environment.

## Docker Compose

From the project root, copy `.env.example` to `.env` if you want to override the local development defaults, then start the services:

```powershell
if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
}
docker compose up --build -d
docker compose run --rm backend python manage.py migrate
```

The PostgreSQL data directory uses a persistent Docker volume. The credentials in `.env.example` and Compose defaults are for local development only and must not be used in a deployed environment.

## Migrations and tests

Create and apply schema migrations from the project root:

```powershell
docker compose run --rm backend python manage.py makemigrations --check --dry-run
docker compose run --rm backend python manage.py migrate
docker compose run --rm backend python manage.py test tests
```

The Django test runner creates an isolated test database and applies migrations before running tests. Keep migration files in source control; do not edit an applied migration to change the database schema.

## File storage

Uploads use Django's `STORAGES["default"]` interface. Local development uses `FileSystemStorage` under `backend/media` and Docker Compose persists it in the `media_data` volume shared by the backend and worker. `DJANGO_MEDIA_ROOT` may override the local storage directory, and `MAX_UPLOAD_SIZE_BYTES` configures the upload size cap (10 MiB by default).

`config.file_storage.validate_uploaded_file` currently allows PDF, JPEG, PNG, and WebP files and checks their signatures as well as their extensions. `store_uploaded_file` writes under an opaque generated name through the configured storage backend. No media URL is exposed by the API or development URL configuration; future download endpoints must enforce authorization. The file-type and size defaults are an initial technical baseline and should be confirmed before operational uploads.

## API response contract

Successful API endpoints should use `config.api.responses.api_response`:

```json
{
  "message": "Project created.",
  "data": {},
  "errors": null
}
```

DRF validation errors use the same top-level keys, with field errors in `errors` and `data` set to `null`. Paginated responses keep `count`, `next`, `previous`, and `results` inside `data`. Unhandled server exceptions are not converted into success-shaped responses.

## Authentication

The API uses JWT bearer authentication:

- `POST /api/auth/token/` obtains an access and refresh token using a username and password.
- `POST /api/auth/token/refresh/` rotates a refresh token and issues a new access token.
- `POST /api/auth/logout/` blacklists the submitted refresh token.
- `GET /api/auth/me/` returns safe identity fields and the user's active, scoped role assignments and permission codes.

Access tokens expire after 10 minutes; refresh tokens expire after one day and rotate on use. Logout revokes refresh capability; an already-issued access token remains valid until its short expiry. Account self-registration is not enabled. Django's configured password validators are applied when passwords are set through Django's supported user-management workflows.

Organizations, departments, role templates, permission grants, and user role assignments are initially managed through the Django admin. Baseline permission codes and role templates are seeded by migration. Roles are assigned to an organization and may optionally be scoped to a project. Permission checks use active database assignments rather than JWT claims so administrative changes take effect without waiting for token refresh. Project assignments currently store a UUID scope reference until the later project-permission hardening task adds the project foreign key.

## Project hierarchy and project management

- `GET|POST /api/projects/developments/` manages developments within organization scope.
- `GET|POST /api/projects/phases/` manages development phases.
- `GET|POST /api/projects/categories/` manages configurable project categories.
- `GET|POST /api/projects/` manages projects; detail, update, partial-update, and delete operations use `/api/projects/<project-id>/`.
- `GET /api/projects/<project-id>/workspace/` returns project hierarchy context and permission-keyed workspace modules.
- `GET|POST /api/projects/work-packages/` manages project work packages under planning permissions; detail, update, partial-update, and delete use `/api/projects/work-packages/<work-package-id>/`.
- `GET|POST /api/projects/tasks/` manages project tasks under planning permissions; detail, update, partial-update, and delete use `/api/projects/tasks/<task-id>/`.
- `GET|POST /api/projects/task-dependencies/` manages task links within a project; detail, update, partial-update, and delete use `/api/projects/task-dependencies/<dependency-id>/`.
- `GET|POST /api/projects/milestones/` manages project milestones under planning permissions; detail, update, partial-update, and delete use `/api/projects/milestones/<milestone-id>/`.
- `GET /api/projects/<project-id>/schedule/` returns the project work-package, task, milestone, and dependency schedule snapshot.
- `GET /api/projects/<project-id>/progress/` returns derived project and work-package progress from active task records.
- `GET /api/projects/<project-id>/activity/` returns paginated project audit activity for users with `audit-view`; supports `action` and `entity_type` filters.
- `GET|POST /api/projects/team-members/` manages project team assignments under workforce permissions.
- `GET|POST /api/projects/contractors/` manages organization contractors under contractor permissions.
- `GET|POST /api/projects/contractor-assignments/` manages project contractor assignments under contractor permissions.
- Project lists support organization, development phase, category, status, priority, and text search filters.

Project creation validates organization consistency across the selected development phase and category, date relationships, active project-manager role scope, uniqueness, and approved budget constraints. Project status and CRUD actions create safe audit metadata without storing request payload values.

## Site reporting

- `GET|POST /api/site/reports/` manages daily, weekly, monthly, and periodic project reports under `site-reports-submit` or `site-reports-review` visibility.
- `POST /api/site/reports/<report-id>/submit/` submits a draft or returned report.
- `POST /api/site/reports/<report-id>/review/` approves or returns a submitted report for users with `site-reports-review`.
- `GET|POST /api/site/activities/` manages structured report activities; work packages and tasks must belong to the report project.
- `GET|POST /api/site/workforce-deployments/` manages project workforce deployments under `workforce-view`/`workforce-manage`.
- `GET|POST /api/site/attendance/` manages attendance against a deployment and site report under workforce permissions.

Reports are project-scoped and preserve submit/review audit metadata. Submitted reports cannot be edited or deleted; activities cannot be changed after report submission. Workforce deployment, equipment, materials, photographs, and issue workflows remain separate later tasks.

## Audit trail

The append-only `AuditLog` model records actor, action, entity, organization/project scope, timestamp, summary, and safe metadata. Existing organization and access-control admin changes are recorded with changed field names only; field values, credentials, and request payloads are not captured. Future API/domain operations should call `apps.audit.services.record_audit_event` explicitly, including for status and approval transitions. Audit events are read-only in Django admin and filtered by active `audit-view` grants at organization or matching project scope; superusers can view all events.
