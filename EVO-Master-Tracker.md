# BSK Construction Platform — Evolution Master Tracker

## 1. Document status

- **Purpose:** Track implementation of the new direction in `MASTER-EVOLUTION-PROMPT.md` and `MASTER-EVOLUTION-Convo.md`.
- **Assessment:** `EVO-Assessment.md` (2026-12-10).
- **Plan:** `EVO-Implementation-plan.md`.
- **Original MVP tracker:** `MASTER-TRACKER.md` remains authoritative for original phases and deployment.
- **Overall EVO status:** Not Started — assessment and planning prepared; no application code changed.
- **Current phase:** EVO-0 — Baseline audit and design decisions.
- **Task label convention:** `EVO-<phase>-<sequence>`.
- **Statuses:** Not Started, In Progress, Blocked, Complete, Deferred.

## 2. Workstream overview

| ID | Workstream | Status | Depends on | Exit result |
|---|---|---|---|---|
| EVO-0 | Baseline audit and design decisions | Complete | Assessment | Verified implementation/permission baseline and safe design decisions |
| EVO-1 | Site/work-area foundation and data continuity | Not Started | EVO-0 | Explicit sites with preserved project-level records |
| EVO-2 | Connected daily field operations | Not Started | EVO-1 | Site-scoped workforce, resource, reporting, and PM review workflow |
| EVO-3 | Measurable and verified progress | Not Started | EVO-0, EVO-2 | Clear, evidence-based physical and schedule progress |
| EVO-4 | Investor relationships and access boundary | Not Started | EVO-0 and BSK relationship decisions | Secure relationship-scoped investor access |
| EVO-5 | Approved updates and investor experience | Not Started | EVO-3, EVO-4 and BSK disclosure decisions | Curated, approved content for intended audience |
| EVO-6 | End-to-end acceptance and release readiness | Not Started | EVO-1 through EVO-5 | Verified EVO scenarios and documented release state |

## 3. Assessment findings to carry forward

- Existing construction MVP has development/phase/project/work-package/task/milestone hierarchy and live modules for site reports, workforce, contractors, procurement, inventory, finance, approvals, issues, quality, documents, and internal reporting.
- No first-class physical Site/work-area model exists; field records are project-scoped.
- No investor relationship, disclosure, investor API, or investor UI domain exists in the repository.
- Investor access must be distinct from internal role assignment and must be denied by default for internal operational data.
- Progress claim/verification semantics and equipment issue/return coverage require code-level baseline audit before design is finalized.
- Original tracker records P7 deployment documentation, deployment, and responsive cross-role release sign-off as outstanding. Do not accidentally mark them complete here.
- Offline sync remains deferred unless separately justified and implemented/tested.

## 4. Detailed checklist

### EVO-0 — Baseline audit and design decisions

- [x] EVO-0-01 Record checkout status and inspect existing changes before edits
- [x] EVO-0-02 Map project/site-sensitive API routes, permissions, querysets, file endpoints, exports, and frontend flows
- [x] EVO-0-03 Audit physical progress aggregation, contractor claims, evidence, and reviewer semantics
- [x] EVO-0-04 Audit attendance clock-in/out, correction, worker/employer links, and equipment lifecycle
- [x] EVO-0-05 Re-run focused backend, frontend, migration, and acceptance baseline; record pass/fail evidence
- [x] EVO-0-06 Decide additive Site migration/backfill approach without inventing actual locations
- [x] EVO-0-07 Record BSK decisions required for site assignments, investor relationship taxonomy, approvers, and disclosure

**Exit evidence:** Baseline command/results and code map attached below; unresolved business decisions listed; migration/security design reviewed.

**EVO-0-02 code map (2026-12-11):**

- **Route roots:** `backend/config/urls.py` mounts `/api/projects/`, `/api/site/`, `/api/workforce/`, `/api/contractors/`, `/api/procurement/`, `/api/inventory/`, `/api/finance/`, `/api/issues/`, `/api/quality/`, `/api/documents/`, and `/api/reports/` (plus auth). Resource routes are registered in each app's `urls.py`.
- **Hierarchy/planning:** `/api/projects/` exposes developments, phases, categories, projects, work packages, tasks, dependencies, milestones, team members, contractors, and contractor assignments. `ProjectHierarchyViewSetMixin` uses `ScopedRolePermission` for project-level `projects-view/manage`; per-object scope derives from the related project's organization and ID. `TaskViewSet` also invokes `calculate_task_progress` (progress semantics audited in EVO-0-03).
- **Field operations:** `/api/site/` exposes reports, activities, workforce deployments, attendance, equipment usage, material consumption, report attachments, and observations. Reports and related resources are project-scoped through `RoleAssignment`; operation-specific viewsets have permission classes and scoped `get_queryset()` methods. Report activity/attachment permission resolution follows their parent report. Site report uniqueness currently keys on project, report type, and date. There is no Site entity in the route/model map.
- **Workforce distinction:** `/api/workforce/` mounts worker CRUD and related attendance/deployment endpoints. `WorkerPermission` and `WorkerViewSet.get_queryset()` scope worker records to organization assignments with workforce permissions; the worker register is not currently site/project-specific. Attendance/deployment routes also appear under `/api/site/` and derive scope from associated project records.
- **Other project-linked domains:** contractor contracts/submissions; procurement material/purchase requests, orders, and deliveries; inventory allocations and stock movement; finance requests/approvals/summaries/audit; issues and quality inspections/corrective actions. These apps define endpoint-specific permission classes and querysets. Site fields added to their models will require serializer validation of project/site consistency and corresponding access tests, not frontend-only filters.
- **Files:** Site report evidence download is `/api/site/attachments/{id}/download/` (`SiteReportAttachmentViewSet`); document version download is `/api/documents/{id}/versions/{version_id}/download/` (`DocumentViewSet`). Both use `FileResponse` after object retrieval/permission checks. They are critical future site/investor authorization boundaries.
- **Reports/exports:** `/api/reports/executive-summary/`, `/api/reports/filter-options/`, and `/api/reports/<report_type>/` provide internal dashboard/report data; `ManagementReportView` can return PDF/XLSX via shared `export_response`. Filters include organization/project/phase/date dimensions and the backend checks report permissions. Investor outputs must be a separate curated surface rather than reusing these internal export endpoints.
- **Frontend flows:** `App.tsx` permission-filters navigation and loads organization projects. `ProjectsWorkspacePage` handles development/project hierarchy; `PlanningPage` queries by project. `SiteOperationsPage` loads reports, consumption, allocations, and observations by project. `WorkforcePage` loads worker/attendance/deployment data, with attendance linked to deployments. `ProcurementPage`, `InventoryPage`, and `ContractorsPage` work from project/org context. `DocumentsPage` and `ReportsPage` provide document and internal report/export flows. Screens currently use project selectors/IDs; none has a first-class site selector or investor area.
- **Design consequence:** EVO-1/EVO-2 must choose whether assignment grants are project-wide, site-specific, or both, and define the interaction/fallback for legacy project-only assignments. A `site` query parameter alone is not authorization. Parent/child consistency must be validated (site belongs to project; report/activity/resource/task links agree), and list, detail, export, and file paths must enforce the same effective scope.

**EVO-0-02 evidence boundary:** This task mapped route registration, representative permission/queryset patterns, download/export handlers, and screen/API call sites. It did not execute endpoint authorization scenarios or audit every branch in every domain app; those belong to EVO-0-05 and later tests.

**EVO-0-03 progress audit (2026-12-11):**

- **Task entry:** `Task.progress_percent` is an editable integer (0–100), default 0. `TaskSerializer` validates its range but has no evidence/verification state. Task status and percentage are separate values; code permits combinations unless other validation applies.
- **Project/work-package rollup:** `calculate_task_progress()` takes the unweighted arithmetic mean of active task percentages, rounded half-up to an integer. It returns task counts by status. Project `/api/projects/{id}/progress/` applies that helper to project tasks and each active work package's tasks. It counts milestones whose status is `achieved`; there is no weighted-scope basis or milestone evidence/verification field in the inspected model.
- **Dashboard/report rollups:** Overview UI and schedule charts also average task percentages. Management reporting uses `Avg("tasks__progress_percent", filter=Q(tasks__is_active=True))`. These are physical-completion-looking metrics but are actually unweighted averages of manually entered task values. Current response/UI labels include “Task progress” or “progress”; there is no explicit verified flag or calculation method exposed.
- **Contractor claims:** `ContractorProgressSubmission` stores contract, period, claimed completion percent, description, creator/submitter, status, submit/review timestamps, reviewer, and reviewer comment. Values are constrained to 0–100, and one claim is allowed per contract and period. Contractor can edit draft/returned submissions and submit; an authorized reviewer can approve or return a submitted claim, with a comment required on return. Approval records who/when and status. No attachment/evidence relation exists on the claim, and approving a claim does not update task/project progress in inspected code.
- **Site evidence:** `SiteReportAttachment` is attached to a report; site activities can refer to a task or work package. Those records are not directly linked by the audited progress helper to the value on Task. A report's narrative or attachment therefore does not currently provide a recorded verification basis for task percentages.
- **Audit:** Task/project changes are handled by model change audit hooks and report events; contractor claim submit/review emits status-change audit records. The current Task model does not have progress-specific author/reviewer/verification history. Claim state changes retain current fields, but no immutable revision history of claim percentage/description was found in the inspected model.
- **Recommended EVO-3 treatment:** Do not infer an approved metric from current values. First document and label the existing arithmetic average as an unweighted task-entry average, or avoid presenting it as verified physical progress until BSK approves scope/evidence rules. Define claim vs verified progress separately; connect evidence and authorized verification before using progress externally. Keep schedule state and financial metrics separate. This audit identifies a semantic gap; no progress behavior was changed.

**EVO-0-03 evidence boundary:** Inspected `projects/progress.py`, task/milestone models and serializer, project progress action, management report aggregation, Overview dashboard calculations, contractor progress model/serializer/review action, and related frontend display. No tests were run and no progress formula was modified in this task.

**EVO-0-04 attendance/equipment audit (2026-12-11):**

- Attendance is entered by an authorized user against a deployment, optionally linked to a same-project, same-date draft report. It captures status, local `TimeField` check-in/check-out, hours, notes, and recorder. The serializer calculates elapsed hours when both times are supplied, but callers may also enter hours directly. Negative hours and checkout earlier than check-in are rejected. Because values are time-only, an overnight shift crossing midnight cannot be represented.
- The record is unique per deployment/date (standalone) or deployment/report/date. Linked attendance is protected from edits once its report is submitted. There is no dedicated correction reason, approver, or immutable revision history. “Clock in/out” currently means supervisor-entered time, not worker self-service or independently verified device capture.
- `Worker` is an organization-scoped person without requiring an account. `WorkforceDeployment` supports either user or Worker and may include contractor assignment, work package, or task. Worker has employment type but no durable contractor/employer FK; contractor linkage is on deployment.
- `EquipmentUsage` is a project-scoped usage log with free-text name/identifier, usage date, hours, optional report/operator, notes, and recorder. No asset register, issue/return transaction, current custodian, condition, maintenance, or stock availability exists, so usage can be recorded but custody/return cannot be proven.
- Materials have stronger traceability through receipt/transfer/consumption/adjustment stock movements and project allocations/consumption linked optionally to report, task, and work package. A general explicit return-from-site/allocation transaction was not found; stock adjustment or transfer does not encode that business reason.

**EVO-0-05 baseline checks (2026-12-11):**

- Backend `manage.py check`: passed with no issues.
- Backend `makemigrations --check --dry-run`: passed; no changes detected.
- Focused Django modules `tests.test_workforce`, `tests.test_site_reports`, `tests.test_inventory_stock`, `tests.test_project_management`, and `tests.test_contractors` ran locally using `backend/.venv`. Combined invocation reported 158 tests and one import error because `tests.test_reporting` is not a valid module path; the other 157 tests completed without a reported failure. Reporting tests were then invoked as `apps.reporting.tests`: 9 passed.
- `test.ps1` Docker execution was unavailable because the Docker Desktop Linux engine named pipe was missing. Local Django tests are not PostgreSQL/Compose integration evidence.
- Frontend `npm run lint` completed without errors and reported 9 `react(set-state-in-effect)` warnings in DocumentsPage, ReportsPage, ProjectsWorkspacePage, PlanningPage, and GovernancePage. `npm run build` passed (`tsc -b` and Vite production build).
- No browser/UAT, Docker/PostgreSQL, or full suite was run; no test was added. These are recorded limitations, not hidden pass claims.

**EVO-0-06 migration decision:** Add a project-owned Site/work-area entity additively. Keep `site` nullable on existing project-scoped operational rows during transition; do not synthesize a “main site” or assign a real location in a migration. Existing project-only records remain readable and identifiable. Require a site for new operations only after explicit project sites and transition behavior are agreed. Backfill only from a BSK-approved mapping, preserving IDs and audit history and validating rollback. Any site-based uniqueness rule must account for legacy null references and database null semantics. This is a technical recommendation, not a claim about BSK's actual site layout.

**EVO-0-07 decisions register:** D-01–D-08 remain open: actual site names/mapping; who creates sites and assigns supervisors; attendance/check/correction policy; contractor-worker linkage; equipment custody needs; progress verification and weights; relationship terminology/scope/access administration; update approvers/audiences, correction/retention, and any financial disclosure. No entitlement or policy is inferred. These decisions do not prevent additive schema design, but actual-site backfill and investor publication/entitlements depend on BSK confirmation.

**EVO-0 exit:** Assessment/code map, local baseline evidence, additive migration recommendation, and open BSK decisions are recorded. EVO-0 is complete as an audit/design checkpoint; implementation phases remain not started.

### EVO-1 design record — Site/work-area schema (EVO-1-01)

**Status:** Schema contract defined; model/migration not yet implemented. Every Site belongs to exactly one Project; a Project may have zero or more Sites. Site does not replace Development, Phase, Project, Work Package, or Task.

| Field | Proposed type/behavior | Rationale |
|---|---|---|
| `id` | UUID primary key | Matches existing project-domain identifiers. |
| `project` | Required FK to Project, related name `sites` | Project ownership; no cross-project site sharing. |
| `name` | Required text, max 200 | Human-readable location/work-area label, entered from verified project setup. |
| `code` | Required slug, max 50 | Stable short reference, unique within its project. |
| `description` | Optional text | Scope/details without imposing unconfirmed taxonomy. |
| `location` | Optional text, max 255 | Free-form description; no assumed address or coordinate system. |
| `status` | `active` / `inactive`, default `active` | Close sites while retaining historic references. |
| `created_at`, `updated_at` | Automatic timestamps | Existing project-model convention. |

**Constraints and behavior:**

- Unique `(project, code)` and `(project, name)`; do not require global code uniqueness. Case-insensitive matching is not specified in the current project models and remains a future consistency decision.
- A Site is never shared between projects. Any future row carrying both `project` and `site` must validate that the site belongs to that project; related report/task/work-package/deployment/resource references must be project-consistent too.
- Inactive Sites remain visible for history but cannot be selected for new operational records. Editing existing drafts against inactive Sites requires a consistent API rule in EVO-1-02/03.
- Prefer deactivation over direct deletion after usage. API/admin should protect referenced Sites. Project-level deletion/cascade behavior follows existing project hierarchy pending a broader retention decision.
- Do not add supervisor assignment, site type, coordinates, area/plot hierarchy, or a second organization FK. Current business decisions do not support those fields yet.
- Preserve the current project FK on operational rows; add nullable Site references later. Existing records remain `site=NULL` until BSK confirms a mapping. Do not create a synthetic default Site. Require Site for new records only after explicit Site setup and transition behavior are delivered.

**Open inputs:** D-01 (real site names/boundaries/mapping) and D-02 (site creation and supervisor assignment) remain open. They do not block the generic schema contract; they block real-site seed data and assignment policy.

**Completion evidence:** Fields, ownership, constraints, status lifecycle, referential checks, legacy compatibility, and excluded assumptions are documented here. No model, migration, API, or UI was changed.

**EVO-1-02 implementation (2026-12-11):** Added `Site` to `apps.projects.models` and registered it in Django admin using the audit-tracked admin base. Added migration `projects.0008_site` to create only the new table with UUID key, required project FK, name/code, optional description/location, active/inactive status, timestamps, and project-scoped unique constraints. This migration does not modify or backfill existing operational records; no synthetic site rows are created. The pre-existing local `db.sqlite3` was not migrated or otherwise modified because Docker/PostgreSQL was unavailable; migration application was exercised by the isolated Django test database.

**EVO-1-02 verification (2026-12-11):** `manage.py check` passed; `makemigrations --check --dry-run` passed with no changes. `manage.py test tests.test_project_management tests.test_migration_rollback` passed (42 tests); this includes full migration rollback/reapply on Django's isolated test database. The Docker daemon was not reachable from the command environment, despite being reported running, so PostgreSQL/Compose migration verification remains outstanding. `git diff --check` passed.

**EVO-1-03 API and permission implementation (2026-12-11):** Registered `/api/projects/sites/` and detail routes. Added `SiteSerializer`, project ownership immutability on update, active-project validation on write, filtering by project/organization/status/search, and queryset restriction through existing `projects-view` project/organization grants. Create/update/delete require existing `projects-manage` grants; detail scope resolves through owning project. Unfiltered lists are allowed to users with active project-view grants but only return their authorized projects. Site create/update/delete are audit logged with organization and project IDs. Added tests for create/list/audit, project-scoped list/detail isolation, and rejecting project reassignment.

**EVO-1-03 verification (2026-12-11):** `manage.py test tests.test_project_management` passed (44 tests, including 3 new Site API tests). Django system check passed and migration drift check reported no changes. `git diff --check` passed. Docker is not reachable from this command environment; tests ran on the local isolated Django test database. Frontend site selection is EVO-1-04 and remains pending.

**EVO-1-04 frontend implementation (2026-12-11):** Added a Sites section to project detail. Users with project manage permission can create and edit Site name/code/location/description and activate/deactivate Sites; users with project view permission can browse and select active Sites to see their details. The form posts to the scoped Site API and does not create default Sites. Empty state explains that project-level legacy records remain usable without a Site. Inactive Sites remain visible in history but cannot be selected as the active Site.

**EVO-1-04 verification (2026-12-11):** `npm run lint` completed with no errors and 9 existing `react(set-state-in-effect)` warnings across DocumentsPage, PlanningPage, ReportsPage, GovernancePage, and the existing hierarchy effect in ProjectsWorkspacePage; the new Site loading reset is explicitly annotated. `npm run build` passed TypeScript compilation and Vite production build. `git diff --check` passed. No live browser/API integration or responsive viewport session was available; visual behavior remains to be confirmed during EVO-1-05 acceptance.

**EVO-1-05 acceptance (2026-12-11):** Added tests demonstrating multiple Sites can belong to one project, adding Sites leaves an existing project-level report unchanged, project-scoped Site lists exclude other projects, direct detail access to another project's Site is denied (403), and project reassignment is rejected. Added a site-report regression/design test confirming duplicate daily reports remain unique by `(project, report_type, report_date)`. This is a current limitation: reports have no Site FK yet, so multiple same-day reports per Site cannot be represented. EVO-2-01 must add Site to reports and replace the uniqueness key with a site-aware rule while handling legacy null-site rows. Migration `0008_site` is create-table-only and makes no data changes; full migration rollback/reapply passed previously in EVO-1-02. New Site plus legacy report continuity was exercised in the isolated test DB. Existing local dev DB and production DB were not migrated; Docker/PostgreSQL remains unavailable in this command environment.

**EVO-1-05 verification (2026-12-11):** `manage.py test tests.test_project_management tests.test_site_reports tests.test_migration_rollback` passed (74 tests). This includes API visibility/denial, multiple Sites, same-day project-level report uniqueness, legacy report persistence when Sites are added, and full migration rollback/reapply. `git diff --check` passed. No production-data migration or live responsive browser/UAT run was performed.

### EVO-1 — Site/work-area foundation and continuity

- [x] EVO-1-01 Define Site/work-area fields, constraints, and project ownership
- [x] EVO-1-02 Implement additive migration and explicit legacy-record treatment
- [x] EVO-1-03 Add site API, serializers, administration, and scoped permissions
- [x] EVO-1-04 Add project workspace site management and selection
- [x] EVO-1-05 Test multiple sites, same-day reporting key design, direct-object denial, and migration continuity

### EVO-2 — Connected field operations

- [x] EVO-2-01 Scope site reports, activities, attachments, and observations
- [x] EVO-2-02 Scope workforce assignments, deployments, and attendance while supporting workers without accounts
- [x] EVO-2-03 Connect site to material request, delivery, allocation, use, return/adjustment as applicable
- [x] EVO-2-04 Confirm or implement equipment custody issue/return lifecycle
- [x] EVO-2-05 Connect daily report to actual field records and avoid duplicate entry
- [x] EVO-2-06 Complete supervisor-to-PM workflow in responsive UI
- [x] EVO-2-07 Add transition, quantity, audit, and site-boundary tests

#### EVO-2 implementation evidence

**EVO-2-01 implementation (2026-12-11):** Added nullable, protected `SiteReport.site` FK and included Site in the report API. Serializer validates Site belongs to the selected Project, prevents newly assigning inactive Sites, and applies matching uniqueness validation. Replaced the single project/type/date uniqueness rule with two conditional rules: legacy unscoped reports remain unique by project/type/date (`site IS NULL`); site-scoped reports are unique by project/site/type/date (`site IS NOT NULL`). Existing report rows remain unassigned and the migration contains no data backfill. Added optional `site` filters to report, activity, attachment, and observation lists, following the report relationship for child records. Existing project/module permission checks remain authoritative; this change does not create per-Site role grants or broaden data access.

**EVO-2-01 verification (2026-12-11):** Django checks and migration drift passed. Report/project/migration tests passed (77 tests across the final full and focused runs). Coverage includes legacy null-site uniqueness, same-day reports at different Sites, duplicate prevention at one Site, cross-project/inactive Site rejection, child-list filters, and migration rollback/reapply. `git diff --check` passed. Local isolated SQLite test DB used; Docker/PostgreSQL/live browser checks unavailable.

**EVO-2-02 implementation (2026-12-11):** Added a nullable, protected Site FK to workforce deployments; Site assignment must match the project, must be active when newly assigned, and must agree with any linked report. Attendance exposes and inherits its Site from the deployment, and linked reports must match that Site and work date. Deployment uniqueness now preserves the project-level key for legacy unscoped records while allowing a separate same-day assignment per Site; duplicate assignments at the same Site remain rejected. Added Site filters to deployment and attendance lists and Site metadata to admin. Existing Worker records without user accounts, free-text role titles for combined responsibilities, and project/organization role authorization are preserved. No legacy deployment was backfilled.

**EVO-2-02 verification (2026-12-11):** `manage.py test tests.test_site_reports tests.test_workforce tests.test_project_management tests.test_migration_rollback` passed (109 tests). Django system checks passed; migration `makemigrations --check --dry-run` reported no changes. Tests cover non-login Worker deployment and attendance, Site/date filters, per-Site duplicate rules, report/Site consistency, inactive Site rejection, legacy behavior, and migration rollback/reapply. Tests used a local isolated SQLite DB; Docker/PostgreSQL/live browser checks remain outstanding.

**EVO-2-03 implementation (2026-12-11):** Added nullable Site links to material requests, stock locations, project allocations, and consumption records. Purchase requests/orders expose the source request Site; deliveries expose both the requested Site and the actual receiving Site from the selected stock location. Approved request Site carries into allocations; consumption inherits the allocation Site or its linked report Site, and report/allocation/consumption Site consistency is validated. Added Site filters across requests, deliveries, stock locations, allocations, stock balances, movements, and consumption. New Site references must belong to the same project; legacy rows remain unscoped with no backfill. Existing adjustment movements remain the available quantity correction mechanism and are Site-filterable through their stock location; no separate return workflow or policy was invented.

**EVO-2-03 verification (2026-12-11):** `manage.py test tests.test_procurement_traceability tests.test_material_requests tests.test_inventory_stock tests.test_delivery_workflow tests.test_site_reports tests.test_migration_rollback` passed (58 tests), including an end-to-end request → purchase → delivery → Site allocation → consumption trace and cross-project/incorrect-Site rejection. Django checks and migration drift passed. Local isolated SQLite DB used; Docker/PostgreSQL/live browser checks remain outstanding.

**EVO-2-04 implementation (2026-12-11):** Added an additive equipment custody record and `/api/site/equipment-custody/` endpoints to issue equipment to either an active project-organization Worker or an active user account, record issuing actor/time, Site, and free-text condition/notes, and record return actor/time/condition/notes through a dedicated return action. Open issued items can be listed by project, Site, recipient, and identifier. A nonblank identifier cannot be issued twice concurrently in the same project; a returned item can be reissued. Issue and return events are audited. Existing EquipmentUsage records remain intact and separate. No asset register or contractor-worker association policy was introduced; without an identifier, an equipment item cannot be deduplicated against another open issue. D-04 remains open for detailed BSK confirmation.

**EVO-2-04 verification (2026-12-11):** `manage.py test tests.test_site_reports tests.test_project_management tests.test_migration_rollback` passed (80 tests). Tests cover Worker recipient without login, issue/return actor and timestamp, audit events, duplicate-open protection, reissue after return, multiple/foreign recipient rejection, and project/migration regressions. Django checks and migration drift passed; local isolated SQLite test DB used. Docker/PostgreSQL/live browser checks remain outstanding.

**EVO-2-05 implementation (2026-12-11):** Added a read-only `field_records` section to each SiteReport API representation. It provides counts and direct API URLs for linked work activities, workforce deployments, attendance, equipment usage, material consumption, and observations. These are references to their existing domain records; the report does not duplicate their operational fields or create parallel records. Report querysets prefetch these relationships.

**EVO-2-05 verification (2026-12-11):** Added an API test that creates one linked record in each category and verifies report references/counts. `manage.py test tests.test_site_reports` passed (35 tests). Django check and migration drift check passed; `git diff --check` passed. Tests used the local isolated SQLite test DB. Docker/PostgreSQL and live UI verification remain outstanding.

**EVO-2-06 implementation (2026-12-11):** Connected the Site Operations workflow from draft report creation through PM review. Reports can be assigned to active Sites; expanded report workflow now shows progress across work, workforce/attendance, resources, evidence/observations, and review. Supervisors can link activity entries to existing work packages/tasks, record equipment use and evidence, and jump into Workforce or Procurement with the report's project/Site/date carried into deployment/attendance and material-request forms. Existing material-consumption and observation forms remain connected to draft reports. PMs can inspect field evidence, accept a report, or return it for correction. Workflow steps/forms stack at narrow viewport widths; actions retain the existing API permission checks.

**EVO-2-06 verification (2026-12-11):** Frontend `npm run lint` completed with the same 9 existing `react(set-state-in-effect)` warnings in unrelated components; no new warning is reported for the changed workflow files. `npm run build` (`tsc -b` and Vite) passed. `git diff --check` passed. Playwright E2E was attempted; all 10 cases failed before app interaction because Chromium could not reach `http://localhost:5173/` (`net::ERR_NETWORK_ACCESS_DENIED`). Therefore browser/mobile viewport and live API flow verification remain outstanding; no UI pass is claimed.

**EVO-2-07 verification coverage (2026-12-11):** Added API cases rejecting negative equipment-use hours, rejecting custody at a Site owned by another project, and verifying Site/status-filtered custody results. Strengthened report-review, equipment-use, material-consumption, and equipment-return audit assertions to verify the actor and recorded changed fields. Existing tests cover report submit/return/resubmit/accept transitions, material-request submit/review/return, received-delivery immutability and quantity ceilings, positive consumption quantities and allocation limits, plus Site/project boundaries for reports, workforce, stock, requests, deliveries, and consumption.

**EVO-2-07 verification result (2026-12-11):** `manage.py test tests.test_site_reports tests.test_project_management tests.test_procurement_traceability tests.test_material_requests tests.test_inventory_stock tests.test_delivery_workflow` passed (107 tests). After strengthening final audit-actor assertions, the six focused report, equipment, custody, and material-consumption tests also passed. Django system check and migration drift check passed; `git diff --check` passed. Tests used the local isolated SQLite test DB; Docker/PostgreSQL verification remains outstanding.

### EVO-3 — Progress semantics and verification

- [ ] EVO-3-01 Document current task, contractor, milestone, and project rollup formulas
- [ ] EVO-3-02 Confirm measurable scope/evidence and any approved weighting policy
- [ ] EVO-3-03 Implement claimed/reported/reviewed/verified distinctions if baseline requires changes
- [ ] EVO-3-04 Label physical, schedule, and financial metrics separately
- [ ] EVO-3-05 Test evidence, review authority, recalculation, and audit history

### EVO-4 — Investor relationship/access boundary

- [ ] EVO-4-01 Confirm relationship types, scope, account ownership, and administration responsibility with BSK
- [ ] EVO-4-02 Design and implement multiple relationship records scoped to development/project
- [ ] EVO-4-03 Add investor-only backend authorization and default-deny internal records
- [ ] EVO-4-04 Enforce scope on APIs, querysets, individual records, dashboards, reports, exports, and downloads
- [ ] EVO-4-05 Add investor area in existing React application
- [ ] EVO-4-06 Test unrelated relationship/investor isolation and immediate revocation

### EVO-5 — Approved disclosure experience

- [ ] EVO-5-01 Confirm disclosure audiences, approval authority, correction/withdrawal, retention, and financial policy
- [ ] EVO-5-02 Implement update draft/review/approve/publish/withdraw lifecycle and audit history
- [ ] EVO-5-03 Expose approved milestones and verified progress only
- [ ] EVO-5-04 Add relationship-scoped documents and secure file delivery
- [ ] EVO-5-05 Add approved announcements and investor dashboard
- [ ] EVO-5-06 Test pending/rejected/withdrawn states, exports, files, revision history, and audience boundaries

### EVO-6 — Acceptance and release readiness

- [ ] EVO-6-01 Verify development oversight, planning, site execution, resource traceability, and PM review scenarios
- [ ] EVO-6-02 Verify development-level and project-specific investor scenarios
- [ ] EVO-6-03 Verify API/object/export/file isolation and relationship revocation
- [ ] EVO-6-04 Verify responsive field and investor UI states
- [ ] EVO-6-05 Run full backend/frontend, migration, security, and diff checks; record evidence
- [ ] EVO-6-06 Reconcile with original P7-11/P7-12/P7-13 and record deployment/owner sign-off separately

## 5. Business decisions and blockers

| ID | Decision | Needed by | Status | Notes |
|---|---|---|---|---|
| D-01 | Real site/work-area names, boundaries, and initial project mapping | EVO-1 | Open | Do not present demo names or inferred locations as actual BSK sites. |
| D-02 | Who creates sites and assigns supervisors; assignment multiplicity | EVO-1/EVO-2 | Open | Support one person carrying combined responsibilities where appropriate. |
| D-03 | Attendance minimums, clocking method, correction/approval rules | EVO-2 | Open | Baseline existing implementation first. |
| D-04 | Contractor-worker association and equipment custody/return requirements | EVO-2 | Open | Baseline issue/return lifecycle is implemented; confirm detailed contractor-worker association and equipment identification requirements before adding policy or an asset register. |
| D-05 | Progress evidence, verification roles, and approved weighting | EVO-3 | Open | Do not invent percentage methodology. |
| D-06 | Investor/partner types, legal meaning, relationship scope and access owner | EVO-4 | Open | Follow actual agreements and BSK terminology. |
| D-07 | Update approvers, intended audiences, correction/withdrawal and retention | EVO-5 | Open | No investor publication until resolved. |
| D-08 | Whether any financial information may be disclosed and metric definitions | EVO-5 | Open | No implied investor financial entitlement. |

## 6. Verification evidence log

| Date | Scope | Evidence | Result |
|---|---|---|---|
| 2026-12-10 | Documentation/source assessment | Inspected architecture, plan, tracker, evolution prompt/conversation, backend model inventory, frontend screen inventory, and investor/site references | Confirms MVP domains exist; confirms absence of Site class and investor implementation; detailed assessment in `EVO-Assessment.md`. No code changed. |
| 2026-12-11 | EVO-0-01 checkout baseline | `git status --short --branch`; `git diff --stat`; `git diff --cached --stat`; inspected diff for `EVO-Master-Tracker.md` | Branch `main` tracks `origin/main`; no tracked or staged changes reported. Untracked files: `EVO-Assessment.md`, `EVO-Implementation-plan.md`, `EVO-Master-Tracker.md`, `MASTER-EVOLUTION-Convo.md`, `MASTER-EVOLUTION-PROMPT.md`, `Project-Brief.md`. No edits were present in the EVO tracker at inspection time; existing untracked files preserved. |
| 2026-12-11 | EVO-0-02 route/permission/frontend map | Inspected root and app URL routers, project/site/workforce permission and queryset implementations, reporting/export routes, document/site attachment download handlers, and frontend route/API call sites | Map recorded above. Main operational authorization is project-scoped; worker directory is organization-scoped; file downloads and internal exports are explicit future site/investor enforcement points. No endpoint scenarios executed in this task. |
| 2026-12-11 | EVO-0-03 progress/evidence semantics | Inspected task progress helper/model/serializer, project progress endpoint, management report aggregation, Overview calculations, contractor progress model and review actions, site report attachments/activities, and relevant UI | Existing rollups are unweighted averages of editable task percentages; contractor claims are approved/returned but carry no evidence relation and do not feed project rollups; no task verification state exists. Full findings and limits recorded above. No code or formula changed. |
| 2026-12-11 | EVO-0-04 attendance/equipment lifecycle | Inspected Worker, WorkforceDeployment, AttendanceRecord, EquipmentUsage, material movement/allocation models, serializers, and relevant tests | Attendance is supervisor-entered with time/hour validation but no correction history; equipment is a usage log without custody/return; material return workflow not explicit. Findings recorded above. |
| 2026-12-11 | EVO-0-05 local baseline | Backend checks and migration drift; focused Django tests; frontend lint/build | Checks and migration drift passed. Five focused Django modules ran with 157 tests completing without reported failure plus one invalid reporting label import error; corrected reporting label `apps.reporting.tests` passed 9 tests. Frontend build passed; lint had 9 warnings. Docker wrapper unavailable because Docker engine was not running. Exact limits recorded above. |
| 2026-12-11 | EVO-0-06 additive Site migration recommendation | Reviewed current project-scoped records and absence of verified site mapping | Recommend nullable additive site links; no synthetic site or inferred backfill; preserve legacy records and defer required-site validation until explicit site setup. |
| 2026-12-11 | EVO-0-07 BSK decision register | Reviewed D-01–D-08 and their phase dependencies | Site, attendance, workforce, equipment, progress, investor relationship, approval/audience, retention, and financial disclosure decisions remain open; no policy invented. |
| 2026-12-11 | EVO-1-01 Site schema contract | Defined project ownership, fields, constraints, status lifecycle, reference validation, and legacy compatibility | Design task complete; actual site names and assignment policy remain unconfirmed. No application code changed. |
| 2026-12-11 | EVO-1-02 Site model and additive migration | Added `Site` model, admin registration, and `projects.0008_site` create-table migration | Django check and migration drift passed; 42 project/migration rollback tests passed on isolated local test DB. No existing records backfilled; local dev DB untouched. Docker/PostgreSQL verification remains outstanding. |
| 2026-12-11 | EVO-1-03 Site API and permissions | Added `/api/projects/sites/`, serializer validation, scoped querysets/permissions, audit events, and API regression cases | Project management suite passed (44 tests); Django check and migration drift passed; diff check passed. Docker/PostgreSQL test run unavailable. UI selection remains EVO-1-04. |
| 2026-12-11 | EVO-1-04 Project workspace Site UI | Added Site list, active Site selection, create/edit/deactivate/reactivate controls, and empty state in project detail | Frontend lint completed without errors (9 existing warnings); production build passed; diff check passed. Live browser/responsive verification remains for EVO-1-05. |
| 2026-12-11 | EVO-1-05 Site acceptance and continuity | Added multiple-Site/legacy-report continuity test, direct project-scope denial coverage, same-day report-key behavior test; ran migration rollback suite | 74 project/site/migration tests passed. Site migration is additive and data-neutral. Same-day reports remain project-keyed until EVO-2-01; Docker/PostgreSQL and live browser verification remain outstanding. |
| 2026-12-11 | EVO-2-01 Site-scoped reporting and evidence | Added nullable Site FK on reports, legacy/site-aware conditional uniqueness, child-list site filters, cross-project/inactive-site validation, and regression tests | 77 report/project/migration tests passed across full and focused runs. Django check, migration drift, and diff check passed. Project/module authorization unchanged. Docker/PostgreSQL remains outstanding. |
| 2026-12-11 | EVO-2-02 Site-scoped workforce and attendance | Added nullable Site on deployments, inherited Site on attendance, site-aware duplicate rules/filters, report consistency validation, and non-login Worker regression coverage | 109 report/workforce/project/migration tests passed. Django checks and migration drift passed. SQLite isolated test DB used; Docker/PostgreSQL remains outstanding. |
| 2026-12-11 | EVO-2-03 Site-scoped material flow | Connected Site through material requests, delivery intent/receiving location, allocations, and consumption; added stock location Site mapping, filters, validation, and traceability tests | 58 material/report/migration tests passed. Django checks and migration drift passed. SQLite isolated test DB used; Docker/PostgreSQL remains outstanding. Dedicated returns remain undefined; current adjustments remain Site-traceable. |
| 2026-12-11 | EVO-2-04 Equipment issue/return custody | Added audited issue and return records/actions, Worker or user recipient validation, Site filtering, and open-identifier protection | 80 site/project/migration tests passed. Django checks and migration drift passed. SQLite isolated test DB used; Docker/PostgreSQL remains outstanding. D-04 details remain open. |
| 2026-12-11 | EVO-2-05 Daily report field-record links | Added read-only counts and API references for linked activities, workforce deployments, attendance, equipment use, material consumption, and observations | Site-report suite passed (35 tests); Django check, migration drift, and diff check passed. SQLite isolated test DB used; Docker/PostgreSQL and live UI verification remain outstanding. |
| 2026-12-11 | EVO-2-06 Supervisor-to-PM workflow UI | Connected Site assignment, task-linked work entries, workforce and procurement context, resource-use entry, evidence, observations, submission, and PM accept/return actions | Frontend lint completed with 9 existing warnings; production build and diff check passed. Playwright E2E could not reach localhost (`net::ERR_NETWORK_ACCESS_DENIED`), so live browser/mobile verification remains outstanding. |
| 2026-12-11 | EVO-2-07 Field operations transition and boundary tests | Added negative equipment-hours and foreign-Site custody API checks; asserted custody Site filtering and audit actor/changed fields; retained broader report/material/delivery transition and quantity coverage | 107 site/project/procurement/material/inventory/delivery tests passed. Django check, migration drift, and diff check passed. Local isolated SQLite DB used; Docker/PostgreSQL remains outstanding. |

## 7. Risks and controls

| Risk | Control | Status |
|---|---|---|
| Investor receives internal or another investor's data | Separate relationship authorization; API/queryset/object/export/file tests; default deny | Open |
| Migration assigns false real-world site data | Additive migration; explicit legacy/unassigned treatment; BSK mapping required | Open |
| Progress claim appears as verified construction progress | Audit formulas; separate states and metrics; require authorized verification | Open |
| Operational changes break already integrated workflows | Baseline tests; compatibility-first migrations; end-to-end role regression | Open |
| Unconfirmed investment/legal terms become encoded | Require BSK decision before entitlement/disclosure implementation | Open |
| Offline expectations exceed implementation | Keep deferred and accurately labeled until tested | Controlled |

## 8. Completion record

EVO-0 is complete as an assessment/design checkpoint on 2026-12-11; EVO-0-01 through EVO-0-07 are checked off. EVO-1-01 through EVO-1-05 and EVO-2-01 through EVO-2-07 are complete. Site model/API/admin/UI, Site-aware reports/evidence, workforce deployments/attendance, material request-to-consumption traceability, equipment issue/return custody, daily report links, the supervisor-to-PM UI sequence, and field operations transition/quantity/audit/boundary tests are in place; existing records were preserved without inferred Site backfills. EVO-2-07's connected backend suite passed 107 tests; Django check and migration drift passed. Docker/PostgreSQL and live responsive browser verification remain outstanding. D-04 stays open for asset identity and contractor-worker requirements; identifiers are optional, and no asset register was introduced.
