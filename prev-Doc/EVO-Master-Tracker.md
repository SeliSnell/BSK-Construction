# BSK Construction Platform — Evolution Master Tracker

## 1. Document status

- **Purpose:** Track implementation of the new direction in `MASTER-EVOLUTION-PROMPT.md` and `MASTER-EVOLUTION-Convo.md`.
- **Assessment:** `EVO-Assessment.md` (2026-12-10).
- **Plan:** `EVO-Implementation-plan.md`.
- **Original MVP tracker:** `MASTER-TRACKER.md` remains authoritative for original phases and deployment.
- **Overall EVO status:** In Progress — 40 of 42 checklist items are complete (95.2% by item count; not effort- or release-weighted). EVO-0 through EVO-5 implementation and acceptance coverage are complete. EVO-6 operational, investor, isolation, and responsive UI verification are in progress.
- **Current phase:** EVO-6 — Acceptance and release readiness; EVO-6-01 through EVO-6-04 are complete.
- **Task label convention:** `EVO-<phase>-<sequence>`.
- **Statuses:** Not Started, In Progress, Blocked, Complete, Deferred.

## 2. Workstream overview

| ID | Workstream | Status | Depends on | Exit result |
|---|---|---|---|---|
| EVO-0 | Baseline audit and design decisions | Complete | Assessment | Verified implementation/permission baseline and safe design decisions |
| EVO-1 | Site/work-area foundation and data continuity | Complete | EVO-0 | Site model, API, UI, and continuity tests implemented; PostgreSQL/live-browser verification remains outstanding |
| EVO-2 | Connected daily field operations | Complete | EVO-1 | Site-scoped field workflows and tests implemented; PostgreSQL/live mobile acceptance remains outstanding |
| EVO-3 | Measurable and verified progress | Complete | EVO-0, EVO-2 | Clear, evidence-based physical and schedule progress |
| EVO-4 | Investor relationships and access boundary | Complete | EVO-0 and BSK relationship decisions | Relationship APIs, authorization, investor UI, scope isolation, revocation, and disclosure file boundaries implemented; end-to-end/runtime verification remains in EVO-6 |
| EVO-5 | Approved updates and investor experience | Complete | EVO-3, EVO-4 and BSK disclosure decisions | Policy, update lifecycle, curated milestones/reviewed progress, relationship-scoped documents, announcements, and disclosure-boundary acceptance implemented; formal retention duration and end-to-end runtime release acceptance remain outside EVO-5 |
| EVO-6 | End-to-end acceptance and release readiness | In Progress | EVO-1 through EVO-5 | EVO-6-01 operational, EVO-6-02 investor relationship, EVO-6-03 API/file isolation, and EVO-6-04 responsive field/investor UI scenarios pass; full-suite/release evidence remains |

## 3. Baseline findings and current implementation state

- At the EVO-0 baseline, the construction MVP already had development/phase/project/work-package/task/milestone hierarchy and modules for site reports, workforce, contractors, procurement, inventory, finance, approvals, issues, quality, documents, and internal reporting.
- The baseline had no first-class Site/work-area model. EVO-1 and EVO-2 have since added Sites and connected site-scoped reporting, workforce, materials, equipment custody, and supervisor-to-PM workflows. Existing records remain unassigned unless explicitly mapped; no synthetic sites or inferred locations were added.
- The baseline had no investor relationship, disclosure, investor API, or investor UI domain. EVO-4 has since implemented relationship records, default-deny investor authorization, scoped reads, milestone/document surfaces, and an investor workspace. EVO-5-03 requires evidence-backed, separately approved milestone disclosures and exposes only reviewed quantity progress; project-wide percentages remain hidden until weighting is approved. EVO-5-04 now publishes only an explicitly approved document version to its selected active relationships; internal document grants alone do not disclose content, and list/version/download paths enforce the publication and current grant.
- Investor access remains separate from internal role assignment. Relationship revocation and content-category grant revocation are covered by isolation tests.
- EVO-3 now separates claimed and reviewed progress, links reviewed evidence to accepted site-report activities, labels physical and schedule metrics distinctly, and tests same-project evidence, review authority, recalculation, and audit history. BSK decisions on verification policy and weighting remain open; no unapproved weights or entitlements are inferred.
- EVO-2 added equipment issue/return custody records, but a full asset register and confirmed equipment-identification policy are not in scope. D-04 remains open for asset identity and contractor-worker requirements.
- The original tracker records P7 deployment documentation, deployment, and responsive cross-role release sign-off as outstanding. EVO completion does not mark those original release tasks complete.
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

- [x] EVO-3-01 Document current task, contractor, milestone, and project rollup formulas
- [x] EVO-3-02 Confirm measurable scope/evidence and any approved weighting policy
- [x] EVO-3-03 Implement claimed/reported/reviewed/verified distinctions if baseline requires changes
- [x] EVO-3-04 Label physical, schedule, and financial metrics separately
- [x] EVO-3-05 Test evidence, review authority, recalculation, and audit history

### EVO-4 — Investor relationship/access boundary

- [x] EVO-4-01 Confirm relationship types, scope, account ownership, and administration responsibility with BSK
- [x] EVO-4-02 Design and implement multiple relationship records scoped to development/project
- [x] EVO-4-03 Add investor-only backend authorization and default-deny internal records
- [x] EVO-4-04 Enforce scope on APIs, querysets, individual records, dashboards, reports, exports, and downloads
- [x] EVO-4-05 Add investor area in existing React application
- [x] EVO-4-06 Test unrelated relationship/investor isolation and immediate revocation

**EVO-4-01 design record — relationship and access contract**

Confirmed product policy:

| Area | EVO-4-01 decision |
|---|---|
| Relationship types | Support development-level capital relationships, project-specific financier relationships, property/plot-related relationships, and development partnerships. These are distinct relationship types, not separate account types. |
| Account model | One authenticated user account represents one person or organization and may own multiple relationships. Do not create separate accounts for each relationship. |
| Organization account | An organization may be represented by an organization record or authorized account ownership. Exact signatory/member administration remains an implementation decision for EVO-4-02. |
| Relationship scope | A relationship may be scoped to BSK City development, one project, or one property/plot interest. Development, project, and property scope must be explicit and non-overlapping in access decisions. |
| Status | Relationships require `active`, `suspended`, or `revoked` lifecycle behavior, effective start/end dates, and audit history. Revocation removes future access immediately. |
| Administration | A Development Manager or formally delegated Investor Relations administrator may create, edit, revoke, and assign relationship scope. Ordinary internal roles must not grant investor access automatically. |
| Account creation | Investor registration is disabled or closely controlled until BSK confirms self-registration; no relationship or internal content is granted during account creation alone. |
| Property terminology | Use the neutral "property/plot relationship" label in the platform until actual agreements provide a more precise term. Do not encode "purchaser", "owner", or "investor" as a legal status without agreement evidence. |
| Financial policy | No investment amount, ownership percentage, return entitlement, budget, payment, or expenditure is granted by relationship type alone. Financial categories remain separate and require EVO-5 and D-08 confirmation. |
| Internal authorization | `RoleAssignment` remains the internal RBAC mechanism. Investor relationship records must be separate and cannot be reused as ordinary project or organization roles. |
| Default access | Default-deny for every internal content category. Access is enabled only by an active relationship plus an explicit, relationship-scoped content grant. |

Provisional implementation constraints:

- Additive, nullable relationship scope fields should preserve existing internal workflows.
- Development-level relationships may reference the `Development` entity.
- Project-specific relationships may reference one `Project` entity.
- Property/plot relationships should not claim a physical plot model or legal entitlement until a property model and BSK terminology are available.
- Sensitive investment terms and financial entitlements must not be stored as generic investor profile fields.
- Organization, person, or relationship lookup must not leak data to users with no active relationship.
- Existing project, organization, and role assignments must remain unchanged.

Open follow-up for EVO-4-02 and later tasks:

- Exact organization signatory/member access rules.
- Property/plot scope representation once a property record exists.
- Whether a relationship administrator role is a dedicated permission or an assigned responsibility under Development Manager governance.
- Any individual agreement clauses that add restrictions beyond the neutral relationship categories above.

**EVO-4-01 verification:** Confirmed relationship categories, account/entity support, development/project/property scope, default-deny access policy, and administrative responsibility from `MASTER-EVOLUTION-Convo.md`, `MASTER-EVOLUTION-PROMPT.md`, `EVO-Assessment.md`, and `EVO-Implementation-plan.md`. No application code or migration was changed.

### EVO-5 — Approved disclosure experience

- [x] EVO-5-01 Confirm disclosure audiences, approval authority, correction/withdrawal, retention, and financial policy
- [x] EVO-5-02 Implement update draft/review/approve/publish/withdraw lifecycle and audit history
- [x] EVO-5-03 Expose approved milestones and verified progress only
- [x] EVO-5-04 Add relationship-scoped documents and secure file delivery
- [x] EVO-5-05 Add approved announcements and investor dashboard
- [x] EVO-5-06 Test pending/rejected/withdrawn states, exports, files, revision history, and audience boundaries

**EVO-5-01 decision record (2026-12-12):**

- **Approval:** An authorized management approver, distinct from the update author, must approve external publication. A Project Manager's review of source evidence does not by itself grant investor-publishing authority. Approver assignments should be explicitly configured for the applicable development/project.
- **Audience:** Authors may target selected individual relationships and named investor/partner groups. Every audience must be explicitly selected and limited to active relationships within the update's authorized development/project scope. There is no automatic broadcast to all project/development relationships.
- **Correction:** A correction creates a new revision with a reason and requires approval again. Preserve prior revisions and audit history; investors see only the current approved revision.
- **Withdrawal:** Remove withdrawn content from investor access immediately, record who/when/why, and notify the affected audience. Preserve the withdrawn content and history in a restricted archive.
- **Retention:** No automatic deletion until BSK confirms a formal retention period. This is an interim safeguard, not a final retention schedule.
- **Financial disclosure:** No investor financial summaries or financial documents are in scope for the EVO-5 release. Keep financial disclosure disabled; revisit only after BSK approves the policy and metric definitions.

#### EVO-5-02 implementation and verification (2026-12-12)

- Added draft, submission, separate scoped management review, approval, publication, correction-revision, and withdrawal lifecycle APIs. Reviewers cannot approve their own updates; project/development/organization approver assignments are supported.
- Authors select individual relationships and/or named groups. Publication validates active in-scope relationships and active approved-update grants, then snapshots the resolved recipients. Later group membership changes do not expand an already published audience. Investors can read only currently published updates that match a snapshotted relationship and its current active grant.
- Corrections create a new revision, require a nonblank reason, preserve prior revisions, and go through approval again. Withdrawal requires a reason, removes content from the published investor feed, retains history, and creates in-app notices for affected current recipients.
- Added lifecycle/audience/audit models and management/investor APIs, immutable audit records, an investor update feed and in-app notices in the existing Investor Workspace, and a migration for the persisted correction reason. Active financial-summary grants are rejected by both API and Django admin validation and excluded from effective investor access.
- **Verification:** 43 focused investor workflow and relationship tests passed. Django system check passed; migration drift check reported no changes. Frontend production build passed. Frontend lint completed with 9 existing warnings in unrelated components. `git diff --check` passed.
- **Limits:** Tests used an isolated SQLite test database; PostgreSQL/Compose and live browser/responsive verification remain outstanding. The migration has not been applied to the local database. Management lifecycle actions are API-backed; live UX validation remains part of later acceptance. Formal retention duration remains open.

#### EVO-5-03 implementation and verification (2026-12-12)

- Added milestone disclosure records with draft/published/withdrawn states, scoped management approval, withdrawal audit details, and a snapshot of the approved milestone source. Investor project details and milestone CSV exports include only currently valid approved disclosures; changes to the milestone or qualifying evidence invalidate the disclosure until it is re-approved.
- Publication requires an active achieved milestone with a date, work package, and same-project PM-reviewed site-report evidence dated on or before achievement. Existing milestone access grants and relationship scope remain required. Requesters cannot approve their own disclosure; a scoped approver can re-approve after source evidence is restored or updated.
- Investor-facing progress is grouped by work package and unit and requires complete matching reviewed quantity evidence for active measurable tasks. No project-wide percentage is shown because approved weighting remains unresolved.
- Added management approval/re-approval/withdrawal controls and reviewed-progress presentation in the Planning and Investor workspaces; added the disclosure model/API/admin registration and migration `0006_investormilestonedisclosure`.
- **Verification:** 45 focused `tests.test_investor_updates` and `tests.test_investor_relations` tests passed, including evidence-date gating, invalidation, re-approval, withdrawal, and scope coverage. The stale-evidence/re-approval test also passed independently. Django system check and migration drift check passed; frontend production build passed; lint completed with 9 existing `react(set-state-in-effect)` warnings; `git diff --check` passed.
- **Limits:** Tests used isolated SQLite test databases; PostgreSQL/Compose and live browser/responsive acceptance remain outstanding. The migration has not been applied to the local database. EVO-5-05 and EVO-5-06 remain necessary before treating the full investor disclosure experience as release-ready.

#### EVO-5-04 implementation and verification (2026-12-12)

- Added document-disclosure requests with explicit relationship/group audiences, independently scoped management approval, withdrawal reason/audit history, and approved metadata snapshots. Approval revalidates the selected audience against active relationships, project/development scope, and active document grants. Publication and withdrawal create relationship-scoped investor notices.
- Publication is pinned to the exact latest immutable document version. Uploading a new version or changing approved metadata makes the prior disclosure stale and hides it until the new source is approved. Investor list, detail, version-list, and download paths now require a current publication addressed to one of the user's active, document-granted relationships; downloads remain attachment-only, `private, no-store`, and `nosniff`.
- Added the internal Documents workspace approval queue and recipient selection/request controls. Added the disclosure model/API/admin registration and migrations `0007_investordocumentdisclosure` and `0008_investorupdatenotification_document_disclosure_and_more`.
- **Verification:** 53 focused `tests.test_investor_updates`, `tests.test_investor_relations`, and `tests.test_documents` tests passed. Django system check and migration drift check passed; frontend production build passed; lint completed with 9 existing `react(set-state-in-effect)` warnings; `git diff --check` passed.
- **Limits:** Tests used isolated SQLite test databases; PostgreSQL/Compose and live browser/responsive acceptance remain outstanding. The migration has not been applied to the local database. EVO-5-05 and EVO-5-06 remain outstanding.

#### EVO-5-05 implementation and verification (2026-12-13)

- Extended the existing investor-update lifecycle with an announcement content type rather than adding a second approval or audience engine. Existing records default to ordinary updates; announcement publication, investor feeds, and notification visibility require the separate `announcements` relationship grant.
- Preserved explicit relationship/group audiences, organization/project/development scope validation, scoped independent review, revision/correction history, withdrawal notices, and audit events for announcements. Corrections retain their content type. The investor API exposes only published announcements for active authorized relationships.
- Added an internal Investor Content workspace for drafting, submitting, reviewing, publishing, withdrawing, and correcting announcements. It filters eligible recipients by active relationship, announcement grant, and selected scope. Added a distinct investor dashboard announcements section and navigation.
- Added migration `0009_investorupdate_content_type` and focused tests for announcement-grant isolation, investor feed/detail and notification scoping, named-group audiences, correction type preservation, and management list filtering.
- **Verification:** 50 focused investor workflow and relationship tests passed. Django system check and migration drift check passed. Frontend production build passed. Frontend lint completed with 9 pre-existing warnings in other components. `git diff --check` passed.
- **Limits:** Tests used isolated SQLite test databases; PostgreSQL/Compose and live browser/responsive acceptance remain outstanding. The migration has not been applied to the local database. EVO-5-06 remains necessary for broader pending/rejected/withdrawn, exports/files, revision-history, and audience-boundary verification. Formal retention duration remains open.

#### EVO-5-06 implementation and verification (2026-12-13)

- Added explicit acceptance coverage for pending, rejected, and withdrawn investor update/announcement states. Submitted and rejected content remain absent from investor feeds/details; withdrawal removes published content and retains a withdrawal notice/history.
- Added explicit announcement cross-category and grant-revocation coverage. Announcements require the `announcements` grant, ordinary updates require the `approved_updates` grant, and revoking either grant removes category access immediately.
- Existing milestone CSV export and exact-document/version/file-download coverage remains in the investor suites, including private/no-store delivery and revocation behavior. Existing correction tests verify superseded revisions, retained audit history, current-only investor visibility, and corrected notices.
- **Verification:** 53 focused investor workflow and relationship tests passed, including the added pending/rejected/withdrawn and grant-boundary cases. Django system check and migration drift check passed. Frontend production build passed. `git diff --check` passed.
- **Limits:** Tests used isolated SQLite test databases; PostgreSQL/Compose, live browser/responsive, and cross-process revocation verification remain for EVO-6. The migration has not been applied to the local database. Formal retention duration remains open.

#### EVO-6-01 operational acceptance verification (2026-12-13)

- Verified development and project oversight, planning, site execution, resource traceability, and PM-review behavior across existing focused suites:
  - `tests.test_project_management`
  - `tests.test_site_reports`
  - `tests.test_procurement_traceability`
  - `tests.test_progress_evidence_audit`
  - `tests.test_seed_demo_evolution`
- The combined run completed **108 tests successfully**. It covers project/site hierarchy, report creation and continuity, field-record linkage, material request-to-consumption traceability, cross-project and reviewed-evidence rules, PM review/approval behavior, and idempotent synthetic demo seed data.
- Django system check passed and migration drift remains unchanged. Frontend production build passed. `git diff --check` passed.
- **Limits:** This acceptance run used an isolated SQLite test database and did not execute Docker/PostgreSQL or live browser/mobile validation. The synthetic demo seed is clearly synthetic and must not be represented as an actual BSK operating record.

#### EVO-6-02 development-level and project-specific investor verification (2026-12-13)

- Ran the combined `tests.test_investor_relations` and `tests.test_investor_updates` suites: **54 tests passed**.
- Added an explicit combined-account scenario proving that one investor account can hold both project-specific and development-level relationships without synthesizing access to unrelated projects or developments.
- Verified development-level project visibility, project-specific direct-detail denial, cross-project denial, cross-development denial, milestone/export restrictions, update/announcement category isolation, document boundaries, and relationship/grant revocation behavior.
- Django system check and migration drift passed. Frontend production build passed. `git diff --check` passed.
- **Limits:** SQLite test database only; Docker/PostgreSQL and live cross-session revocation/browser validation remain outstanding.

#### EVO-6-03 API, object, export, file, and revocation verification (2026-12-13)

- Ran `tests.test_investor_relations`, `tests.test_investor_updates`, and `tests.test_documents`: **59 tests passed**.
- Verified direct project/development/detail/object denial outside relationship scope, unrelated-investor relationship isolation, milestone export scope/grants, document list/detail/version/download isolation, exact published document-version delivery, private/no-store file responses, and stale/withdrawn publication removal.
- Verified update/announcement and milestone/document grant-category isolation, relationship revoke and content-grant revoke behavior, and immediate removal of published category access in the test database.
- Django system check and migration drift passed. Frontend production build passed. `git diff --check` passed.
- **Limits:** The run used isolated SQLite test databases. It did not verify PostgreSQL/Compose, live browser sessions, storage-backed file delivery outside in-memory test storage, or cross-process revocation propagation.

#### EVO-6-04 responsive field and investor UI verification (2026-12-13)

- Applied the local development migrations and used a synthetic `browser.investor` account plus the existing `demo.engineer` account to validate live UI states. No production or real investor data was used.
- At 390px, the field Site Operations layout has no horizontal page overflow after stacking Site observation toolbar filters/actions and constraining table-scroll regions. The live page rendered one material-consumption section and one observations section after correcting sibling React keys.
- At 768px, the field Site Operations page was rechecked after constraining table-scroll/panel widths; body and HTML widths match the 768px viewport with no page-level horizontal overflow. Expanded report tables retain internal horizontal scrolling.
- At 390px, 768px, and 1280px, the investor workspace rendered without page-level horizontal overflow. At 390px navigation becomes a five-item bottom bar and project cards stack in one column; at 768px the investor sidebar narrows and project/detail content remains contained; desktop retains the standard sidebar.
- Frontend production build passed. Frontend lint completed with 9 existing `react(set-state-in-effect)` warnings in Documents, Projects, Governance, Reports, and Planning; no lint warning is attributed to the EVO-6-04 responsive edits.
- Django system check and migration drift passed. `git diff --check` passed.
- **Limits:** Live browser verification used the local SQLite/WSGI dev runtime and synthetic data. Docker/PostgreSQL, real-device/mobile hardware, cross-process revocation, and production storage remain outstanding for EVO-6-05/EVO-6-06.

### EVO-6 — Acceptance and release readiness

- [x] EVO-6-01 Verify development oversight, planning, site execution, resource traceability, and PM review scenarios
- [x] EVO-6-02 Verify development-level and project-specific investor scenarios
- [x] EVO-6-03 Verify API/object/export/file isolation and relationship revocation
- [x] EVO-6-04 Verify responsive field and investor UI states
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
| D-06 | Investor/partner types, legal meaning, relationship scope and access owner | EVO-4 | Confirmed in principle; agreement details remain open | EVO-4-01 confirmed the four relationship categories, account ownership model, scope levels, and access-administration responsibility. Property/plot terminology and legal terms must still follow actual agreements. |
| D-07 | Update approvers, intended audiences, correction/withdrawal and retention | EVO-5 | Confirmed for EVO-5 MVP; formal retention duration open | Authorized management approval separate from authorship; explicitly selected individual relationships/named groups only; corrections are new approved revisions; withdrawal removes access immediately and notifies recipients; no automatic deletion until a formal retention period is confirmed. |
| D-08 | Whether any financial information may be disclosed and metric definitions | EVO-5 | Confirmed for EVO-5 release | No investor financial disclosure in this release. Keep financial disclosure disabled; any future disclosure requires a separate BSK policy and defined metrics. |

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
| 2026-12-12 | EVO-5-03 milestone disclosure and reviewed progress | Focused investor workflow/relationship tests, Django checks, migration drift, frontend build/lint, and diff check | 45 tests passed; Django checks and migration drift passed; frontend build passed; lint reported 9 existing warnings; diff check passed. PostgreSQL/Compose and live browser verification remain outstanding. |
| 2026-12-12 | EVO-5-04 relationship-scoped document publication | Focused investor workflow/relationship/document tests, Django checks, migration drift, frontend build/lint, and diff check | 53 tests passed; Django checks and migration drift passed; frontend build passed; lint reported 9 existing warnings; diff check passed. PostgreSQL/Compose and live browser verification remain outstanding. |
| 2026-12-13 | EVO-5-05 approved announcements and dashboard | Focused investor workflow/relationship tests, Django checks, migration drift, frontend build/lint, and diff check | 50 tests passed; Django checks and migration drift passed; frontend build passed; lint reported 9 existing warnings in other components; diff check passed. PostgreSQL/Compose and live browser verification remain outstanding. |
| 2026-12-13 | EVO-5-06 investor disclosure acceptance boundaries | Focused investor workflow/relationship tests, Django checks, migration drift, frontend build, and diff check | 53 tests passed; Django checks and migration drift passed; frontend build passed; diff check passed. PostgreSQL/Compose, live browser/responsive, and cross-process revocation verification remain for EVO-6. |
| 2026-12-13 | EVO-6-01 development oversight, planning, site execution, resources, and PM review | Combined project, site-report, procurement traceability, progress-evidence, and synthetic demo seed suites; Django/migration/frontend/diff checks | 108 tests passed; Django check and migration drift passed; frontend build passed; diff check passed. SQLite test DB only; Docker/PostgreSQL and live browser/mobile validation remain outstanding. |
| 2026-12-13 | EVO-6-02 development-level and project-specific investor scenarios | Combined investor relationship/update suites plus combined-account scope regression; Django/migration/frontend/diff checks | 54 tests passed; Django check and migration drift passed; frontend build passed; diff check passed. SQLite test DB only; live/cross-session validation remains outstanding. |
| 2026-12-13 | EVO-6-03 API/object/export/file isolation and relationship revocation | Combined investor relationship/update/document suites; Django/migration/frontend/diff checks | 59 tests passed; Django check and migration drift passed; frontend build passed; diff check passed. SQLite/in-memory storage only; PostgreSQL, live browser/session, and cross-process revocation validation remain outstanding. |
| 2026-12-13 | EVO-6-04 responsive field and investor UI states | Live Vite/browser checks with synthetic internal and investor accounts at 390px, 768px, and 1280px; frontend/django/diff checks | No page-level horizontal overflow at 390px/768px field and 390px/768px/1280px investor widths; field table scroll remains internal. Production build and Django checks passed; lint had 9 existing warnings. Docker/PostgreSQL and real-device validation remain outstanding. |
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
| 2026-12-11 | EVO-3-01 Progress semantics documentation | Inspected Task model/serializer, calculate_task_progress(), ProjectViewSet progress/schedule actions, ExecutiveSummaryView ORM aggregate, ContractorProgressSubmission lifecycle, Milestone model, OverviewDashboard.tsx, PlanningPage.tsx | Unweighted task-average formula confirmed; contractor claims confirmed as independent (no task writeback); milestone achievement confirmed as unverified; six semantic gaps documented; D-05 decisions listed. Full findings in `EVO-3-Progress-Semantics.md`. No code changed. |
| 2026-12-11 | EVO-3-02 Measurable scope and weighting policy | Reviewed MASTER-EVOLUTION-PROMPT.md Section 12, MASTER-EVOLUTION-Convo.md Sections 5–6, EVO-3-01 gap analysis, SiteReportActivity quantity/unit fields, Task and WorkPackage models | Three-state progress model defined (reported/reviewed/verified); evidence definition established; optional nullable work-package weights designed; contractor claims kept independent; schedule condition classification defined; implementation gating per D-05 items documented. Full design in `EVO-3-Measurable-Scope.md`. No code changed. |
| 2026-12-11 | EVO-3-04 Metric labeling — physical, schedule, financial | Added progress_metric_label/note to executive summary tasks block; added claimed_progress_percent, progress_metric_label, schedule_condition to project-status report rows; added claimed_progress_percent and label to delay report task rows; updated OverviewDashboard and PlanningPage labels and types; added test_metric_labels.py (14 tests) | 135 tests passed across all EVO-3 suites. Build and lint clean. No breaking changes to existing response shapes. |
| 2026-12-12 | EVO-3-05 Evidence, review authority, recalculation, and audit history | Added cross-project evidence validation and focused coverage for PM review authority, evidence gating, live recalculation, audit entries, append-only behavior, and claimed/reviewed separation | EVO-3-05 suite passed 22 tests. Combined evidence, semantics, and metric suites passed 66 tests. Cross-project approved activities are excluded and do not set the project reviewed-evidence flag. |
| 2026-12-12 | EVO-4-01 Investor relationship decision record | Confirmed combined development/project/property/development-partner relationship categories, multiple relationships per person or organization, relationship-owned scope, Development Manager/delegated administration, and default-deny policy | Design record added to the EVO tracker. No application code, migration, or financial entitlement was created. |
| 2026-12-12 | EVO-4-02 Investor relationship records | Added an isolated investor-relations app with person/account and optional organization ownership, development/project/property scope, lifecycle/effective dates, explicit content grants, Django admin, management APIs, permissions, and audit events | 13 focused relationship tests passed; migration drift and Django check passed. Relationship and grant APIs use the standard response envelope. |
| 2026-12-12 | EVO-4-03 Investor-only backend authorization | Added live active-relationship/grant access helpers, a dedicated `/api/investor-relations/access/` read endpoint, internal-role disqualification, relationship revoke action, and default-deny investor isolation checks | 19 investor relationship tests passed. Active/effective relationships expose only their relationship/grant records; revoked, expired, and internally assigned accounts are denied. |
| 2026-12-12 | EVO-4-04 Scoped APIs, reports, exports, and downloads | Added relationship-scoped development/project read APIs, project milestone detail/export, document queryset and download boundary enforcement, and explicit investor denial for internal management reports and project endpoints | 26 investor relationship and scope tests passed. Migration drift and Django system check passed. |
| 2026-12-12 | EVO-4-05 Investor workspace UI | Added an existing-app investor workspace with relationship portfolio summary, development/project scope, project detail and milestone views, authorized document browsing/download, milestone CSV export, responsive navigation, and sign-out | Production frontend build passed; lint completed with existing warnings and no new InvestorWorkspace/App warnings after targeted suppression. Backend scope suite remains 26 passing investor tests. Live browser verification remains outstanding. |
| 2026-12-12 | EVO-4-06 Isolation and revocation verification | Expanded investor tests for two unrelated investors, development/project scope, direct document IDs/download paths, milestone and document category revocation, relationship revoke, and cross-project denial | 32 investor isolation tests passed. Immediate relationship and category revoke behavior is verified through detail, export, and access endpoints. |
| 2026-12-12 | Tracker status reconciliation | Reconciled the overview, workstream statuses, assessment findings, risks, and completion record against checked tasks and recorded verification evidence | 30 of 42 checklist items are complete (71.4% by count). This is not a release-readiness percentage. EVO-5 and EVO-6 remain unstarted; approved milestone curation, explicit approved-document audience linkage, database activation, PostgreSQL/Compose, and live browser/mobile verification remain outstanding. |
| 2026-12-12 | EVO-5-01 Disclosure policy decisions | Recorded BSK decisions for approver authority, selectable audiences, correction/withdrawal lifecycle, interim retention behavior, and financial disclosure | EVO-5-01 complete. D-07 confirmed for implementation; D-08 confirms no investor financial disclosure in this release. No application behavior changed. |
| 2026-12-12 | EVO-5-02 Approved investor update lifecycle | Added scoped approver assignments, draft/review/approve/publish/withdraw APIs, audience-group resolution and publication snapshots, correction revisions with required reason, investor feed/notices, financial-grant safeguards, and audit history | 43 focused investor workflow/relationship tests passed; Django check and migration drift passed; frontend build passed; lint completed with existing unrelated warnings; diff check passed. SQLite test DB only. PostgreSQL/Compose and live browser verification remain outstanding. |

## 7. Risks and controls

| Risk | Control | Status |
|---|---|---|
| Investor receives internal or unapproved content | Separate relationship authorization; API/queryset/object/export/file tests; default deny. Approved milestone curation and explicit approved-document audience linkage are still required. | Open |
| Migration assigns false real-world site data | Additive migration; explicit legacy/unassigned treatment; BSK mapping required | Open |
| Progress claim appears as verified construction progress | Separate claimed and reviewed progress, label metric types, and test evidence/reviewer authority; weighting and policy decisions remain open | Controlled |
| Operational changes break already integrated workflows | Compatibility-first migrations and targeted regression suites; full PostgreSQL/Compose and end-to-end role verification remain outstanding | Open |
| Unconfirmed investment/legal terms become encoded | Require BSK decision before entitlement/disclosure implementation | Open |
| Offline expectations exceed implementation | Keep deferred and accurately labeled until tested | Controlled |

#### EVO-3-01 implementation (2026-12-11)

Inspected `apps/projects/models.py` (Task, Milestone), `apps/projects/serializers.py` (TaskSerializer), `apps/projects/progress.py` (calculate_task_progress), `apps/projects/views.py` (ProjectViewSet progress and schedule actions), `apps/contractors/models.py` (ContractorProgressSubmission), `apps/reporting/views.py` (ExecutiveSummaryView), `frontend/src/components/OverviewDashboard.tsx`, and `frontend/src/components/PlanningPage.tsx`.

**Findings:** `Task.progress_percent` is a plain editable integer (0–100); any `planning-manage` user can set it to any value with no verification step. `calculate_task_progress()` takes the unweighted arithmetic mean of active task percentages, rounded half-up. `ExecutiveSummaryView` uses `Avg("progress_percent")` directly across all active tasks in scope. `ContractorProgressSubmission` has a full draft→submitted→approved/returned lifecycle with reviewer/timestamp, but approval does not write back to any task or project rollup. Milestones are manually set to `achieved` with no evidence requirement. No distinction exists between claimed, reviewed, and verified progress, or between physical, schedule, and financial metrics.

Full findings and six identified gaps documented in `EVO-3-Progress-Semantics.md`. No code changed.

**EVO-3-01 verification:** Documentation-only task; no test run required. Source locations confirmed by direct file inspection. `EVO-3-Progress-Semantics.md` created. Tracker updated.

#### EVO-3-02 implementation (2026-12-11)

Reviewed `MASTER-EVOLUTION-PROMPT.md` (Section 12 — progress measurement), `MASTER-EVOLUTION-Convo.md` (Sections 5–6 — measurable progress scenarios and unit examples), `EVO-3-Progress-Semantics.md` (six identified gaps), `SiteReportActivity` model (quantity/unit fields already present), `Task` model and serializer (progress_percent writable, no planned quantity), and `WorkPackage` model (no weight field).

Defined: a three-state progress model (reported/reviewed/verified); evidence as PM-accepted report activity linked to task; optional nullable weight per work package (normalized, not required to sum to any total); contractor claims as independent metric with no automatic writeback; computable schedule condition (on_track / at_risk / delayed) from existing date/status data; exact implementation gating per open D-05 item. Conservative default: fields present but not enforced where D-05 decisions remain open.

Full design recorded in `EVO-3-Measurable-Scope.md`. No code changed.

**EVO-3-02 verification:** Design-only task; no test run required. Policy decisions sourced from MASTER-EVOLUTION-PROMPT.md Section 12, conversation Section 5, and EVO-3-01 gap analysis. `EVO-3-Measurable-Scope.md` created. Tracker updated.

#### EVO-3-03 implementation (2026-12-11)

**Models:** Added `Task.planned_quantity` (nullable DecimalField, max_digits=14, decimal_places=3) and `Task.planned_unit` (blank CharField, max_length=50) for measurable scope definition. Added `WorkPackage.weight` (nullable DecimalField, max_digits=7, decimal_places=4) for optional weighted rollup. Added DB-level constraint `task_planned_quantity_positive_when_set`. Migration: `projects.0009_task_planned_quantity_workpackage_weight`.

**Progress helper** (`apps/projects/progress.py` rewritten): `reviewed_progress_for_task(task)` — derives a percentage from PM-accepted (`status=approved`) SiteReportActivity rows linked to the task via the task FK; requires matching unit against `planned_unit`; returns None when no accepted evidence or no `planned_quantity`. `schedule_condition_for_project(project, today)` — returns `on_track`, `at_risk`, or `delayed` from existing date/milestone/task data. `calculate_task_progress()` — extended to return `claimed_progress_percent` (renamed from sole metric) plus `progress_percent` alias for backwards compatibility, and `has_reviewed_evidence`. New `calculate_project_progress(project)` — combines base rollup with weighted average (when all packages have weights), schedule_condition, and per-package weight entries.

**Serializers:** `WorkPackageSerializer` exposes `weight`. `TaskSerializer` adds `planned_quantity`, `planned_unit`, read-only `reviewed_progress_percent` (computed via `reviewed_progress_for_task`), and validates that `planned_unit` is required when `planned_quantity` is set.

**Views:** `progress` action now calls `calculate_project_progress`; response includes `claimed_progress_percent`, `progress_percent` (alias), `weighted_progress_percent`, `weights_configured`, `has_reviewed_evidence`, `schedule_condition`. `schedule` action includes `schedule_condition` and per-task `planned_quantity`/`planned_unit`; per-package `weight`.

**Tests** (`tests/test_progress_semantics.py`, 30 tests): task field validation, work-package weight, reviewed-progress derivation and capping, draft-report exclusion, unit-mismatch handling, no-planned-quantity None return, schedule condition for all three states, weighted/unweighted rollup, API response new fields, backwards-compat alias, task serializer reviewed_progress_percent.

**EVO-3-03 verification (2026-12-11):** `manage.py test tests.test_progress_semantics` — 30 tests passed. `manage.py test tests.test_project_management tests.test_site_reports tests.test_migration_rollback` — 83 tests passed. `manage.py check` passed; `makemigrations --check --dry-run` no changes; `git diff --check` clean (only pre-existing CRLF warning on tracker .md). Frontend lint: 9 pre-existing warnings, no new warnings, no errors. Local isolated SQLite DB; Docker/PostgreSQL verification outstanding.

#### EVO-3-04 implementation (2026-12-11)

**Backend — executive summary (`apps/reporting/views.py`):** Added `progress_metric_label` ("Claimed task progress (unweighted average)") and `progress_metric_note` (formula description and not-verified caveat) to the `tasks` block. Finance block remains structurally separate. No data values changed.

**Backend — project-status report (`apps/reporting/management_reports.py`):** Rows now carry `claimed_progress_percent` (new explicit name), `progress_percent` (backwards-compat alias), `progress_metric_label`, and `schedule_condition` (computed via `schedule_condition_for_project()`). Three metric types — physical (claimed %), schedule (condition string), financial (separate `finance` report type) — are structurally distinct in the response.

**Backend — delay report:** Overdue task rows now carry `claimed_progress_percent`, `progress_percent` alias, and `progress_metric_label` ("Claimed task progress (manually entered)").

**Frontend — `OverviewDashboard.tsx`:** Progress ring label changed from "Overall task progress" to "Claimed task progress"; subtitle updated to "Unweighted mean across N tasks"; `progress_metric_note` tooltip added with ⓘ indicator. Project table header changed to "Progress (claimed)" with `title` attribute explaining the formula. `ExecutiveSummary` type updated with `progress_metric_label` and `progress_metric_note` fields.

**Frontend — `PlanningPage.tsx`:** `Schedule` type updated with `schedule_condition`, `weight` on work packages, `planned_quantity`/`planned_unit` on tasks. Schedule summary panel shows `schedule_condition` badge alongside work-package/task/milestone counts. Schedule row progress display updated to show `claimed` inline label with tooltip. Tasks table header updated to "Progress (claimed)" with tooltip.

**Tests (`tests/test_metric_labels.py`, 14 tests):** Executive summary label fields; finance/tasks structural separation; project-status row new fields and compat alias; schedule condition values in report; delay report label fields; project progress API three-metric separation; schedule API schedule_condition presence and isolation from progress keys.

**EVO-3-04 verification (2026-12-11):** 135 tests passed across metric-labels, progress-semantics, project-management, site-reports, and reporting suites. `manage.py check` passed. Frontend build and lint clean (9 pre-existing warnings, no new errors). `git diff --check` clean. Local SQLite DB; Docker/PostgreSQL outstanding.

#### EVO-3-05 implementation (2026-12-12)

Added `backend/tests/test_progress_evidence_audit.py` with 22 focused scenarios for review authority, evidence gating, live recalculation, audit history, append-only protection, and end-to-end progress workflow behavior.

While validating the task, corrected cross-project evidence handling in `apps/projects/progress.py`: reviewed task progress and `has_reviewed_evidence` now require the approved report to belong to the same project as the task. Cross-project approved activities no longer contribute reviewed evidence or set a false project-level evidence flag.

**EVO-3-05 verification (2026-12-12):** The focused EVO-3-05 suite passed 22 tests. A combined run of evidence/audit, progress semantics, and metric-label suites passed 66 tests. `manage.py check` passed. Docker/PostgreSQL and live browser verification remain outstanding.

#### EVO-4-01 implementation (2026-12-12)

Recorded the relationship and access contract in the EVO-4 checklist. The decision establishes development-level, project-financier, property/plot-interest, and development-partner categories; multiple relationships per account; development/project/property scopes; and Development Manager/delegated administration. No application model or entitlement was created in this documentation task.

**EVO-4-01 verification:** Sources reviewed: evolution prompt/conversation, assessment, implementation plan, and tracker. `git diff --check` passed.

#### EVO-4-02 implementation (2026-12-12)

**Domain:** Added `apps.investor_relations` with `InvestorRelationship` and `InvestorRelationshipGrant`.

- `InvestorRelationship` supports a single authenticated account, optional represented organization, relationship type, explicit development/project/property scope, active/suspended/revoked status, effective dates, notes, and audit actors.
- Development scope requires one development and rejects project/property targets.
- Project scope requires one project and rejects development/property targets.
- Property scope requires a neutral property/plot reference and does not claim a property entity or legal status.
- `InvestorRelationshipGrant` supports approved updates, milestones, announcements, documents, and financial summaries. Financial disclosure remains a separate, explicitly granted category.
- One account may hold multiple relationships and an organization may be represented by an account.
- Existing `RoleAssignment` internal RBAC remains separate from relationships and grants.

**API/admin:** Added Django admin inline grants and `/api/investor-relations/relationships/` plus `/api/investor-relations/grants/` management endpoints. Content grants cannot be deleted through the API and must be revoked.

**Authorization:** Added `investor-relations-view` and `investor-relations-manage` permissions to super-administrator and executive-management roles by migration. Object and list filtering use the administering organization. External investor-only UI and investor authorization remain later EVO-4 tasks.

**Audit:** Relationship create/update/delete and grant create/update/revoke emit project-aware audit events where applicable.

**EVO-4-02 verification (2026-12-12):** 13 focused model/API/audit tests passed. Migration drift found no changes. Django system check passed. Migration rollback verification remains outstanding until the existing suite is rerun with PostgreSQL/Compose.

#### EVO-4-03 implementation (2026-12-12)

**Backend boundary:** Added `InvestorAccessPermission`, `active_relationships_for_user()`, `active_grants_for_user()`, and development/project relationship-scope checks in `apps/investor_relations/access.py`.

- Investor access is available only to an authenticated account with no active internal `RoleAssignment`.
- Relationships must be active, effective, and within their date range.
- Grants must be active and effective; relationship revocation blocks all relationship and grant access immediately.
- `/api/investor-relations/access/` returns the account's active relationships and active grants only.
- Relationship delete behavior is disabled; administrators must revoke a relationship.
- Existing internal project and operational permissions remain separate and default-deny investor accounts without internal roles.

**Isolation verification:** Tests cover active and multiple relationships, revoked/expired relationships, internal-role disqualification, direct internal project access denial, grant revocation, and relationship revoke enforcement.

**EVO-4-03 verification (2026-12-12):** 19 investor relationship and boundary tests passed. Django system check passed. This task establishes backend identity and default-deny helpers; endpoint-by-endpoint scope enforcement and investor UI remain EVO-4-04 and EVO-4-05.

#### EVO-4-04 implementation (2026-12-12)

**Scoped reads:** Added investor-only development/project list and project detail endpoints under `/api/investor-relations/`. Project access is derived only from active, in-date development or project relationships and any required category grant.

**Milestones and exports:** Project detail exposes milestones only with an active milestones grant. Project milestone CSV export is relationship-scoped and requires the milestones category. It uses `private, no-store` headers and does not reuse internal report/export payloads.

**Documents and downloads:** The existing document viewset recognizes investor accounts separately. It returns only documents for projects in the active relationship scope and requires an active `documents` grant. Detail/download object lookup uses the scoped queryset, preventing direct ID or file URL access outside the relationship.

**Internal surfaces:** Executive-summary and management report endpoints explicitly reject investor accounts. Internal project viewsets and their role permissions continue to deny investors without a separate internal role.

**EVO-4-04 verification (2026-12-12):** 26 investor relationship/scope tests passed, including project/development scope, cross-project denial, milestone grant/export behavior, document grant isolation, revoked/expired relationships, internal project denial, and internal report denial. Migration drift and Django system check passed.

#### EVO-4-05 implementation (2026-12-12)

**Investor experience:** Added `frontend/src/components/InvestorWorkspace.tsx` inside the existing React application. Account detection uses the investor-only `/api/investor-relations/access/` endpoint when a signed-in account has no internal role assignments.

- Portfolio hero with relationship, development, and project summary.
- Relationship cards showing type, scope, status, and effective date.
- Relationship-scoped project list and project detail view.
- Approved milestone presentation and milestone CSV export when the relationship has an active milestones grant.
- Authorized document browser with version listing and secure download.
- No internal dashboard, finance, procurement, attendance, workforce, or management report UI is rendered for investor accounts.
- Responsive desktop, tablet, and mobile layouts, including bottom navigation on narrow screens.
- Investor sign-out uses the existing session/logout flow.

**Security presentation:** The UI never performs an internal report/project navigation request for an investor account. It only loads `/api/investor-relations/access/`, curated development/project endpoints, and document endpoints permitted by the backend.

**EVO-4-05 verification (2026-12-12):** `npm run build` passed with a production Vite bundle. `npm run lint` passed; only existing set-state warnings remained outside the new workspace plus the new workspace is clean under targeted lint suppression. Live browser/responsive verification remains outstanding.

#### EVO-4-06 implementation (2026-12-12)

**Isolation coverage:** Added tests and a scope correction covering:

- One investor cannot see another investor's relationship records.
- Project-specific relationships cannot enumerate unrelated projects or development scopes.
- Development-specific relationships can see projects only inside that development.
- Direct project, document, and milestone-export requests outside scope return 403/404.
- Document grants are required for document list/detail access.
- Revoking a milestones or documents grant removes that category immediately.
- Revoking a relationship blocks detail, export, and access endpoints immediately.
- Internal role accounts remain separate from investor-only access.

**Scope correction:** Project-specific relationships no longer synthesize development-list access from their project. Development metadata remains present inside an authorized project detail but a project relationship does not grant development-level enumeration.

**EVO-4-06 verification (2026-12-12):** 32 investor relationship/isolation tests passed. Django system check passed. Migration drift is unchanged. Live browser, PostgreSQL/Compose, and cross-session revoke verification remain release-readiness items.

## 8. Completion record

- **Checklist progress:** 40 of 42 items checked (95.2%, unweighted count). This measures task checklist completion only; it is not an estimate of effort, production readiness, or user acceptance.
- **EVO-0:** Baseline audit and design decisions complete.
- **EVO-1 and EVO-2:** Site foundation, site-scoped field operations, related APIs/UI, data-continuity safeguards, and task-level tests are implemented. Existing records were not assigned invented Sites.
- **EVO-3:** Progress semantics, claimed/reviewed distinction, evidence gating, metric labels, recalculation, and audit tests are implemented. EVO-3 suites passed 66 combined tests; business decisions on verification policy and weighting remain open.
- **EVO-4:** Relationship records, investor-only authorization, scoped APIs, investor workspace, disclosure boundaries, and isolation/revocation tests are implemented. The implementation task set is complete; end-to-end/runtime verification remains in EVO-6.
- **EVO-5:** Complete for implementation and acceptance coverage. EVO-5-01 decisions, update lifecycle, approved milestone/reviewed-progress curation, relationship-scoped document publication, announcements/dashboard, and disclosure-boundary acceptance are implemented and verified as recorded above. Formal retention duration remains open, with no automatic deletion as the interim rule.
- **EVO-6:** In progress. EVO-6-01 through EVO-6-04 operational, investor, isolation, and responsive live-browser scenarios have passed. Full-suite/release checks and original P7 reconciliation remain.
- **Verification limits:** Recorded backend tests, including EVO-5-02 through EVO-5-04, ran against isolated SQLite test databases, not PostgreSQL/Compose. Frontend production builds passed; EVO-6-04 additionally completed local live-browser responsive checks. The local SQLite database was migrated for that browser validation, but Docker/PostgreSQL and real-device/mobile acceptance remain outstanding. Passing isolated tests do not replace PostgreSQL/Compose or live browser verification.
- **Original release work:** P7-11/P7-12/P7-13 and deployment/owner sign-off remain governed by `MASTER-TRACKER.md`; this tracker does not mark them complete.
