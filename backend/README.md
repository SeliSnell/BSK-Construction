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

`DJANGO_DEBUG` defaults to enabled for local development. With debug disabled, startup fails unless the deployment provides a unique `DJANGO_SECRET_KEY` of at least 50 characters, disables `ALLOW_PUBLIC_SIGNUP`, sets a non-development `POSTGRES_PASSWORD`, configures explicit `DJANGO_ALLOWED_HOSTS`, and provides `DJANGO_CACHE_URL` for shared Redis throttling. The Compose defaults remain for trusted local development only. Login is limited to 10 attempts per minute and token refresh to 60 per minute; deploy multiple backend instances with the shared Redis cache so limits apply across instances.

Before deployment, also configure HTTPS termination and secure cookie, HSTS, and proxy settings for the actual hosting environment. `python manage.py check --deploy` reports those transport-related checks; they are part of P7-08 because the proxy and TLS topology must be known before enabling them safely. Access and refresh tokens are currently held in browser `sessionStorage`, so preventing script injection in the frontend remains an important defense.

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

## Demo visualization data

```powershell
docker compose run --rm backend python manage.py seed_demo
docker compose run --rm backend python manage.py seed_demo --password "Your-Demo-Password-2026"
```

This repeatable local command creates synthetic accounts, an organization, projects, planning records, site reports, workforce, contractors, procurement/catalogue, inventory balances, finance budgets, and expenses. Demo accounts share the selected password and are clearly labeled. They are not verified BSK City records and should not be used outside trusted development environments.

Create and apply schema migrations from the project root:

```powershell
docker compose run --rm backend python manage.py makemigrations --check --dry-run
docker compose run --rm backend python manage.py migrate
```

The full rollback round-trip is verified by `tests.test_migration_rollback`. Run it with `docker compose run --rm backend python manage.py test tests.test_migration_rollback`; Django creates an isolated test database, reverses its complete migration graph, reapplies the leaf migrations, and then discards the test database. Do not use `migrate <app> zero` on a shared or seeded development database as a rollback test.

Use the root `test.ps1` helper for tests. It requires explicit Django test labels, so normal runs stay focused; a full suite run requires the explicit `-All` switch:

```powershell
# One module
.\test.ps1 tests.test_inventory_stock

# Related modules
.\test.ps1 tests.test_inventory_stock tests.test_site_reports

# One test class or method
.\test.ps1 tests.test_inventory_stock.InventoryStockAPITests.test_balance_endpoint_is_read_only_and_scoped

# Reuse Django's test database when repeating the same target
.\test.ps1 tests.test_inventory_stock -KeepDb

# Full regression suite, only at a checkpoint
.\test.ps1 -All
```

While implementing a task, run the narrowest relevant module or class and any directly affected integration module. Run the full suite at phase or release checkpoints, not after every edit. The helper stops without running anything if no test labels or `-All` are supplied. Django still creates an isolated test database and applies migrations for a new test database; `-KeepDb` asks Django to retain and reuse that test database. Keep migration files in source control; do not edit an applied migration to change the database schema.

## File storage

Uploads use Django's `STORAGES["default"]` interface. Local development uses `FileSystemStorage` under `backend/media` and Docker Compose persists it in the `media_data` volume shared by the backend and worker. `DJANGO_MEDIA_ROOT` may override the local storage directory, and `MAX_UPLOAD_SIZE_BYTES` configures the upload size cap (10 MiB by default).

`config.file_storage.validate_uploaded_file` currently allows PDF, JPEG, PNG, and WebP files and checks their signatures as well as their extensions. `store_uploaded_file` writes under an opaque generated name through the configured storage backend. No public media URL is exposed; site report files are downloaded only through a report-permission-checked API endpoint. The file-type and size defaults are an initial technical baseline and should be confirmed before operational uploads.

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
- `GET /api/auth/signup-options/` returns active organizations and sign-up eligible user roles when `ALLOW_PUBLIC_SIGNUP=true`.
- `POST /api/auth/register/` creates a user and assigns the selected role to the selected organization. It validates password strength, duplicate usernames/emails, and active organization/role membership; requests are rate limited to 10 per hour.

Access tokens expire after 10 minutes; refresh tokens expire after one day and rotate on use. Logout revokes refresh capability; an already-issued access token remains valid until its short expiry. Account self-registration is not enabled. Django's configured password validators are applied when passwords are set through Django's supported user-management workflows.

Public registration is intended for trusted development/testing only because the registrant chooses an organization role and gets its permissions immediately. The local Compose stack enables it; set `ALLOW_PUBLIC_SIGNUP=false` in other environments. The `super-administrator` role is never available through public registration and must be provisioned by an administrator. Create the first Django superuser with `python manage.py createsuperuser`, then use Django admin to create an active organization before users register. Contractor/subcontractor registrations must select an active project in that organization and receive project-scoped access. Organizations, departments, role templates, permission grants, and role assignments can also be managed through Django admin. Baseline permission codes and role templates are seeded by migration. Roles are assigned to an organization and may optionally be scoped to a project. Permission checks use active database assignments rather than JWT claims so administrative changes take effect without waiting for token refresh. Project assignments currently store a UUID scope reference until the later project-permission hardening task adds the project foreign key.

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

## Workforce and contractor claims

- `GET|POST /api/workforce/workers/` manages organization-scoped worker records under `workforce-view`/`workforce-manage`.
- `GET|POST /api/workforce/deployments/` manages project workforce deployments; `GET|POST /api/workforce/attendance/` records attendance against deployments. Both are scoped to active workforce permissions.
- `GET|POST /api/contractors/contracts/` lists or creates project contracts; filter by `project`, `assignment`, `status`, or `contract_type`.
- `GET|POST /api/contractors/progress-submissions/` lists or creates draft contractor progress claims; filter by `project`, `contract`, or `status`.
- `POST /api/contractors/progress-submissions/<submission-id>/submit/` submits a draft or returned claim. `POST .../<submission-id>/review/` approves or returns a submitted claim; a reviewer comment is required when returning it.

Contractors with `contractor-progress-submit` can create claims for contracts in their project scope and edit or submit only claims they created. `contractors-manage` users can manage claims and review submissions. Returned claims can be corrected and resubmitted; submissions are locked while under review. Contract reads are scoped by `contracts-view` or `contractors-manage`.

## Supplier and material catalogue

- `GET|POST /api/procurement/suppliers/` manages organization-scoped suppliers; detail, update, partial-update, and delete use `/api/procurement/suppliers/<supplier-id>/`.
- `GET|POST /api/inventory/materials/` manages organization-scoped material catalogue items; detail, update, partial-update, and delete use `/api/inventory/materials/<material-id>/`.
- `GET|POST /api/procurement/material-requests/` lists or creates project-scoped material requests; detail, update, partial-update, and delete use `/api/procurement/material-requests/<request-id>/`.
- A material request is created as a draft with one or more `items` (`material`, positive `quantity`, optional line `notes`), and may include `work_package`, `task`, `need_by`, `priority`, and `purpose`. The material name and unit are captured on each line for historical context.
- `POST /api/procurement/material-requests/<request-id>/submit/` submits a draft or returned request. Procurement users can `POST .../<request-id>/review/` with `decision: approved|returned` and an optional `reviewer_comment`. Requesters can edit returned requests and resubmit them. Submitted and approved requests are locked.
- `GET|POST /api/procurement/purchase-requests/` lists or creates purchase requests; detail, update, partial-update, and delete use `/api/procurement/purchase-requests/<purchase-request-id>/`.
- Purchase requests can only be created from an approved material request, one purchase request per material request. The request copies its item quantities, material/unit snapshots, and current catalogue unit-cost estimates. Submit with `POST .../<id>/submit/`; a user with `purchase-requests-approve` can review submitted requests with `decision: approved|returned` and an optional comment.
- `GET|POST /api/procurement/purchase-orders/` lists or creates supplier purchase orders from approved purchase requests; detail, update, partial-update, and delete use `/api/procurement/purchase-orders/<purchase-order-id>/`.
- Purchase orders contain one supplier and one or more lines from the approved purchase request, with quantity and GHS unit price. Multiple orders may split a request, but active order quantities across all orders cannot exceed the approved quantity for a line. `POST .../<id>/issue/` issues a draft order and `POST .../<id>/cancel/` cancels a draft or issued order.
- `GET|POST /api/procurement/deliveries/` lists or creates delivery records against issued orders; detail/update/delete use `/api/procurement/deliveries/<delivery-id>/`. A delivery includes its delivery note number/date and item lines with accepted and rejected quantities. Confirm a receipt with `POST .../<id>/confirm/`; only confirmed receipts count against ordered quantities. Drafts can be cancelled with `POST .../<id>/cancel/`.
- Confirming a delivery with accepted goods requires an active `stock_location` in the purchase order organization; the accepted quantities are recorded as receipt movements and increase that location's balance. Rejected quantities remain traceable on the receipt and do not increase stock.
- Supplier lists support `organization`, `status`, and `search` filters. Material lists support `organization`, `supplier`, `category`, `status`, and `search` filters.
- Material request lists support `project`, `work_package`, `task`, `requested_by`, `status`, and `priority` filters.
- Purchase request lists support `project`, `material_request`, and `status`; purchase order lists support `project`, `purchase_request`, `supplier`, and `status`; delivery lists support `project`, `purchase_order`, and `status`.
- Supplier read access uses `procurement-view` or `suppliers-manage`; supplier changes require `suppliers-manage`. Material reads use `inventory-view` or `inventory-manage`; changes require `inventory-manage`. Results are scoped to organizations with the corresponding active grants.
- Material requesters need `materials-request` within the project scope. Read access also accepts `procurement-view` or `procurement-manage`; review transitions require `procurement-manage`. Requests and status transitions are audited.
- Purchase request creation/submission requires `purchase-requests-submit`; review requires `purchase-requests-approve` and is separated from the submitting user. Purchase order creation, issue, and cancellation require `procurement-manage`. Delivery changes and receipt confirmation require `goods-receive` or `procurement-manage`, scoped to the project or organization. Procurement viewers may read deliveries. Receipt movements are audited with their delivery transition.
- Material records include unit of measure, optional category and default supplier, GHS unit cost, and reorder threshold. Supplier links must belong to the same organization.
- Create, update, and delete operations write audit events. Catalogue status supports active and inactive records; existing records remain available for historical references.

### Stock locations, balances, and movements

- `GET|POST /api/inventory/stock-locations/` lists or creates organization stock locations; detail/update/delete use `/api/inventory/stock-locations/<location-id>/`. A location may be an organization warehouse or tied to one project. Locations used by balances or movements cannot be deleted, and locations with stock on hand cannot be deactivated.
- `GET /api/inventory/stock-balances/` lists current per-material, per-location quantities. Filter by `organization`, `location`, or `material`.
- `GET|POST /api/inventory/stock-movements/` lists immutable movement history or records a transfer or positive/negative stock adjustment. Transfers require distinct source and destination locations; movements cannot make a balance negative. Adjustments require a reason or reference. Receipt movements are created only when a delivery is confirmed.
- `GET|POST /api/inventory/material-allocations/` lists or creates project allocations from an organization or same-project stock location into a project stock location. Creation records a stock transfer and returns the allocated and remaining quantities; an optional approved purchase-request line preserves request traceability.
- `POST /api/site/material-consumption/` requires an available `allocation` for new consumption. The allocation must belong to the selected project and have enough remaining quantity. Material name, identifier, and unit are snapshotted from the catalogue allocation; the endpoint records a consumption movement and reduces both the project balance and allocation remainder. Stock-linked consumption records cannot be edited or deleted.
- Inventory reads require `inventory-view` or `inventory-manage`; locations and manual movements require `inventory-manage`, scoped to the organization. Receipt movements are created under the `goods-receive` or `procurement-manage` delivery confirmation permission.
- Every accepted receipt quantity, transfer, adjustment, project allocation, and consumption updates stock balances and creates a ledger entry in one transaction. Rejected receipt quantities do not enter stock.

## Site reporting

- `GET|POST /api/site/reports/` manages daily, weekly, monthly, and periodic project reports under `site-reports-submit` or `site-reports-review` visibility.
- `POST /api/site/reports/<report-id>/submit/` submits a draft or returned report.
- `POST /api/site/reports/<report-id>/review/` approves or returns a submitted report for users with `site-reports-review`.
- `GET|POST /api/site/activities/` manages structured report activities; work packages and tasks must belong to the report project.
- `GET|POST /api/site/workforce-deployments/` manages project workforce deployments (for users or non-login `Worker` records, optionally linked to a work package, task, contractor assignment, or draft report) under `workforce-view`/`workforce-manage`.
- `GET|POST /api/site/attendance/` manages standalone or report-linked attendance against a deployment under workforce permissions.
- `GET|POST /api/workforce/workers/` manages organization-scoped worker records under `workforce-view`/`workforce-manage`.
- `GET|POST /api/workforce/deployments/` and `GET /api/workforce/deployments/summary/` expose labour deployments and aggregated deployment/attendance metrics across authorized projects.
- `GET|POST /api/workforce/attendance/` and `GET /api/workforce/attendance/summary/` expose attendance records and status/hours summaries across authorized projects.
- `GET|POST /api/site/equipment-usage/` manages project equipment usage under `equipment-view`/`equipment-manage`; filter by `project`, `report`, or `usage_date`.
- `GET|POST /api/site/material-consumption/` manages project material use under `materials-consumption-view`/`materials-consumption-manage`; filter by `project`, `report`, `work_package`, or `consumption_date`.
- `GET|POST /api/site/observations/` lists or creates quality, safety, and site-issue observations under category-specific permissions; filter by `report`, `project`, `category`, `status`, or `severity`.
- `PATCH|DELETE /api/site/observations/<observation-id>/` updates follow-up or deletes an observation while its report is draft. After report submission, only issue follow-up fields can be changed; submitted evidence cannot be edited or deleted.
- `GET|POST|DELETE /api/site/attachments/` lists or uploads photographs and supporting documents for reports; provide `report` when listing. Uploads use multipart form data and the shared 10 MiB size/signature validation.
- `GET /api/site/attachments/<attachment-id>/download/` streams an attachment after verifying access to its report; `DELETE /api/site/attachments/<attachment-id>/` removes an attachment from a draft report.

Reports, attachments, and observations are project-scoped and preserve audit metadata. Submitted reports cannot be edited or deleted; activities and attachments cannot be changed after report submission. Attachment API responses do not expose storage paths or public URLs, and downloads are authorized against the linked report. Site observations use `quality-view`/`quality-manage` for quality and safety categories and `issues-view`/`issues-manage` for site issues. Issue observations can be assigned and tracked through open, in-progress, and resolved states; resolution requires a note. Equipment usage and material consumption are project-scoped and audited; records can optionally reference a same-project, same-day draft report, and linked records cannot be changed or deleted after report submission. New material consumption is linked to project allocations and posts a stock movement against the allocation balance; legacy unallocated consumption remains historical. The broader issue and risk register remains planned for Phase 6.

## Audit trail

The append-only `AuditLog` model records actor, action, entity, organization/project scope, timestamp, summary, and safe metadata. Existing organization and access-control admin changes are recorded with changed field names only; field values, credentials, and request payloads are not captured. Future API/domain operations should call `apps.audit.services.record_audit_event` explicitly, including for status and approval transitions. Audit events are read-only in Django admin and filtered by active `audit-view` grants at organization or matching project scope; superusers can view all events.
