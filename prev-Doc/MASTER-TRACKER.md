# BSK City Project Master Tracker

## 1. Document Status

- **Source brief:** `bsk.prompt.md`
- **Architecture source of truth:** `architecture.md`
- **Delivery source of truth:** `implementation-plan.md`
- **Tracker purpose:** Record phase status, decisions, blockers, and implementation evidence
- **Overall status:** Frontend-First Integration Complete; Stabilization and Deployment In Progress
- **Current phase:** P7 - Stabilization and Deployment
- **Current task:** P7-11 Complete deployment documentation
- **Implementation started:** Yes

## 2. How to Use This Tracker

Update this file after a planning decision or completed milestone.

Use these statuses:

- **Not Started**
- **In Progress**
- **Blocked**
- **Complete**
- **Deferred**

Do not mark a milestone complete until its implementation-plan exit criteria are met.

Keep entries milestone-level. Record decisions and blockers here, but link detailed technical notes to the architecture or implementation plan.

### Task Label Convention

- Format: `P<phase>-<sequence>`, for example `P2-04`
- `FI-<sequence>` = Frontend-first integration track
- `P0` = Foundation Approval
- `P1` = Product Foundation
- `P2` = Core Project Management
- `P3` = Site Operations
- `P4` = Workforce and Procurement
- `P5` = Finance and Approvals
- `P6` = Governance and Reporting
- `P7` = Stabilization and Deployment
- `- [ ]` = Not Started
- `- [~]` = In Progress
- `- [x]` = Complete
- `- [!]` = Blocked
- `- [-]` = Deferred

Within a phase, task labels describe meaningful implementation milestones rather than isolated planning questions. P0 is one consolidated milestone covering all foundation decisions.

The `FI` tasklist is the implementation queue for the new frontend-first delivery direction. Domain phase tasks remain the source for backend scope and completion evidence; `FI` tasks link that backend scope to a usable, permission-aware React workflow.

Update the checkbox marker and the phase status together. Add a completed date or evidence to the relevant completion record when a phase is complete.

## 3. Master Workstream Status

| ID | Workstream | Status | Depends On | Primary Exit Result |
|---|---|---|---:|---|
| P0 | Foundation approval | Complete | None | Architecture, MVP scope, assumptions, and sequence approved |
| P1 | Product foundation | Complete | P0 | Working shell, infrastructure, authentication, RBAC, audit foundation, and setup documentation |
| P2 | Core project management | Complete | P1 | Functional project hierarchy and project workspaces |
| P3 | Site operations | Complete | P2 | Daily/periodic site reporting with project traceability |
| P4 | Workforce and procurement | Complete | P2/P3 | Contractors, materials, purchasing, delivery, and inventory traceability |
| P5 | Finance and approvals | Complete | P2/P4 | Budgets, expenses, payments, approvals, and audit trails |
| P6 | Governance and reporting | In Progress | P2/P3/P4/P5 | Issues, quality, documents, dashboards, and exports |
| P7 | Stabilization and deployment | In Progress | P6 | Tested and deployed MVP |
| FI | Frontend-first backend/API wiring | Complete | Domain APIs as delivered | Permission-aware React workflows run end to end against live Django APIs |

### Frontend-First Integration Tasklist

Implement one complete phase at a time, following the live API contract, role permissions, and responsive workflow. A task is complete only when list/detail/create/update/action behavior is usable and verified where applicable; static mock data is not completion evidence.

- [x] FI-01 Foundation shell, authentication, organization context, and permission-driven navigation
- [x] FI-02 Projects, hierarchy, workspaces, planning, tasks, milestones, and schedule
- [x] FI-03 Site reports, field evidence, submissions, reviews, workforce, and observations
- [x] FI-04 Workforce records, deployments, contractors, assignments, and progress claims
- [x] FI-05 Procurement, inventory, catalogue, stock, delivery, allocation, and consumption
- [x] FI-06 Budgets, revisions, expenses, payments, approval definitions, decisions, and financial audit
- [x] FI-07 Issues, risks, quality, corrective actions, documents, versions, and live reports
- [x] FI-08 Responsive role-by-role end-to-end verification, UI states, and release polish

**FI-01 evidence (2026-12-06):** Login, registration, `/api/auth/me/`, organization switching, permission-keyed navigation, account sign-out, session-expiry cleanup, and live project loading are connected. The active organization is persisted in the browser session, organization switches clear stale project data, unavailable pages fall back to Overview, and account role names are shown in the workspace shell. FI-08 role and responsive verification is recorded below; broader acceptance remains tracked under P7-10/P7-13.

**FI-02 evidence (2026-12-06):** Project register/create/detail, organization hierarchy, overview, planning work packages/tasks/dependencies/milestones, and live schedule/progress displays are connected. Verified project-scoped contractor access shows only its assigned project, hides organization hierarchy controls, and loads the project schedule without permission errors; the manager role retains all four projects, hierarchy tabs, and project-creation controls. Broader workspace actions remain outside this integration task.

**FI-03 evidence:** Site report create/edit/submit/review and evidence attachment workflows are connected to live APIs. P3-11 completed mobile and cross-role verification; workforce and contractor/progress-claim wiring continues under FI-04. Site observations (quality, safety, and site issue categories) are now connected to the live `/api/site/observations/` API with list, create, follow-up update, and draft-only delete. Permission gates match the backend `issues-view/manage` and `quality-view/manage` grants. FI-03 complete (2026-12-07): 25 site report tests, 10 issues/quality/corrective-action tests, Django system check, migration drift check, frontend lint (0 errors), and production build all pass.

**FI-04 evidence (2026-12-06):** Verified manager contractor and assignment lookups with project/organization-scoped requests after restarting the stale frontend dev server; all returned 200 and contracts loaded without permission errors. The contractor role saw only its assigned road-project contract and own editable draft, then completed create/submit, manager return with feedback, contractor correction/resubmission, and manager approval. At 390px, the workforce register, deployments, and attendance tabs loaded live records; the deployment and attendance forms each created a visible record with no horizontal overflow. Restored the P3-11 report to submitted as `demo.engineer`. All 81 focused contractor/workforce backend tests, Django checks, migration drift check, frontend lint, and production build pass; lint retains three pre-existing warnings in ProjectsWorkspacePage and PlanningPage.

**FI-05 evidence (2026-12-06):** Completed P4-12 and P4-13. The procurement UI traced a field material request through procurement/executive approvals, purchase order issue, and confirmed goods receipt. The approved purchase-request line appeared in the allocation form; procurement allocated 4.5 bags of cement to the road site store (201), and the engineer recorded 2.5 bags of consumption (201). The allocation row displayed its purchase-request reference and the remaining quantity updated to 2.0. At 390px, the inventory and site screens had no horizontal overflow. The contractor saw only the assigned road project, had no Procurement or Inventory navigation, and direct project-scoped GETs for material requests, allocations, and consumption each returned 403.

**FI-06 evidence:** Finance navigation and live finance screens exist. P5-07 through P5-12 delivered approval APIs, financial summaries/audit APIs, permission and amount validation, editable finance workflows, an approval decision queue, project financial summaries, and finance-role/GHS verification.

**Approvals UI follow-up (2026-12-08):** Replaced the unconnected Approvals placeholder with permission-aware financial, material-request, and purchase-request review queues. Reused the existing finance queue and connected procurement review actions with reviewer comments. Live Docker/browser verification showed 6 finance requests (3 pending review), 1 submitted purchase request, and 1 submitted material request for their respective roles; no decision was submitted, so seeded demo state remains available.

**FI-07 evidence (2026-12-08):** Delivered the governance and reporting screens under P6-10 and verified the live report UI, filter controls, exports, synthetic notices, and role-specific report choices under P6-11. Issue/risk registers, inspections, corrective actions, versioned documents, and live reports are connected to their API contracts. Role-based and responsive integration verification is complete under FI-08; broader acceptance remains in P7.

**FI-08 evidence (2026-12-08):** Signed into the five seeded roles (`demo.executive`, `demo.manager`, `demo.engineer`, `demo.procurement`, `demo.finance`) in the running Docker app and confirmed each sees its permission-filtered navigation. Executive and finance loaded the financial approval queue; procurement loaded the material-request queue; executive loaded the purchase-request queue. Reviewed request details and decision controls without changing seeded decisions. At the narrow browser viewport, verified the collapsible navigation and approval tabs, and changed the finance approval table to stacked mobile cards so request context and review actions remain visible together. Existing P3/P4 responsive evidence includes 390px workflows for workforce, inventory, and site operations. `npm run lint` and `npm run build` pass; lint reports nine existing set-state-in-effect warnings in DocumentsPage, PlanningPage, ProjectsWorkspacePage, GovernancePage, and ReportsPage. `git diff --check` passes. Existing seed records were sufficient; no additional demo records were needed or changed. FI-08 complete; P7 acceptance remains outstanding.

**P5-07 evidence (2026-12-06):** Added configurable approval requests, ordered approval steps, reviewer decisions, and decision history for budgets, revisions, expenses, and payment requests. Approval routing snapshots matching active definitions, enforces reviewer permissions per level, fails closed when no rule matches, and retains audit events. Requesters can cancel before review; returned expenses can be revised and resubmitted. Updated the budget UI to submit drafts before approval. Ten focused finance API tests pass; Django checks, migration-drift checks, Pylance syntax checks, frontend lint/build, and migrations 0006-0007 pass.

**P5-08 evidence (2026-12-06):** Added project-scoped `/api/finance/summaries/` and `/api/finance/audit-history/` endpoints. Summaries report approved budget and revision totals, recorded expenditure, pending and approved-unpaid payments, remaining budget, and utilization. Budget utilization reserves approved or paid payment requests without double-counting contractor payment records; finance audit history exposes only `finance.*` events within the caller's finance-view/manage scope. Eighteen focused finance and audit tests pass; Django checks and migration-drift checks pass. Summary and approval queue UI remains scheduled for P5-11.

**P5-09 evidence (2026-12-06):** Added regression coverage for project-scoped finance-manager reads/writes, budget-approver read scope, payment submitter/approver separation, exact project-budget boundaries, and contract-value boundaries. Fixed list permissions so authorized finance managers and approvers can read scoped finance records, and prevented paid requests from being double-counted against contract value alongside recorded contractor payments. Twenty-two finance and audit tests pass; Django checks and migration-drift checks pass.

**Synthetic demo-data evidence (2026-12-06):** Added repeatable `seed_demo` Django command. It creates a `BSK City Demo Workspace` organization and five demo accounts (`demo.executive`, `demo.manager`, `demo.engineer`, `demo.procurement`, and `demo.finance`) using the local-only default password `Demo-Access-2026`. Seeded records include two developments, three phases, four project categories, four projects, work packages, tasks, milestones, site reports, workforce/contractor records, suppliers, catalogue materials, stock balances, budgets, expenses, and approval definitions. The frontend shows a synthetic-data banner for this organization. Verified by repeated command execution and live demo-manager API access; 4 projects are visible in the demo organization.

**Execution order:**

1. Complete FI-01 and FI-02 before adding unrelated modules.
2. Complete and verify FI-03, FI-04, and FI-05 as one operational field-to-resource pass.
3. Complete FI-06 including P5 missing backend approval and summary APIs.
4. Build FI-07 only after P6 backend contracts are available.
5. FI-08 completed role and responsive integration checks across the representative roles; continue with P7 stabilization and acceptance work.

### Frontend Integration Evidence

**Frontend integration evidence (2026-12-06):** Replaced static preview data with API-backed authentication, project overview/register, planning, site reports, workforce, contractors, inventory, procurement, and finance screens. Restored the earlier four-panel dashboard layout and connected its portfolio, task progress, milestone, and site activity displays to live API records. Added opt-in local user registration with organization-role assignment; public Super Administrator assignment is excluded and contractor registration requires a project scope. Added finance and planning navigation. Focused contractor, inventory stock, and material-request tests passed (58 tests); focused signup/authentication tests passed (14 tests); live signup options return six selectable roles and the development organization. Django check, frontend lint, and build passed. FI-01 through FI-08 are complete; broader stabilization and acceptance checks continue under P7.

## 4. Implementation Checklist

### P0 - Foundation Approval

- [x] P0-01 Complete the foundation review and approval baseline
  - Review the development hierarchy and initial project categories
  - Review roles, project scope, and the MVP permission matrix
  - Review project, budget, procurement, payment, and completion policies
  - Confirm status transitions, document and file-storage requirements, and reporting formats
  - Confirm desktop/mobile priorities and offline requirements
  - Approve the architecture, MVP scope, sequence, and open assumptions

**Status:** Complete

**Blockers:** None for foundation approval. Operational details that require later confirmation remain listed in the open business decisions section.

### P1 - Product Foundation

- [x] P1-01 Initialize backend project
- [x] P1-02 Initialize frontend project
- [x] P1-03 Configure Docker Compose
- [x] P1-04 Configure PostgreSQL, Redis, and Celery
- [x] P1-05 Implement shared API conventions
- [x] P1-06 Implement authentication
- [x] P1-07 Implement organizations, roles, permissions, and project scopes
- [x] P1-08 Implement audit foundation
- [x] P1-09 Build application shell and design system
- [x] P1-10 Configure migrations, test setup, and file handling
- [x] P1-11 Document environment and setup commands
- [x] P1-12 Wire authentication, organization context, and live navigation
- [ ] P1-13 Verify shell and account workflows across initial roles

**Status:** Complete

**Exit evidence:** Setup guide, authentication tests, permission tests, migrations, and working application shell. P1 complete on 2026-12-04.

**P1-01 evidence:** Django project scaffold added under `backend/` with settings, URL routing, ASGI/WSGI entry points, requirements, development Dockerfile, and setup instructions. Docker image build, `manage.py check`, and SQLite migrations passed. `check --deploy` reports expected deployment-hardening warnings for the development configuration; production security settings remain future work.

**P1-02 evidence:** React, TypeScript, Vite, and Tailwind CSS frontend scaffold added under `frontend/`. Replaced starter template with a BSK City scaffold screen and project-specific setup instructions. `npm run lint` and `npm run build` passed; dependency audit reported zero vulnerabilities. The frontend is a single role-based application; backend authorization remains authoritative.

**P1-03 evidence:** Added root `docker-compose.yml` for backend and frontend development services, a frontend Dockerfile and Docker ignore file, plus a root `.gitignore`. `docker compose config --quiet` and `docker compose build` passed. Both services returned HTTP 200 during a Compose smoke test, then the test stack was stopped. PostgreSQL, Redis, and Celery are intentionally left for P1-04. Docker reported pre-existing stopped `bsk_city` orphan containers; they were not removed.

**P1-04 evidence:** Added PostgreSQL 17 with a persistent volume, Redis 7, Django PostgreSQL environment configuration, and a Celery worker using Redis. Django system checks and migrations passed against PostgreSQL; PostgreSQL and Redis health checks passed; Redis returned `PONG`; Celery worker returned `pong`; frontend and Django admin returned HTTP 200. Updated the Compose project name to `bsk-city-construction-dev` to isolate its containers and volumes. The initial generic project name collided with legacy stopped Docker resources and caused the old stopped database/Redis containers to be recreated; their volumes were not removed. The other pre-existing stopped containers remain.

**P1-05 evidence:** Added a shared success response helper, a DRF exception handler that returns structured validation errors, and a standard paginator with metadata nested under `data`. Fixed the DRF exception-handler setting key during P1-06 endpoint testing; API and authentication tests now verify the configured error envelope end to end.

**P1-06 evidence:** Added JWT login, refresh rotation, refresh-token blacklist logout, and a protected current-user endpoint. DRF endpoints require authentication by default, password validators remain enabled, and public self-registration is disabled. Documented token lifetimes and logout behavior; all nine backend tests pass, including authentication, token rotation/revocation, profile access, password validation, and response envelopes.

**P1-07 evidence:** Added organization and department models, seeded configurable role/permission templates, organization/project-scoped role assignments, Django admin management, scoped permission checks, project queryset filtering, and active role/permission hints on `/api/auth/me/`. Added migrations and coverage for organization isolation, project scope, object permissions, inactive roles/organizations, and project-query filtering. `manage.py check` passed, `makemigrations --check --dry-run` reported no changes, and all 17 backend tests passed. The project scope remains a UUID reference until P2 introduces the Project model; the test Compose services were stopped without deleting volumes.

**P1-08 evidence:** Added the append-only `AuditLog` model and migration, an explicit audit recording helper, read-only admin viewing filtered by active organization/project `audit-view` grants, and admin hooks for organization, department, role, permission, and assignment changes. Permission edits are recorded as distinct events, with changed field names only and no field values. `audit.0001_initial` was applied to PostgreSQL; Django checks passed, migration consistency is clean, and all 23 backend tests pass, including append-only behavior and audit-scope isolation.

**P1-09 evidence:** Replaced the scaffold confirmation screen with a responsive operations shell, 14 permission-keyed navigation items, a preview dashboard, searchable sample project list, reusable icon/form/empty/loading UI primitives, and dark construction-inspired design tokens. All sample names and metrics are explicitly marked as demo data. The permission set remains local display-only preview data; authentication and live `/api/auth/me/` integration are not implemented. `npm run lint` and `npm run build` passed. Browser checks at desktop and mobile widths verified search filtering, section navigation, and no horizontal page overflow.

**P1-10 evidence:** Verified the existing Django migration graph and built-in test runner; documented `makemigrations --check`, `migrate`, and `manage.py test tests`. Added a Django storage-backed upload helper with opaque names, configurable 10 MiB size cap, and PDF/JPEG/PNG/WebP extension and signature validation. Configured private local media storage and a persistent Compose volume shared by backend and worker; no public media route is enabled. Compose configuration and Django checks passed, migration consistency reported no changes, no migrations were pending, and all 28 backend tests passed. Upload formats, maximum size, and production storage provider remain open confirmation items.

**P1-11 evidence:** Added a root quickstart covering Docker and local prerequisites, service URLs, environment variables, migrations, tests, frontend checks, logs, and safe shutdown. Updated `.env.example` and Compose wiring for local debug/host/upload-size settings, and aligned backend/frontend setup guides. `docker compose config --quiet` and the Django system check passed; existing test, migration, lint, and build commands are documented.

### P2 - Core Project Management

- [x] P2-01 Implement development hierarchy
- [x] P2-02 Implement project management
- [x] P2-03 Implement project workspaces
- [x] P2-04 Implement work breakdown and work packages
- [x] P2-05 Implement tasks and dependencies
- [x] P2-06 Implement milestones and schedule views
- [x] P2-07 Implement team and contractor assignments
- [x] P2-08 Implement project progress
- [x] P2-09 Implement project activity history
- [x] P2-10 Test project-level permissions
- [x] P2-11 Wire project register, detail, workspace, and overview APIs
- [x] P2-12 Wire planning, work package, task, milestone, and schedule UI
- [x] P2-13 Verify project workflow and project-scope UI across roles

**P2-11 evidence (2026-12-06):** Expanded the Projects screen with live development, development-phase, and project-category register tabs and permission-aware create workflows. Project detail now loads `/workspace/`, `/progress/`, and `/schedule/` records, showing hierarchy context, permission-keyed workspace modules, progress, milestones, and schedule counts. The overview remains live and organization-scoped. Focused project hierarchy/project-management tests passed: 47 tests. Django system check, frontend lint, and frontend production build passed.

**P2-12 evidence (2026-12-06):** Rebuilt the Planning screen with live Schedule, Tasks, Work Packages, Dependencies, and Milestones tabs. Added create workflows for planning records and task dependencies, project selection for the live schedule, schedule summaries, task progress bars, relationship labels, lag values, and milestone cards. The demo seed now creates two task dependencies per project. A live demo-manager schedule payload verified 3 work packages, 3 tasks, 2 dependencies, and 1 milestone for each inspected project. 47 focused project-management/hierarchy tests pass, plus Django check and frontend lint/build.

**P2-13 evidence (2026-12-06):** Verified the project-scoped contractor sees only Demo Internal Road Network, has no organization hierarchy tabs, and can open Planning & Schedule with 3 work packages, 3 tasks, 2 dependencies, and 1 milestone without permission errors. Verified the manager retains all four projects, hierarchy tabs, and the New project control. Restarted the frontend dev container so the browser loaded the current workspace source.

**P2-10 evidence:** Exercised organization-wide and project-scoped role assignments across project detail, planning schedule, progress, activity, work-package, task, milestone, team, and contractor endpoints. Verified cross-project and cross-organization denial, project-specific schedule access for planning roles, audit-view separation, and inactive-role revocation. Separated schedule/activity queryset permissions from general project view access. Migration drift and Django checks pass; 48 focused permission tests and all 75 backend tests pass.

**Status:** Complete

**Exit evidence:** Complete project creation, assignment, planning, monitoring, project workspace workflow, derived progress, audit history, and project-level permission isolation.

**P2-01 evidence:** Added scoped `Development` and `DevelopmentPhase` models with organization/development uniqueness constraints, sequence and date validation, Django admin/audit integration, organization-scoped REST CRUD endpoints, and 7 focused hierarchy tests. Migration `projects.0001_initial` is applied. Compose configuration passes, migration drift reports no changes, Django system checks pass, and all 35 backend tests pass.

**P2-02 evidence:** Added organization-scoped `ProjectCategory` and `Project` models, baseline category migration, hierarchy consistency and date/budget validation, project-manager organization checks, search/filter/detail CRUD APIs, Django admin/audit integration, and 8 focused project-management tests. `projects.0002` and `projects.0003` are applied. Migration drift and Django checks pass; all 43 backend tests pass.

**P2-03 evidence:** Added a project workspace API at `GET /api/projects/<project-id>/workspace/` with scoped project detail, development hierarchy context, and permission-keyed module availability for Overview, Work breakdown, Tasks, Schedule, Team, Documents, and Activity history. Added cross-organization isolation and module-availability tests. Migration drift and Django checks pass; all 45 backend tests pass.

**P2-04 evidence:** Added hierarchical `WorkPackage` records beneath projects with parent/child relationships, sequence and code/name uniqueness, status, date, budget, and audit fields. Added planning-permission-scoped work-package CRUD, project/status/search filters, and cross-project scope validation. Migration `projects.0004_workpackage` is applied. Migration drift and Django checks pass; 16 focused project-management tests and all 51 backend tests pass.

**P2-05 evidence:** Added `Task` and `TaskDependency` models with work-package/project integrity, assignment scope, status/priority/progress, date validation, dependency types and lag, and audit events. Added planning-permission-scoped task/dependency CRUD and filters. Migration `projects.0005_task_taskdependency_and_more` is applied. Migration drift and Django checks pass; 21 focused project-management tests and all 56 backend tests pass.

**P2-06 evidence:** Added `Milestone` records and planning-permission-scoped milestone CRUD. Added `GET /api/projects/<project-id>/schedule/` for real work-package, task, milestone, and dependency schedule snapshots. Added cross-project scope and status-audit tests. Migration `projects.0006_milestone` is applied. Migration drift and Django checks pass; 25 focused project-management tests and all 60 backend tests pass.

**P2-07 evidence:** Added organization-scoped `Contractor`, project `ProjectTeamMember`, and `ProjectContractor` assignment models. Added workforce and contractor scoped CRUD APIs, active organization-role validation, cross-organization contractor checks, date/uniqueness constraints, and status audit events. Migration `projects.0007_contractor_projectcontractor_projectteammember_and_more` is applied. Migration drift and Django checks pass; 31 focused project-management tests and all 66 backend tests pass.

**P2-08 evidence:** Added a derived project progress endpoint at `GET /api/projects/<project-id>/progress/`. Progress is calculated as an equal average of active task `progress_percent` values at project and work-package scope, with task-status counts and milestone counts; inactive tasks are excluded. Migration drift and Django checks pass; 34 focused project-management tests and all 69 backend tests pass.

**P2-09 evidence:** Added `GET /api/projects/<project-id>/activity/` for paginated project activity derived from append-only `AuditLog` records. The endpoint requires `audit-view`, filters strictly to the project scope, and supports action/entity-type filters. Added audit visibility and denial tests. No migration was required. Django checks and migration drift pass; project/audit-focused tests and all 72 backend tests pass.

**Exit evidence:** Complete project creation, assignment, planning, monitoring, and project workspace workflow.

### P3 - Site Operations

- [x] P3-01 Implement daily and periodic site reports
- [x] P3-02 Implement workforce deployment and attendance
- [x] P3-03 Implement equipment usage
- [x] P3-04 Implement material consumption
- [x] P3-05 Implement photographs and attachments
- [x] P3-06 Implement report submission and review
- [x] P3-07 Implement site issues and observations
- [x] P3-08 Build mobile-friendly field workflows
- [x] P3-09 Test attachment and report permissions
- [x] P3-10 Wire site report create/edit/submit/review UI to live APIs
- [x] P3-11 Wire attachments and complete mobile field/report review verification

**P3-10 evidence (2026-12-06):** Scoped report-list requests to each accessible project, added reviewer comments and comment visibility, and aligned report updates to the API envelope. Returned reports can now be edited and resubmitted. Verified in the browser as `demo.engineer` and `demo.manager`: create, edit, submit, return with feedback, correct, resubmit, and approve a synthetic report. All 25 site-report tests pass; frontend build passes and lint reports 0 errors (3 existing warnings in Projects/Planning).

**P3-11 evidence (2026-12-06):** Added authenticated attachment downloads and 204-response deletion support, with report-scoped upload, draft-only removal, and read-only evidence after submission. Verified in the browser at 390px mobile width: `demo.engineer` uploaded, downloaded, removed, and re-uploaded synthetic supporting evidence, then submitted the report; `demo.manager` could view and download the attachment and access review controls. The document width remained 375px with no horizontal overflow. All 25 focused site-report tests pass; frontend build passes; lint exits 0 with three existing warnings in Planning/Projects.

**P3-01 evidence:** Added `SiteReport` and `SiteReportActivity` models with daily, weekly, monthly, and periodic types, project/work-package/task traceability, report status transitions, review fields, dates, weather/delay/observation summaries, and constraints. Added submit/review actions and project-scoped APIs with `site-reports-submit`/`site-reports-review` permissions. Migration `site_operations.0001_initial` is applied; migration drift and Django checks pass. 6 focused site-report tests and all 81 backend tests pass.

**P3-02 evidence:** Added `WorkforceDeployment` and `AttendanceRecord` models tied to projects, site reports, users, shift/date details, and attendance status/check-in/check-out/hours. Added workforce-permission-scoped CRUD APIs, project/report/date consistency validation, audit events, and cross-project isolation tests. Migration `site_operations.0002_workforcedeployment_attendancerecord_and_more` is applied. Migration drift and Django checks pass; 10 focused site-report tests and all 85 backend tests pass.

**P3-03 evidence:** Added project-scoped `EquipmentUsage` records with optional same-project, same-day draft report and operator links, equipment label/identifier, operating hours, notes, and recorder attribution. Added `equipment-view`/`equipment-manage` permissions and default role grants, audited CRUD endpoints, report-state validation, and cross-project access tests. Migrations `accounts.0004_equipment_permissions` and `site_operations.0003_equipmentusage` are applied. Django checks and migration drift pass; 13 focused site-operations tests and all 88 backend tests pass.

**P3-04 evidence:** Added project-scoped `MaterialConsumption` records with material name/identifier, positive quantity and unit, consumption date, optional work package/task, optional same-project same-day draft report, and recorder attribution. Added `materials-consumption-view`/`materials-consumption-manage` permissions and default role grants, audited CRUD endpoints, report/work-package/task consistency validation, and submitted-report locking. Site records do not change inventory balances; allocation and stock traceability remain Phase 4 work. Migrations `accounts.0005_material_consumption_permissions` and `site_operations.0004_materialconsumption` are applied. Django checks and migration drift pass; 17 focused site-operations tests and all 92 backend tests pass.

**P3-05 evidence:** Added `SiteReportAttachment` for photographs and supporting documents with report ownership, uploader, description, file metadata, opaque storage name, and delete-time storage cleanup. Added multipart upload with shared size/signature validation and image-only photograph validation, plus report-scoped metadata and authorized download endpoints that do not expose storage paths or public URLs. Upload/delete is limited to draft reports; create/delete audit records are written. Migration `site_operations.0005_sitereportattachment` is applied. Django checks and migration drift pass; 25 focused site-report/file-storage tests and all 95 backend tests pass.

**P3-06 evidence:** Report submission and review were implemented with P3-01: draft/returned reports can be submitted, submitted reports can be approved or returned, invalid transitions are rejected, and status changes are audited under separate submit/review permissions. The existing `test_submit_and_review_report_with_status_audit` covers submission, approval, reviewer attribution, and audit history. Reusing this completed workflow avoids duplicating report transition logic.

**P3-07 evidence:** Added report-linked `SiteObservation` records for quality, safety, and site issues, with severity, optional work-package/task, assignee, due date, and resolution. Category-specific access uses the existing `quality-view/manage` and `issues-view/manage` grants, with project-level queryset scoping. Follow-up statuses support open, in progress, and resolved; resolving requires a note and is audited, and after report submission only follow-up fields remain editable. Migration `site_operations.0006_siteobservation` is applied. Django checks and migration drift pass; 23 focused site-report tests and all 98 backend tests pass.

**P3-08 evidence:** Added a responsive, five-step field-report wizard and sample review queue to the frontend preview. The workflow supports report details, crew/equipment/material entries, observations, evidence file selection, review, and sample decisions, with clear notices that nothing is saved or sent to the API. Verified `npm run lint`, `npm run build`, and browser interactions at a 360px viewport, including resource/observation entries, file selection, report preview, review decision, and no horizontal page overflow. Offline synchronization remains deferred.

**P3-09 evidence:** Expanded API tests for submit-versus-review report permissions, reviewer read-only access to attachments, denial of attachment list/detail/download/upload/delete for users without report permissions, and same-organization project-scoped report and attachment access. `tests.test_site_reports` passes all 24 tests.

**Status:** Complete

**Exit evidence:** Site report creation, review, evidence attachment, and management visibility.

**Offline status:** Deferred until tested implementation exists.

### P4 - Workforce and Procurement

- [x] P4-01 Implement workforce records
- [x] P4-02 Implement contractors and assignments
- [x] P4-03 Implement attendance and labour deployment
- [x] P4-04 Implement supplier and material catalogue
- [x] P4-05 Implement material requests
- [x] P4-06 Implement purchase requests and orders
- [x] P4-07 Implement deliveries and goods received
- [x] P4-08 Implement stock locations and movements
- [x] P4-09 Implement project allocation and consumption
- [x] P4-10 Test procurement traceability and contractor restrictions
- [x] P4-11 Wire workforce, contractors, and progress-claim UI
- [x] P4-12 Wire procurement, inventory, stock, allocation, and consumption UI
- [x] P4-13 Verify end-to-end resource traceability and contractor restrictions in UI

**P4-01 evidence:** Added a new `workforce` Django app with the `Worker` model (organization-scoped, optional department, employee ID with per-org uniqueness, employment type, status, contact details, audit events). Added `workforce-view`/`workforce-manage` permission-scoped CRUD APIs at `GET/POST /api/workforce/workers/` and `GET/PUT/PATCH/DELETE /api/workforce/workers/{id}/`, with queryset scoping by org assignment, search/filter support (name, employee ID, job title, status, employment type, is_active), and cross-org isolation. Extended `WorkforceDeployment` with an optional `worker` FK so site records can reference workers who do not have system logins, with a `CheckConstraint` enforcing that at least one of `user` or `worker` is set. Migrations `workforce.0001_initial` and `site_operations.0007_workforcedeployment_worker` are applied. Django checks pass, migration drift is clean, and all 123 backend tests pass (24 new workforce tests).

**P4-02 evidence:** Added a new `contractors` Django app with `Contract` and `ContractorProgressSubmission` models. `Contract` records formal procurement agreements against a `ProjectContractor` assignment: contract number (unique per assignment), type (lump sum/unit price/cost plus/time and materials/framework/other), GHS value, dates, status lifecycle (draft → active → suspended/completed/terminated → closed), and notes. `ContractorProgressSubmission` records periodic contractor progress claims: period dates, completion percentage (0–100), description, and a draft → submitted → approved/returned workflow with submit and review actions mirroring the site-report pattern. Both resources are project-scoped with `contracts-view`/`contractors-manage` permission guards, queryset isolation by org/project assignment, and audit events on all state changes. APIs at `GET/POST /api/contractors/contracts/` and `GET/POST /api/contractors/progress-submissions/` with filter support (project, assignment, status, contract type, contract, period). Migration `contractors.0001_initial` applied. Django checks pass, migration drift clean; 42 new contractor tests and all 165 backend tests pass.

**P4-03 evidence:** Completed workforce deployment and attendance workflows for organization workers and system users. Deployments can be linked to a project, work package, task, contractor assignment, and draft site report; attendance supports standalone or report-linked records, status, check-in/out, calculated hours, notes, filtering, and aggregate summaries. Validation prevents duplicate deployments/attendance, invalid dates and times, inactive or cross-organization workers, mismatched project references, and edits after linked reports are submitted. APIs enforce organization/project-scoped workforce permissions and record audit events. Existing migrations cover the deployment/attendance schema and worker linkage. Docker validation passed: focused workforce/site-report suites (55 tests), full backend suite (172 tests), Django system checks, and `makemigrations --check --dry-run` (no changes detected).

**P4-04 evidence:** Added organization-scoped suppliers in the `procurement` app and materials in `inventory`, with active/inactive status, optional unique organization-local codes, supplier contact details, material unit/category/description, default supplier, GHS unit cost, and reorder threshold. Added permission-scoped REST CRUD, filtering/search, same-organization supplier validation, database constraints, Django admin, and audit events. Stock quantities and locations remain for later Phase 4 tasks. Migrations `procurement.0001_initial`, `inventory.0001_initial`, and `inventory.0002_initial` were generated. Focused catalogue tests (8) and the full backend suite (180 tests) pass; Django system check is clean and migration drift check reports no changes.

**P4-05 evidence:** Added `MaterialRequest` and `MaterialRequestLine` in the procurement app. Requests are project-scoped, attributable to the requester, optionally linked to a work package/task, and contain one or more catalogue material lines with positive quantities and historical material-name/unit snapshots. Requesters can save drafts, submit, edit returned requests, and resubmit; procurement managers can approve or return submitted requests with comments. APIs enforce project-scoped `materials-request`, `procurement-view`, and `procurement-manage` permissions, validate project/work-package/task and material organization consistency, prevent edits after submission, and audit creation and status transitions. Migration `procurement.0002_materialrequest_materialrequestline` generated. Focused request tests (8) and the full backend suite (188 tests) pass; Django checks are clean and migration drift check reports no changes.

**P4-06 evidence:** Added purchase requests sourced one-to-one from approved material requests, with copied item quantities, material/unit snapshots, and catalogue cost estimates; submit/review transitions require separate submit and approval permissions. Added supplier-specific purchase orders created from approved purchase requests, with line prices and partial order quantities constrained so active orders cannot exceed approved quantities. APIs enforce project/organization scope, same-organization active suppliers, date and amount validation, audit events, and status transitions for submit/review/issue/cancel. Django admin registers purchase requests and orders. Migration `procurement.0003_purchaserequest_purchaseorder_purchaserequestline_and_more` generated. Focused purchase workflow tests (7) and the full backend suite (195 tests) pass; Django checks are clean and migration drift check reports no changes.

**P4-07 evidence:** Added project-scoped delivery records against issued purchase orders, with delivery-note/date fields, accepted and rejected quantities per purchase-order line, partial delivery support, receiver and timestamp on confirmation, cancellation for drafts, scoped `goods-receive`/`procurement-manage` permissions, and audit events. Confirmed quantities cannot exceed ordered quantities; receipt confirmation does not update stock balances before P4-08. Registered delivery and receipt lines in Django admin and documented the API. Generated `procurement.0004_delivery_goodsreceivedline` and added the `goods-receive` permission migration. Five focused delivery tests pass; the full backend suite passes with 200 tests; Django checks are clean and migration drift check reports no changes.

**P4-08 evidence:** Added organization/project-scoped stock locations, per-material/location balances, and immutable stock movement ledger entries. Confirmed deliveries now post accepted quantities to a selected location; rejected quantities remain outside stock. Added transactional transfers and reasoned positive/negative adjustments with source-balance checks, nonnegative database constraints, location/material organization checks, scoped inventory APIs, read-only balance and movement history endpoints, and admin views. Added migrations `inventory.0003_stocklocation_stockbalance_stockmovement_and_more` and `procurement.0005_delivery_stock_location`. Focused inventory and receipt integration tests (11) pass; the full backend suite passes with 206 tests; Django system checks are clean and migration drift check reports no changes.

**P4-09 evidence:** Added project material allocations that transfer stock into a project-specific location, optionally trace back to an approved purchase-request line, and track remaining quantities. New site material-consumption records require an allocation, preserve catalogue material snapshots and project/report/work-package/task context, and post an immutable consumption movement that reduces both allocation remainder and stock balance transactionally. Linked consumption records cannot be edited or deleted. Added APIs, audit events, admin restrictions, and allocation/consumption tests. Added migrations `inventory.0004_materialallocation_and_more`, `inventory.0005_materialallocation_purchase_request_line`, and `site_operations.0009_materialconsumption_allocation_and_more`. Focused inventory/site-report suites (31 tests) pass; the full backend suite passes with 208 tests; Django checks are clean and migration drift reports no changes.

**P4-10 evidence:** Added an end-to-end API test tracing one material from request and approvals through purchase request, order, partial goods receipt, project allocation, and stock-linked field consumption. Added contractor access tests proving a contractor sees only contracts within the assigned project and cannot access procurement, inventory, allocation, or consumption APIs. The traceability test exposed and fixed allocation purchase-request-line persistence; material name/unit inputs are now optional because they are snapshotted from the allocation. The focused procurement, inventory, site, and contractor suites pass (75 tests); Django system checks are clean. The full backend suite was not run for this task.

**P4-12 evidence (2026-12-06):** Connected procurement records, inventory allocations, and field material consumption to live APIs; added synthetic requests, purchase workflows, locations, stock, allocations, and consumption for visualization. In the 390px browser, manager procurement tabs rendered seeded requests, orders, deliveries, and supplier records; the procurement role created an allocation (API 201), and the engineer loaded project-scoped allocations (API 200) and recorded consumption with the allocation balance reflected in the UI. Procurement and Site Operations had no horizontal overflow. The seeded P3-11 report was restored to submitted. Focused inventory/traceability tests (9), Django checks, migration-drift check, frontend build, and lint passed; lint retains three existing warnings in ProjectsWorkspacePage and PlanningPage. Full UI traceability and contractor restrictions are documented under P4-13 below.

**P4-13 evidence (2026-12-06):** Verified the browser workflow from the engineer's 4.5-bag cement request through procurement and executive approval, purchase-order issue, and confirmed receipt. The inventory form offered the approved request line and created a linked 4.5-bag allocation to the road site store (201); the engineer recorded 2.5 bags of consumption (201), leaving 2.0 on the allocation. At 390px, the allocation and consumption screens had no horizontal overflow. The contractor saw only the assigned road project; Procurement and Inventory navigation were absent, and direct project-scoped reads for material requests, allocations, and consumption each returned 403.

**Status:** Complete

**Exit evidence:** Material-request-to-consumption traceability validated end to end, receipts and movements update stock balances through the ledger, contractor access is project-restricted, and procurement request reviews enforce separate submit/review permissions.

### P5 - Finance and Approvals

- [x] P5-01 Implement project budgets and categories
- [x] P5-02 Implement budget revisions
- [x] P5-03 Implement expenses
- [x] P5-04 Implement payment requests
- [x] P5-05 Implement contractor payments
- [x] P5-06 Implement configurable approval definitions
- [x] P5-07 Implement approval requests and decisions
- [x] P5-08 Implement financial summaries and audit history
- [x] P5-09 Test financial permissions and amount calculations
- [x] P5-10 Build finance frontend workflows and API integration
- [x] P5-11 Complete approval decisions and financial summary UI
- [x] P5-12 Verify finance workflow, GHS formatting, and financial-role restrictions

**P5-01 evidence:** Added the `finance` app with organization-scoped budget categories, one project budget per project, and category allocation lines. Budget amounts use GHS and must match the project’s approved budget; approval records an audit event and synchronizes the approved amount to the project. Focused finance tests cover category creation, organization scoping, budget allocation validation, approval, and audit history.

**P5-02 evidence:** Added pending budget revision requests that capture the prior amount, revised amount, reason, requester, decision maker, and decision timestamp. A revision changes the active budget and project approved budget only after an authorized approval; duplicate pending revisions are rejected. Approval decisions are auditable.

**P5-03 evidence:** Added project expenses with category and organization consistency checks, GHS amounts, incurred date, reference, draft/submitted/approved/rejected lifecycle, submit/approve/reject actions, and audit logging. Only drafts or rejected expenses can be edited. Approval rejects expenditure that would exceed the project's approved budget.

**P5-04 evidence:** Added project payment requests with category, optional contract, payee, invoice reference, amount, request/due dates, and draft/submitted/approved/rejected/paid states. Submitters and approvers use distinct permissions; decisions are audited, approval reserves room under the approved project budget, and contractor requests cannot exceed contract value.

**P5-05 evidence:** Added contractor payment records linked one-to-one to approved contractor payment requests, with contract, amount, payment date, reference, and recording user. Payments must match the approved request and contract, cannot exceed contract value, mark the request paid, and create immutable audit events.

**P5-06 evidence:** Added organization-scoped approval definitions for budgets, revisions, expenses, and payment requests, with amount bands, approval level, active flag, and an existing permission code as the approver requirement. CRUD access requires `approvals-configure`; changes are audited.

**P5-10 evidence (2026-12-06):** Added edit/update flows for editable budgets, allocations, categories, expenses, payment requests, and approval rules; draft, rejected, and returned records expose the appropriate edit and resubmit actions. Corrected expense/payment returns to call the API's return-for-revision action. Payment submitters and approvers can load organization-scoped budget categories for their finance workflows. Verified expense and payment-request create, edit, submit, return, edit-after-return, and resubmit as `demo.finance`; at 390px the page has no viewport-level horizontal overflow and tables scroll within their containers. All 16 finance tests, Django checks, migration-drift check, frontend build, and lint pass; lint reports only three existing warnings in PlanningPage and ProjectsWorkspacePage.

**P5-11 evidence (2026-12-06):** Added a project financial summary tab with portfolio totals and per-project budget, expenditure, pending request, approved-unpaid, remaining-budget, revision, and utilization details. Added a finance approval queue with nested decision history, server-computed `can_decide`/`can_cancel` capabilities, required reasons for reject/return, requester cancellation confirmation, and refresh after decisions. Payment submitters can read their own approval history even when they have no other finance-read role. Verified the summary and approval queue with demo data in the browser; approval history expands, reject/return reason validation blocks empty reasons, and at 375px the page has no viewport overflow while tables scroll internally. All 22 finance/audit tests pass; Django checks and migration-drift check pass; frontend build passes; lint reports only the three existing warnings in PlanningPage and ProjectsWorkspacePage.

**P5-12 evidence (2026-12-07):** Verified financial summary amounts and GHS formatting, the approval queue and actionable-review filter as `demo.executive`, and responsive layout at 375px with no page-level horizontal overflow. Existing finance API tests verify project-scoped finance reads, payment submitter/approver separation, approval capabilities, amount boundaries, and summary calculations; added an explicit GHS currency assertion to the summary test. The review found and fixed two permission/UI integration gaps: users with `approvals-review` can now navigate to Finance, and finance summaries/approval queues/authorized finance lists no longer get incorrectly hidden by a missing `projects-view` project list. Finance tabs are now shown according to the user's finance capabilities. All 22 finance/audit tests pass; Django checks and migration-drift check pass; frontend build passes; lint reports only the three existing warnings in PlanningPage and ProjectsWorkspacePage.

**Status:** Complete

**Validation:** P5-07 through P5-12 finance and approval work is complete. `tests.test_finance tests.test_audit` passes (22 tests); Django system check and migration-drift check pass; frontend build passes; frontend lint reports only three existing warnings outside this work. Browser verification confirmed GHS amounts and responsive summary/approval screens at desktop and mobile widths.

**Exit evidence:** Live finance records, project financial summaries, approval decisions and history, GHS formatting, and role-scoped finance workflows.

### P6 - Governance and Reporting

- [x] P6-01 Implement issue and risk registers
- [x] P6-02 Implement quality and safety inspections
- [x] P6-03 Implement corrective actions
- [x] P6-04 Implement document categories and versions
- [x] P6-05 Implement executive dashboard
- [x] P6-06 Implement project, procurement, finance, risk, and delay reports
- [x] P6-07 Implement filters
- [x] P6-08 Implement PDF and Excel exports
- [x] P6-09 Verify synthetic demo-data labeling
- [x] P6-10 Build issue, risk, quality, corrective-action, document, and reporting UI
- [x] P6-11 Verify live dashboard/report filters, exports, and permission boundaries

**P6-01 evidence (2026-12-07):** Added project-scoped issue and risk register APIs with independent view/manage permissions, assignment validation, escalation and resolution workflows, audit events, calculated risk ratings, and repeatable synthetic demo records. Three focused API tests pass; the migration applies, Django checks and migration-drift checks pass, and running `seed_demo` twice leaves exactly one seeded issue and risk.

**P6-02 evidence (2026-12-07):** Added a separate project-level quality/safety inspection API with quality-view/manage authorization, optional same-project work-package/task links, inspection scope, findings and outcome, inspector attribution, and audit history. Three focused API tests pass; Django checks and migration-drift checks pass; migration `quality.0001_initial` is applied; repeated `seed_demo` runs leave one synthetic quality and one safety inspection. Report-linked field observations remain in P3-07.

**P6-03 evidence (2026-12-07):** Added project-scoped corrective actions linked to exactly one issue, quality inspection, or site observation, with assignee, due date, follow-up statuses, required resolution notes, completion attribution, and audit history. Linked-source deletion is rejected without creating false audit events. Three focused corrective-action tests and 35 combined issue, inspection, corrective-action, and site-report tests pass; Django checks and migration-drift checks pass; migrations `quality.0002_correctiveaction` and `quality.0003_remove_correctiveaction_resolved_corrective_action_has_resolution_and_more` are applied; repeated `seed_demo` runs leave one synthetic corrective action linked to its inspection.

**P6-04 evidence (2026-12-07):** Added organization-scoped document categories and project documents with optional same-project work-package/task links, immutable file versions, opaque storage names, signature/size validation, scoped version listing and downloads, security headers, audit events, and post-commit file cleanup. Four document API/seed tests pass; 34 combined document, site-report attachment, and file-storage tests pass. Migration `documents.0001_initial` is applied; Django checks and migration-drift checks pass; repeated `seed_demo` runs leave one synthetic document with one version. A broader adjacent governance test run still reports seven SQLite `ORDER BY` errors in the pre-existing issue, quality, and corrective-action permission querysets; P6-04's focused and adjacent file workflow tests pass.

**P6-05 evidence (2026-12-08):** Added a live executive summary API and connected dashboard measures for authorized project totals/status, delayed projects, task progress, upcoming milestones, finance, approvals, procurement, issues, and risks. The finance panel includes approved budget, expenditure, outstanding payments, remaining budget, utilization, and a six-month expenditure chart. Dashboard aggregates are scoped by organization/project permissions; task and milestone aggregates require planning access. Added the executive role's read-only `planning-view` grant to match the architecture permission matrix. Updated the repeatable demo seed with a delayed project, upcoming milestone, monthly expenditure records, and an outstanding payment with an active approval. The Compose executive summary returned four projects, one delayed project, task progress, an upcoming milestone, six months of expenditure, pending payments/approvals, and live procurement/risk values; the seed command completed twice against Compose. Django system check, frontend lint, and frontend production build pass; lint retains three existing warnings in ProjectsWorkspacePage and PlanningPage. P6-11 remains responsible for cross-role, filter, and permission-boundary verification.

**P6-06 evidence (2026-12-08):** Added authenticated, read-only project-status, procurement, finance, risk/issue, and delay report endpoints. Each report requires `reports-view` and then scopes projects and underlying records using the corresponding project, planning, procurement, finance, or issue permissions. Added an overdue synthetic task to `seed_demo` alongside existing delayed-project, procurement, finance, and high-risk examples. Django system check, Python compilation, and `seed_demo` against Compose pass. No automated test suite was run for this task.

**P6-07 evidence (2026-12-08):** Added `project`, `phase`, `department`, `contractor`, `status`, `date_from`, and `date_to` query filters across the management report endpoints, with date/order validation and selected filters echoed in report responses. Filters are applied after project/report permission intersection; department maps through workforce deployments and contractor maps through project contractor assignments. Added synthetic demo departments with deployed workers to make department filtering demonstrable. Python compilation, Django system check, diff check, and Compose `seed_demo` pass. No automated test suite was run for this task.

**P6-08 evidence (2026-12-08):** Added PDF and Excel (`.xlsx`) downloads for executive summary and all five management reports using the same permission-scoped, filtered report payload as JSON. Exports include report date and selected filters; Excel has separate data/summary/filter sheets where applicable, and downloads use private/no-store and nosniff headers. Implemented with the Python standard library, so no new runtime dependency was added. Python compilation, Django system check, and diff check pass. Existing synthetic demo records provide representative export rows. No automated test suite was run; BD-012 still tracks confirmation of organization-specific PDF/Excel layout requirements.

**P6-09 evidence (2026-12-08):** Verified the demo organization and seeded records are explicitly identifiable through the `bsk-city-demo` organization code, `Demo`/`DEMO-` record names, and synthetic descriptions. Added a shared synthetic-data classification to executive-summary and management-report API payloads; PDF/Excel exports now include a prominent notice and demo-prefixed filenames when scoped data includes the demo organization. Clarified the global demo workspace banner to say the records are not verified BSK City operations. Python compilation, Django system check, frontend lint/build, and a focused PDF/XLSX notice-content check pass. Lint retains three pre-existing warnings in ProjectsWorkspacePage and PlanningPage; no automated test suite was run. The demo seed already clearly labels its data, so no seed changes were needed.

**P6-10 evidence (2026-12-08):** Connected Issues & Risks to issue, risk, inspection, and corrective-action registers with create, status/resolution, and escalation controls; added project document listing, version upload/download, and a filterable management report viewer with permission-scoped project/phase/department/contractor/status/date options and PDF/XLSX exports. Reused existing synthetic issue, risk, quality/safety inspection, corrective-action, and versioned document examples from `seed_demo`; no seed changes were needed. Frontend lint and production build pass (lint reports new set-state-in-effect warnings in DocumentsPage, GovernancePage, and ReportsPage, plus existing PlanningPage/ProjectsWorkspacePage warnings). Django system check could not run because Django is not installed in the local interpreter and Docker Desktop was unavailable. No automated test suite was run. P6-11 remains responsible for live cross-role, filter, export, and permission-boundary verification.

**P6-11 evidence (2026-12-08):** Verified the Docker demo workspace dashboard shows four seeded projects, one delayed project, task progress, upcoming milestone, finance measures, and issue/risk totals. All five management reports returned synthetic rows; project, phase, department, contractor, status, and date filters narrowed results and echoed their selections. PDF and XLSX downloads returned 200 with the expected content types and synthetic-prefixed filenames, and both report buttons completed in the UI. Fixed the export query by disabling DRF's conflicting renderer `format` override, added a 403 boundary for report access without `reports-view`, and limited visible report types to the signed-in role's module grants. Verified the engineer cannot see Reports and receives 403 from report/filter-option APIs; finance sees only project-status/finance choices and gets no procurement rows, while procurement gets procurement data and no finance rows. `seed_demo` refreshed successfully; Django system/migration-drift checks, Python compilation, frontend lint/build, and `git diff --check` pass. Lint still reports set-state-in-effect warnings in DocumentsPage, GovernancePage, ReportsPage, PlanningPage, and ProjectsWorkspacePage. No automated test suite was run.

**Status:** Complete

**Exit evidence:** Management dashboards and reports reflect real application records and permission rules.

### P7 - Stabilization and Deployment

- [x] P7-01 Complete backend and API tests
- [x] P7-02 Complete permission tests
- [x] P7-03 Complete frontend workflow tests
- [x] P7-04 Complete file upload tests
- [x] P7-05 Complete migration and rollback checks
- [x] P7-06 Complete security review
- [x] P7-07 Complete backup and restore test
- [x] P7-08 Complete production Docker configuration
- [x] P7-09 Complete monitoring and error handling
- [x] P7-10 Complete user acceptance testing
- [ ] P7-11 Complete deployment documentation
- [ ] P7-12 Deploy MVP
- [ ] P7-13 Complete responsive cross-role frontend regression and release sign-off

**P7-01 evidence (2026-12-08):** Ran the complete Django backend/API suite in Docker: 268 tests pass in 371.83 seconds. Added nine reporting API tests covering executive summary, all five management report types, role/domain permission boundaries, filtering and filter-option validation, malformed dates, synthetic demo labels, and PDF/XLSX headers and content. The malformed date case exposed an uncaught `ValueError` from Django's `parse_date`; report filter parsing now returns the intended validation error. Django system check passes, `makemigrations --check --dry-run` reports no changes, and `git diff --check` passes. Seed data created during report tests is isolated in Django's temporary test database.

**P7-02 evidence (2026-12-08):** Added a seeded permission matrix for all six initial roles, verifying each role's exact grants, read access across project, planning, workforce, contractor, procurement, inventory, finance, approvals, issues, documents, and reports APIs, project-scoped contractor visibility, and denied cross-domain writes. The matrix exposed that `contractors-view` users could see the Contractors navigation but were denied contract and progress-claim reads; added that grant to list/detail read checks while retaining all manage/review restrictions. The 55 focused role/contractor/procurement tests pass, and the complete suite passes with 271 tests. Django system check, migration drift check, and `git diff --check` pass.

**P7-03 evidence (2026-12-08):** Added Playwright tests for the seeded executive portfolio/project register, manager site report filtering, procurement material review queue, and finance approval queue. The approval checks open review controls but never submit decisions; all four tests pass against the running Docker app and existing synthetic seed records. No demo seed changes were needed. `npm run lint` passes with nine existing set-state-in-effect warnings, `npm run build` passes, and generated Playwright reports are ignored. P7-03 signed off and complete.

**P7-04 evidence (2026-12-08):** Expanded upload tests across the shared storage helper and the document, document-version, and site-attachment APIs. The focused Docker suite passes all 38 tests. Coverage verifies allowed extension/signature pairs, empty and mismatched files, the exact configured-size boundary and rejection above it, filesystem persistence and deletion, authenticated downloads with `nosniff` and `private, no-store`, absence of a public `/media/` route, project/role access, missing-file 404 handling, and cleanup when site-attachment audit recording fails. The test exposed and fixed an anonymous site-attachment request causing a server error; unauthenticated access now returns 401. Updated `seed_demo` to add one valid synthetic PNG to a draft demo site report idempotently; its repeatability test confirms one attachment, and the live Docker UI shows the evidence. Django system check and migration drift check pass; frontend build passes; lint passes with nine existing warnings; `git diff --check` passes.

**P7-05 evidence (2026-12-08):** Added `tests.test_migration_rollback.MigrationRollbackTests`, which runs a full migration graph rollback to every app's zero state and reapplies all graph leaves using `MigrationExecutor` inside Django's disposable test database. The round-trip passes and the recorded applied-migration set matches before and after (1 test, 34.44 seconds). Audited custom `RunPython` migrations; each supplies an explicit reverse or an intentional no-op reverse. Django system check and `makemigrations --check --dry-run` pass, and the live development database still reports no pending migrations. Documented the safe isolated command in `backend/README.md`; no demo seed data was needed for this schema-only task.

**P7-06 evidence (2026-12-09):** Reviewed authentication, authorization, uploads, storage, dependencies, and deployment settings. Added scoped login and refresh throttles backed by LocMem in development and shared Redis in deployment; production startup now rejects weak/default secrets, public self-registration, the development database password, wildcard/missing hosts, and missing shared cache. Added regression coverage for these guards and login throttling; all 22 focused authentication, registration, and security-configuration tests pass. `npm audit` reports zero vulnerabilities and `pip-audit` reports no known backend dependency vulnerabilities. `git diff --check` and Django system check pass. `check --deploy` still reports TLS/proxy-dependent HSTS, HTTPS redirect, secure cookie, and DEBUG settings for the production-container work in P7-08. Token storage in frontend `sessionStorage` remains an XSS-sensitive design constraint. This configuration-only task required no demo seed changes.

**P7-07 evidence (2026-12-09):** Added a local backup and restore procedure for the PostgreSQL and media volumes to the root README, and ignored local backup archives. Created a custom-format PostgreSQL dump, restored it to an isolated scratch database, and verified matching row counts across all 73 public tables. Archived and restored the media volume to a temporary directory; all 11 files matched by path and SHA-256. Removed the scratch database and temporary artifacts without modifying the live data. Production off-host retention, encryption, scheduling, and recovery objectives remain deployment decisions. No demo seed changes were needed for this infrastructure task.

**P7-08 evidence (2026-12-09):** Added a standalone production Compose profile with Gunicorn and an unprivileged, static Nginx frontend; debug/signup disabled; required production secrets and explicit hosts; HTTPS redirects, secure cookies, HSTS, and proxy support; authenticated Redis; private Postgres/Redis ports; persistent media/static/database/cache volumes; read-only application containers; health checks; and a private bridge network. Added `.env.production.example` and documented build, deploy-check, migration, static collection, and launch steps. Both production images build. A temporary stack passed migrations, static collection, Django system check, frontend health/root/static routes (200), and API proxy reachability (expected 404 for a nonexistent route). The proxy check found and fixed static file permissions for unprivileged Nginx. `check --deploy` retains only conditional HSTS include-subdomains/preload recommendations; they require confirmed domain-wide HTTPS coverage. Removed all temporary test services and volumes. No demo seed changes apply to this infrastructure task.

**P7-09 evidence (2026-12-09):** Added request IDs and per-request method/path/status/duration logs, generic API 500 envelopes with server-side tracebacks, and a readiness endpoint that checks PostgreSQL and Redis. Production Compose health checks now gate the frontend on backend readiness and ping the Celery worker. Verified request-ID response headers and logs, readiness 200 when dependencies were available, readiness 503 while the isolated database was stopped, and recovery to 200 after it restarted. Exercised the generic 500 response and confirmed it contains no exception detail. Production images rebuild, Compose config and Nginx syntax pass, and `git diff --check` passes. Added operational log and health instructions; removed the temporary stack and volumes. No demo seed changes apply to this monitoring task.

**P7-10 evidence (2026-12-09):** Refreshed the synthetic demo workspace and added a read-only acceptance walkthrough for all six seeded roles: executive, project manager, site engineer, procurement reviewer, finance reviewer, and contractor. All six new role scenarios and the four existing seeded workflow scenarios pass in Playwright (10 total). The walkthrough confirms role-specific navigation, scoped records, and available workflow actions without creating or deciding records. Added the repeatable runbook at `docs/P7-10-user-acceptance.md`. This is a synthetic technical acceptance pass; business-owner approval remains part of final release sign-off under P7-13. No seed implementation changes were needed.

**Status:** In Progress

**Exit evidence:** Test reports, permission matrix results, restore record, deployment log, and acceptance sign-off.

## 5. MVP Feature Register

| Area | MVP | Later |
|---|---|---|
| Core identity | Authentication, roles, project access | Advanced identity federation |
| Projects | Full project and work breakdown workflow | Advanced portfolio optimization |
| Planning | Lists, Kanban, calendar, timeline | Resource leveling and AI scheduling |
| Site operations | Reports, attendance, evidence, observations | Tested offline synchronization |
| Procurement | Requests, orders, receipts, stock, allocation | Supplier portal or external procurement integration |
| Finance | Budgets, revisions, expenses, payments, approvals | Full accounting-system integration |
| Governance | Issues, risks, quality, documents | Advanced configurable workflow engine |
| Reporting | Dashboards and standard exports | Custom report builder and BI warehouse |
| Platforms | Responsive web | Native mobile applications |

## 6. Technical Decisions

Record architectural decisions only after review.

| ID | Decision | Status | Rationale | Owner |
|---|---|---|---|---|
| TD-001 | Use Django REST Framework and PostgreSQL | Proposed | Matches the approved preferred stack and construction workflow data needs | TBD |
| TD-002 | Use React/Vite/Tailwind | Proposed | Matches the approved frontend direction | TBD |
| TD-003 | Use a modular Django monolith | Proposed | Maintains module separation without premature distributed services | TBD |
| TD-004 | Use Redis and Celery for background work | Proposed | Supports exports and future asynchronous processing | TBD |
| TD-005 | Defer offline synchronization | Proposed | Requires confirmed requirements and tested conflict handling | TBD |
| TD-006 | Use GHS/GH₵ as default currency | Proposed | Matches the master brief | TBD |
| TD-007 | Use clearly marked synthetic demonstration data | Proposed | Prevents invented BSK records from appearing as real | TBD |
| TD-008 | Use the proposed development hierarchy as the planning baseline | Approved | The hierarchy is Development → Development Phase → Project → Work Package → Task/Activity; actual project records remain to be supplied | Project |
| TD-009 | Use configurable project categories for the planning baseline | Approved | Initial categories are Infrastructure, Road construction, Residential construction, Commercial construction, Utilities, Landscaping, Site development, and Other development works; category management remains configurable | Project |
| TD-010 | Use explicit role and project-scope permissions | Approved | Initial roles combine backend role, permission, organization scope, project membership, assignment, department scope, and record ownership; final policy details remain subject to review | Security |
| TD-011 | Initialize backend with Django 5.2 LTS and Django REST Framework | Adopted | Requirements constrain Django to the 5.2 LTS line and DRF to compatible 3.x; scaffold uses Python 3.14 and SQLite only for local startup | Engineering |
| TD-012 | Use one role-based frontend application | Adopted | Users share the React application; navigation and actions will be driven by backend permissions. A separate contractor portal can be considered if later validated by user needs | Product |
| TD-013 | Use Compose for local backend/frontend development | Adopted | Compose runs Django and Vite with source bind mounts; PostgreSQL, Redis, and Celery are added in P1-04 | Engineering |
| TD-014 | Isolate Compose project resources with a repository-specific project name | Adopted | Use `bsk-city-construction-dev` to avoid collisions with existing Docker containers and persistent volumes | Engineering |
| TD-015 | Standardize API success, error, and pagination envelopes | Adopted | Success responses use `message`, `data`, and `errors`; validation errors retain field details; page metadata remains inside `data` | Engineering |
| TD-016 | Use JWT bearer authentication with rotating refresh tokens | Adopted | Access lifetime is 10 minutes, refresh lifetime is one day, refresh tokens are blacklisted at logout and after rotation; built-in Django username accounts are used initially | Security |
| TD-017 | Enforce current database grants for organization/project authorization | Adopted | Active role assignments and permission grants are checked server-side; project list filtering matches both organization and project scope. Department and record-ownership checks remain domain-specific follow-up work | Security |
| TD-018 | Store audit events as append-only records | Adopted | Existing admin-managed organization/access-control changes are logged with actor, scope, action, entity, and changed field names; domain services explicitly record future status/approval actions without storing field values | Security |
| TD-019 | Use Django's storage abstraction with local development media | Adopted | `FileSystemStorage` is the development default, Compose persists files in a shared volume, and generated names plus signature validation form the initial baseline; production provider and operational upload rules remain open | Engineering |
| TD-020 | Use a frontend-first API integration queue | Adopted | Existing backend domains are aligned with permission-aware React workflows in phase order; backend scope remains governed by P1-P6, while `FI-01` to `FI-08` control end-to-end frontend delivery and verification | Engineering |

## 7. Open Business Decisions

| ID | Decision Needed | Why It Matters | Status |
|---|---|---|---|
| BD-001 | Confirm actual development hierarchy and project records | Prevents assumptions about BSK operations; P0-01 approved the proposed hierarchy as a planning baseline without fabricating records | Open |
| BD-002 | Confirm project category list | Controls project classification and reports; P0-02 approved the master-brief examples as the configurable planning baseline | Open |
| BD-003 | Confirm initial roles and permission matrix | Determines access behavior; P0-03 established the baseline matrix in `architecture.md` for review and policy confirmation | Open |
| BD-004 | Confirm project initiation, budget, and completion approvals | Determines workflow routing | Open |
| BD-005 | Confirm procurement approval limits and routing | Determines purchase workflow | Open |
| BD-006 | Confirm payment approval limits and routing | Determines financial controls | Open |
| BD-007 | Confirm budget revision rules | Determines revision and reporting logic | Open |
| BD-008 | Confirm project status values and transitions | Prevents inconsistent progress states | Open |
| BD-009 | Confirm document retention and access rules | Affects storage and permissions | Open |
| BD-010 | Confirm file storage provider | Affects Docker, backup, and deployment | Open |
| BD-011 | Confirm offline field requirements | Determines whether progressive offline capture belongs in MVP | Open |
| BD-012 | Confirm required PDF and Excel formats | Determines report implementation | Open |
| BD-013 | Confirm production hosting and backup responsibilities | Determines deployment acceptance | Open |
| BD-014 | Confirm long-term login identifier | Username login is the initial baseline; confirm whether BSK users should authenticate by username or email before onboarding | Open |
| BD-015 | Confirm permitted upload formats and maximum file sizes | Controls field evidence, storage, and validation rules; current formats and 10 MiB limit are provisional | Open |

## 8. Risks and Issues

| ID | Risk / Issue | Impact | Mitigation | Status |
|---|---|---|---|---|
| R-001 | Unverified BSK project data enters the system | False operational reporting | Use synthetic/demo records and require verified data review | Open |
| R-002 | Approval policies change | Rework or incorrect routing | Use configurable approval definitions | Open |
| R-003 | Inconsistent project status rules | Unreliable dashboards | Define transitions and derive progress consistently | Open |
| R-004 | Excessive backend or frontend module splitting | Slower implementation | Start with modular monolith and combine small apps | Open |
| R-005 | Overexposed contractor or financial access | Security breach | Explicit object and role permission tests | Open |
| R-006 | Procurement traceability gaps | Inventory and cost inconsistencies | Preserve request → order → receipt → allocation → consumption chain | Open |
| R-007 | Offline claims exceed tested capability | Operational failure | Defer and label offline functionality clearly | Open |
| R-008 | File uploads expose or consume resources | Security or cost issue | Validate types, sizes, access, storage, and lifecycle | Open |

## 9. Decision and Change Log

| Date | Type | Summary | Decision | Impact |
|---|---|---|---|---|
| 2026-12-04 | Planning | Created project planning documents | Architecture, implementation plan, and tracker established | No implementation started |
| 2026-12-04 | Decision | Established P0-01 planning baseline | Approved Development → Development Phase → Project → Work Package → Task/Activity for planning; actual BSK records remain unconfirmed | P0-01 complete |
| 2026-12-04 | Decision | Established P0-02 planning baseline | Approved configurable project categories for the MVP: Infrastructure, Road construction, Residential construction, Commercial construction, Utilities, Landscaping, Site development, and Other development works | P0-02 complete |
| 2026-12-04 | Decision | Established P0-03 planning baseline | Approved an explicit MVP role and permission matrix with backend enforcement, project-scoped access, and contractor restrictions; final BSK policy confirmation remains open | P0-03 complete |
| 2026-12-04 | Approval | Approved the consolidated P0 foundation baseline | The development hierarchy, categories, role matrix, MVP scope, architecture, implementation sequence, assumptions, and open-decision register are approved for implementation planning | P0-01 complete |
| 2026-12-04 | Implementation | Initialized backend project | Docker image build, Django system check, and initial SQLite migrations passed; deployment check produced development-only hardening warnings | P1-01 complete |
| 2026-12-04 | Implementation | Initialized frontend project | React/TypeScript/Vite/Tailwind scaffold passes lint and production build; role-based single frontend decision recorded | P1-02 complete |
| 2026-12-04 | Implementation | Configured Docker Compose | Backend and frontend images built; configured services returned HTTP 200; pre-existing orphan containers were preserved | P1-03 complete |
| 2026-12-04 | Implementation | Configured PostgreSQL, Redis, and Celery | Django migrations and PostgreSQL connection, Redis health, Celery worker ping, and HTTP smoke tests passed; Compose resources use a unique project name | P1-04 complete |
| 2026-12-04 | Implementation | Implemented the development hierarchy | Added scoped Development and DevelopmentPhase models, migration, admin/audit integration, REST CRUD endpoints, and 7 focused tests; full backend suite passes with 35 tests | P2-01 complete |
| 2026-12-04 | Implementation | Implemented project management | Added configurable categories and scoped project records, project-manager assignment validation, filtering/detail APIs, audit events, and 8 focused tests; full backend suite passes with 43 tests | P2-02 complete |
| 2026-12-04 | Implementation | Implemented project workspaces | Added the scoped workspace contract with hierarchy context and permission-keyed module navigation; full backend suite passes with 45 tests | P2-03 complete |
| 2026-12-04 | Implementation | Implemented work packages | Added hierarchical project work breakdown records, planning-scoped CRUD, validation, audit events, and focused tests; full backend suite passes with 51 tests | P2-04 complete |
| 2026-12-04 | Implementation | Implemented tasks and dependencies | Added task assignments, statuses, progress, dates, dependency types/lag, project integrity validation, audit events, and focused tests; full backend suite passes with 56 tests | P2-05 complete |
| 2026-12-04 | Implementation | Implemented milestones and schedule views | Added milestone CRUD and project schedule snapshots using real work packages, tasks, milestones, and dependencies; full backend suite passes with 60 tests | P2-06 complete |
| 2026-12-04 | Implementation | Implemented team and contractor assignments | Added scoped team members, contractor masters, project contractor assignments, validation, audit events, and focused tests; full backend suite passes with 66 tests | P2-07 complete |
| 2026-12-04 | Implementation | Implemented project progress | Added derived project/work-package progress from active task records, status counts, milestone counts, and cross-project scope tests; full backend suite passes with 69 tests | P2-08 complete |
| 2026-12-04 | Implementation | Implemented project activity history | Added project-scoped paginated audit activity with audit-view authorization and action/entity filters; full backend suite passes with 72 tests | P2-09 complete |
| 2026-12-04 | Implementation | Tested project-level permissions | Verified organization/project scopes across project APIs, schedule/activity permission separation, cross-project denial, and inactive-role revocation; full backend suite passes with 75 tests | P2-10 complete |
| 2026-12-04 | Implementation | Implemented daily and periodic site reports | Added project-traceable report and activity records, submission/review workflow, permissions, audit events, and focused tests; full backend suite passes with 81 tests | P3-01 complete |
| 2026-12-04 | Implementation | Implemented workforce deployment and attendance | Added project/report-linked deployments and attendance records, workforce permission scope, date/time validation, audit events, and cross-project tests; full backend suite passes with 85 tests | P3-02 complete |
| 2026-12-04 | Implementation | Implemented shared API conventions | Success, validation error, and pagination envelope tests pass; backend README and architecture contract updated | P1-05 complete |
| 2026-12-04 | Implementation | Implemented authentication | JWT login/refresh/logout and protected profile endpoint implemented; nine backend tests pass; username login is a provisional baseline pending business confirmation | P1-06 complete |
| 2026-12-04 | Implementation | Implemented organizations and scoped RBAC | Organization/department models, seeded role templates, server-side organization/project authorization and queryset filtering validated; all 17 backend tests pass | P1-07 complete |
| 2026-12-04 | Implementation | Implemented audit foundation | Append-only audit records, admin change hooks, and `audit-view` scoped read-only admin access validated; all 23 backend tests pass | P1-08 complete |
| 2026-12-04 | Implementation | Built the application shell and design system | Responsive role-permission-keyed navigation preview, dashboard, sample project table, and shared UI states/styles pass lint/build and browser interaction checks | P1-09 complete |
| 2026-12-04 | Implementation | Configured migrations, tests, and file handling | Django migration/test commands documented; signature-checked storage helper and persistent media volume validated; all 28 backend tests pass | P1-10 complete |
| 2026-12-04 | Documentation | Documented environment and setup commands | Added root quickstart, environment reference, and aligned backend/frontend setup instructions; Compose config and Django check pass | P1-11 complete |
| 2026-12-05 | Implementation | Implemented supplier and material catalogues | Added organization-scoped catalogue records, APIs, permissions, validation, audit, admin, and migrations; full backend suite passes with 180 tests | P4-04 complete |
| 2026-12-05 | Implementation | Implemented material requests | Added project-scoped multi-item requests, draft/submit/review/return workflow, scoped permissions, traceability, audit, admin, and request API tests; full backend suite passes with 188 tests | P4-05 complete |
| 2026-12-05 | Implementation | Implemented purchase requests and orders | Added material-request-linked purchase requests, separate submission/review permissions, supplier-specific purchase orders, quantity controls, audit, and workflow tests; full backend suite passes with 195 tests | P4-06 complete |
| 2026-12-05 | Implementation | Implemented deliveries and goods received | Added delivery records and partial goods receipt lines against issued orders, scoped receipt confirmation, ordered-quantity controls, audit, and focused API tests; full backend suite passes with 200 tests | P4-07 complete |
| 2026-12-05 | Implementation | Implemented stock locations and movements | Added scoped stock locations, stock balances, immutable receipt/transfer/adjustment movements, transactional quantity enforcement, and receipt-to-stock integration; full backend suite passes with 206 tests | P4-08 complete |
| 2026-12-05 | Implementation | Implemented project allocation and consumption | Added project allocations, request-line traceability, stock-linked field consumption, allocation and balance decrement enforcement, and focused API coverage; full backend suite passes with 208 tests | P4-09 complete |
| 2026-12-05 | Testing | Tested procurement traceability and contractor restrictions | End-to-end request-to-consumption trace passes; contractor project scope and procurement/inventory denials verified; 75 focused tests pass without running the full suite | P4-10 complete |
| 2026-12-06 | Planning | Changed delivery direction to frontend-first backend/API wiring | Established `FI-01` through `FI-08` as the ordered implementation tasklist, from authentication and projects through field operations, resources, finance, governance, and cross-role verification | Frontend integration in progress |
| 2026-12-06 | Implementation | Connected initial backend workflows to live frontend screens | Replaced preview project, planning, site, workforce, contractor, procurement, inventory, and finance sections with live API-backed React workflows; governance, documents, administration, reporting, and broader role verification remain | FI-01 through FI-06 in progress |
| 2026-12-06 | Integration | Completed FI-01 foundation shell and account wiring | Added persisted organization context, stale-data reset on switching, session-expiry cleanup, active role display, and verified login/RBAC/registration tests plus frontend lint/build | FI-01 complete |
| 2026-12-06 | Integration | Completed P2-11 project hierarchy and workspace wiring | Added live development, phase, category, project detail, workspace module, progress, and schedule UI against project APIs; 47 focused project tests pass | P2-11 complete |
| 2026-12-06 | Integration | Completed P2-12 planning and schedule wiring | Added live Schedule, Tasks, Work Packages, Dependencies, and Milestones UI; demo dependencies verified through project schedule APIs; 47 project tests pass | P2-12 complete |
| 2026-12-06 | Integration | Completed P2-13 cross-role project workflow verification | Confirmed contractor project scope and planning schedule visibility, and manager portfolio, hierarchy, and project-creation access | FI-02 complete |
| 2026-12-06 | Demo Data | Added repeatable local visualization seed | Added `seed_demo` for demo organization/users/projects/hierarchy/planning/site/resource/finance records and a frontend synthetic-data banner; repeatable execution and 4-project live API visibility verified | Demo workspace ready |
| 2026-12-06 | Integration | Completed P3-11 site evidence and mobile review wiring | Verified attachment upload, authenticated download, draft deletion, submitted-report read-only evidence, and manager review access at mobile width; focused tests, build, and lint pass | P3-11 complete; P4-11 next |
| 2026-12-06 | Integration | Completed FI-04 workforce and contractor claims UI | Verified manager-scoped contractor APIs, contractor project/claim restrictions, full claim review lifecycle, and workforce register/deployment/attendance workflows at 390px; restored P3-11 report submission; focused tests, Django checks, migration drift, lint, and build pass | FI-04 complete; FI-05/P4-12 next |
| 2026-12-06 | Integration | Completed FI-05 / P4-12 procurement and inventory UI wiring | Added live allocation and consumption workflows and resource demo data; verified procurement records, allocation creation, engineer-scoped allocation reads, and consumption at 390px; frontend lint/build and focused backend checks pass | P4-12 complete; P4-13 next |
| 2026-12-06 | Integration | Completed FI-05 / P4-13 resource traceability and contractor UI verification | Verified request-to-receipt-to-linked allocation and consumption in the browser at 390px; contractor saw only its assigned project, with Procurement/Inventory hidden and resource API reads denied | FI-05 complete; FI-06/P5-07 next |
| 2026-12-06 | Implementation | Completed P5-07 configurable approval requests and decisions | Added request/step/decision APIs, configurable multi-level routing, scoped reviewer authorization, requester cancellation, audit history, and budget submission UI alignment; 10 finance tests, Django checks, migration drift, frontend lint/build, and migrations pass | P5-07 complete; P5-08 next |
| 2026-12-06 | Implementation | Completed P5-08 financial summaries and audit history | Added scoped project finance summaries and finance-only audit history with approved/unpaid payment treatment; 18 finance and audit tests, Django checks, and migration drift pass | P5-08 complete; P5-09 next |
| 2026-12-06 | Testing | Completed P5-09 finance permission and amount verification | Added role-scope and payment role-separation coverage, tested exact budget/contract caps, and fixed finance list authorization plus paid-request double counting; 22 finance/audit tests, Django checks, and migration drift pass | P5-09 complete; FI-06/P5-10 next |
| 2026-12-06 | Integration | Completed FI-06 / P5-10 finance frontend workflows | Added editable finance records and return/resubmit actions, enabled scoped category reads for payment submitters, and verified expense/payment request workflows at desktop and 390px; 16 finance tests, Django checks, migration drift, frontend build, and lint pass | P5-10 complete; P5-11 next |
| 2026-12-06 | Integration | Completed FI-06 / P5-11 finance approval queue and summary UI | Added project-level financial summaries, approval decision/history UI, server-computed action capabilities, requester visibility, and reason-gated return/reject; browser checks passed at desktop and 375px, 22 finance/audit tests, Django checks, migration drift, frontend build, and lint pass | P5-11 complete; P5-12 next |
| 2026-12-07 | Verification | Completed FI-06 / P5-12 finance role and GHS verification | Verified scoped finance workflows and GHS formatting across finance UI and API tests; enabled Finance navigation for approval reviewers, removed client-side filtering that hid server-authorized rows, and gated tabs by capability; 22 finance/audit tests, Django checks, migration drift, frontend build, and lint pass | P5 complete; P6-01 next |
| 2026-12-07 | Implementation | Completed P6-01 issue and risk registers | Added project-scoped register APIs, assignment and lifecycle validation, escalation, audit, risk ratings, and repeatable synthetic issue/risk data; three focused API tests, Django checks, migration drift, applied migration, and repeatable seed verified | P6-01 complete; P6-02 next |
| 2026-12-07 | Implementation | Completed P6-02 quality and safety inspections | Added the project-scoped inspection API, quality permission enforcement, project-consistent work-package/task links, audit events, and repeatable synthetic examples; three focused API tests, Django checks, migration drift, applied migration, and seed repeatability verified | P6-02 complete; P6-03 next |
| 2026-12-07 | Implementation | Completed P6-03 corrective actions | Added project-scoped action APIs with one-of-three source links, project-scoped assignment validation, follow-up and resolution workflow, protected source deletion, audit events, and repeatable synthetic action data; 35 related issue, inspection, corrective-action, and site-report tests pass | P6-03 complete; P6-04 next |
| 2026-12-07 | Implementation | Completed P6-04 document categories and versions | Added organization-scoped categories, project document metadata, versioned opaque uploads, scoped downloads, audit and cleanup; four document tests and 34 document/site/file tests pass, migration/checks/seed repeatability verified. A broader governance test run found existing SQLite UNION ordering errors in issue, quality, and corrective-action permission querysets | P6-04 complete; P6-05 next |
| 2026-12-08 | Implementation | Completed P6-05 executive dashboard | Added live, permission-scoped executive summary metrics and six-month expenditure trend; seeded repeatable dashboard examples and verified executive API response; detailed role/filter/permission verification remains tracked under P6-11 | P6-05 complete; P6-06 next |
| 2026-12-08 | Implementation | Completed P6-06 management reports API | Added permission-scoped project, procurement, finance, risk/issue, and delay report endpoints plus a seeded overdue task example; Django system check, Python compilation, and Compose seed pass | P6-06 complete; P6-07 next |
| 2026-12-08 | Implementation | Completed P6-07 report filters | Added date, project, phase, department, contractor, and status filters with scoped relationships and filter echo metadata; seeded multiple synthetic departments and refreshed Compose demo data | P6-07 complete; P6-08 next |
| 2026-12-08 | Implementation | Completed P6-08 report exports | Added filtered PDF and Excel downloads for the executive summary and management reports with private response headers; reused existing synthetic report data and introduced no runtime dependencies | P6-08 complete; P6-09 next |
| 2026-12-08 | Verification | Completed P6-09 synthetic demo-data labeling | Verified seed and workspace labels; added API classification and prominent export notices with demo-prefixed filenames; focused generated PDF/XLSX notice check, Django checks, lint, and build pass | P6-09 complete; P6-10 next |
| 2026-12-08 | Implementation | Completed P6-10 governance, documents, and reports UI | Connected issue/risk/quality/corrective-action workflows, versioned document management, and filtered PDF/XLSX reporting to the app; reused existing synthetic seed records; frontend lint/build pass; Django check unavailable in this environment | P6-10 complete; P6-11 next |
| 2026-12-08 | Verification | Completed P6-11 dashboard, reports, filters, exports, and permissions | Verified live seeded dashboard/report payloads, all report filter dimensions, PDF/XLSX delivery, and role boundaries in Docker and the browser; fixed renderer-query export 404, enforced reports-view denial, and scoped visible report choices to user grants | P6 complete; FI-08 next |
| 2026-12-08 | Integration | Completed FI-07 governance and reporting UI wiring | Connected issue/risk/quality/action registers, document version workflows, and permission-aware management reports; live filter/export and role display verification recorded under P6-11 | FI-07 complete; FI-08 next |
| 2026-12-08 | Integration | Connected the Approvals page before FI-08 | Replaced the placeholder with permission-aware finance, material, and purchase review queues; verified seeded finance and purchase records live in Docker without changing their decisions | FI-08 remains next |
| 2026-12-08 | Verification | Completed FI-08 role and responsive regression | Verified permission-filtered navigation across all five seeded roles and live finance, material, and purchase approval queues; stacked the finance approval queue into mobile cards; lint, build, and diff checks pass, with nine existing lint warnings noted | FI complete; P7-01 next |
| 2026-12-08 | Testing | Completed P7-01 backend and API tests | All 268 Django tests pass; added reporting API/export/filter/permission coverage and fixed malformed date validation; Django checks and migration drift pass | P7-01 complete; P7-02 next |
| 2026-12-08 | Testing | Completed P7-02 permission tests | Verified exact grants and scoped API access for all six seeded roles; fixed contractor read access to match contractors-view without broadening writes; all 271 backend/API tests pass | P7-02 complete; P7-03 next |
| 2026-12-08 | Testing | Completed P7-03 frontend workflow tests | Four Playwright tests pass against the live Docker app across executive, manager, procurement, and finance workflows; approval controls are inspected without changing decisions; build passes and lint has nine pre-existing warnings | P7-03 complete; P7-04 next |
| 2026-12-08 | Testing | Completed P7-04 file upload tests | 38 upload, document, and site report tests pass; validated type/signature, size boundary, persistent storage, download security, project access, rollback cleanup, and an idempotently seeded synthetic report photo; fixed anonymous site attachment authorization error | P7-04 complete; P7-05 next |
| 2026-12-08 | Testing | Completed P7-05 migration and rollback checks | The isolated Django rollback round-trip unapplied the full migration graph and reapplied all leaf nodes; migration recorder returned to its starting set; live DB has no pending migrations; system and drift checks pass | P7-05 complete; P7-06 next |
| 2026-12-09 | Security | Completed P7-06 security review | Added login/refresh throttling, production fail-closed environment guards, and security regression tests; npm and Python dependency audits found no known vulnerabilities; transport hardening is tracked in P7-08 | P7-06 complete; P7-07 next |
| 2026-12-09 | Operations | Completed P7-07 backup and restore test | Restored custom PostgreSQL archive to a scratch DB and matched all 73 public table counts; media restore matched paths and SHA-256 for all 11 files; documented local backup/restore instructions | P7-07 complete; P7-08 next |
| 2026-12-09 | Deployment | Completed P7-08 production Docker configuration | Built backend/worker/frontend production images; verified standalone Compose config and full temporary stack with migrations, static collection, health, SPA, static, and API proxy; documented remaining conditional HSTS choices | P7-08 complete; P7-09 next |
| 2026-12-09 | Operations | Completed P7-09 monitoring and error handling | Added readiness checks, request-ID logging, generic safe API 500 responses, and Compose health checks; confirmed healthy/degraded/recovery states and worker ping in a temporary stack | P7-09 complete; P7-10 next |
| 2026-12-09 | Acceptance | Completed P7-10 seeded-role user acceptance walkthrough | Six new representative-role UAT scenarios and four existing seeded workflow scenarios pass (10 total); all interactions were read-only; business-owner release approval remains in P7-13 | P7-10 complete; P7-11 next |

## 10. Completion Record

Complete this section for each released milestone.

| Milestone | Completed Date | Evidence | Approved By | Notes |
|---|---|---|---|---|
| P0 - Foundation Approval | 2026-12-04 | Consolidated foundation baseline and tracker approval recorded | — | Complete; implementation planning may proceed to P1 |
| P1 - Product Foundation | 2026-12-04 | P1-01 backend, P1-02 frontend, P1-03 Compose, P1-04 data/worker services, P1-05 API response contract, P1-06 authentication, P1-07 scoped RBAC, P1-08 audit foundation, P1-09 application shell, P1-10 migrations/tests/file handling, and P1-11 setup documentation validated | — | Complete |
| P2 - Core Project Management | 2026-12-04 | P2-01 through P2-10 hierarchy, project management, workspaces, planning, milestones, schedules, assignments, progress, audit activity, and project-level permission isolation validated | — | Complete |
| P3 - Site Operations | — | P3-01 reports/activities and P3-02 workforce deployment/attendance validated | — | In Progress |
| P4 - Workforce and Procurement | 2026-12-05 | P4-01 through P4-10 workforce, contractor, procurement, receipt, stock, allocation, consumption, end-to-end traceability, and contractor restrictions validated | — | Complete |
| P5 - Finance and Approvals | — | — | — | Not Started |
| P6 - Governance and Reporting | 2026-12-08 | P6-01 through P6-11 completed; live dashboard, governance UI, permission-scoped reports, filters, and PDF/XLSX exports verified in Docker | — | Complete |
| P7 - Stabilization and Deployment | 2026-12-09 | P7-01 backend/API, P7-02 permission matrix, P7-03 frontend workflow suite, P7-04 upload/storage checks, P7-05 migration rollback round-trip, P7-06 security review, P7-07 backup/restore verification, P7-08 production Docker configuration, P7-09 monitoring/error handling, and P7-10 seeded-role UAT complete; 10 Playwright scenarios pass; P7-11 through P7-13 remain, including business-owner sign-off | — | In Progress |
| FI - Frontend-First API Wiring | 2026-12-08 | FI-01 through FI-08 complete; role-scoped UI and responsive regression recorded; remaining stabilization and acceptance work moves to P7 | — | Complete |
