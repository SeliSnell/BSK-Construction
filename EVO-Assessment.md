# BSK Construction MVP Evolution Assessment

**Assessment date:** 2026-12-10  
**Scope:** Repository and product-level comparison of the existing MVP with `MASTER-EVOLUTION-Convo.md` and `MASTER-EVOLUTION-PROMPT.md`.  
**Implementation status:** Assessment only; no application code changed.

## 1. Executive summary

The repository contains a broad, API-connected construction operations MVP, not a blank foundation. Its current hierarchy is Organization → Development → Development Phase → Project → Work Package → Task, with milestones. Project planning, reports, workforce, contractors, procurement, stock, finance, approvals, issues, quality, documents, and management reporting already have backend and frontend implementations. The tracker records the frontend integration phases as complete and P7 stabilization/deployment as in progress.

The evolution direction adds two main needs: (1) make field operations explicitly site/work-area scoped and connected as one daily execution workflow, while retaining the ability for a small team member to carry several responsibilities; and (2) add a separate, permission-isolated investor/development-partner experience based on scoped relationships and approved disclosure. The current implementation has no distinct Site model and no investor relationship, disclosure, or investor UI/API domain.

The next work should be an incremental evolution and validation of these seams, not a rewrite. Start with a code-backed audit and acceptance baseline; then introduce a site/work-area concept in a backwards-compatible way, connect the operational records to it, and validate the full field workflow. Implement investor access only after relationship and disclosure rules have been designed and tested. Business/legal terms, investor entitlements, and disclosure rights remain decisions for BSK, not assumptions to encode.

## 2. Evidence reviewed

- `bsk.prompt.md`, `architecture.md`, `implementation-plan.md`, `MASTER-TRACKER.md`.
- `MASTER-EVOLUTION-Convo.md` and `MASTER-EVOLUTION-PROMPT.md`.
- Backend models, endpoints, serializers, permission/queryset patterns, migrations, tests, and demo seed command across `backend/apps/`.
- Frontend route/navigation composition and module screens under `frontend/src/`.
- Tracker completion evidence and P7 acceptance status.

This is a source-code/document assessment. It does not claim a fresh live deployment walkthrough or prove that every documented workflow currently succeeds in a running environment. The existing tracker contains prior manual and automated verification evidence; the EVO implementation plan requires re-running relevant checks against the current checkout as part of its baseline.

## 3. Existing capability assessment

| Area | Existing implementation | Assessment against evolution direction |
|---|---|---|
| Development/project hierarchy | `Development`, `DevelopmentPhase`, `Project`, configurable `ProjectCategory`; project manager, dates, budget, status, priority; development and project APIs/UI | Strong base. Project belongs to a phase and has a text location. No first-class physical site/work-area relationship. |
| Planning and progress | `WorkPackage`, `Task`, `TaskDependency`, `Milestone`, team and contractor assignment; planning screens; progress helpers and reports | Strong planning base. Task has a directly editable `progress_percent`; contractor submissions carry a claimed percentage. The evolution prompt calls for measurable scope, evidence, verification, and careful separation of physical/schedule/financial progress. Existing semantics need audit and refinement, not blanket replacement. |
| Site operations | Project-scoped `SiteReport`, report activities linked optionally to task/work package, attachments, observations, review transitions; site operations screen | Reporting/review capability exists. Report uniqueness is by project/type/date, so multiple sites on the same project cannot have distinct same-day reports. No Site FK on reports or observations. |
| Workforce and attendance | Organization-scoped `Worker` separate from login users; deployments support worker or system user; attendance tied to deployment and optionally report; workforce UI | Good small-team foundation and non-account worker support. Site association is implicit/project-level. Audit the detailed clock-in/clock-out semantics and whether attendance currently models timestamps, hours, corrections, and contractor employer attribution before specifying changes. |
| Contractors | Contractor and project assignment records, contracts, progress submissions, approve/return flow, contractor-scoped project permissions/UI | Useful existing workflow. Test its interaction with site assignments and workers employed by a contractor. Do not broaden access from project assignment alone where narrower site/work-package scope is needed. |
| Procurement and inventory | Material requests, purchase requests/orders, deliveries/goods receipt, stock locations/balances/movements, allocation, site material consumption; APIs and UI | Strong traceability base with a demonstrated request-to-consumption workflow. Evolution should add site/work-area links and verify direct-to-site deliveries, returns/adjustments, equipment issue/return, and attribution where not currently covered. |
| Equipment | Project-scoped equipment usage records and permission grants | Records use is present, but the repository inventory shows no dedicated equipment register/asset lifecycle model. Confirm whether that is adequate for BSK's initial tool/equipment issue and return scenario before designing a register. |
| Finance and approvals | Budgets/revisions, expenses, payment requests, configurable approval steps/history, summaries and audit; Finance/Approvals screens | Solid internal base. Keep internal finance data out of investor surfaces by default; any disclosed financial summary needs explicit relationship-level authorization and approval policy. |
| Issues, quality, documents | Issues/risks, site observations, inspections/corrective actions, project-scoped versioned documents and secure file paths | Good governance base. Documents are project/work-package/task scoped, not relationship/audience scoped; investor-safe document disclosure requires an explicit grant/link and file-level authorization. |
| Reporting and dashboards | Management reports, filters, exports, role-specific permission checks, synthetic-data labels; Overview and Reports screens | Internal reporting base exists. Evolution calls for responsibility-specific dashboards and investor reports isolated from internal reports. Verify aggregate queryset and export scope for each role. |
| Authentication and authorization | JWT, organizations, configurable roles/permissions, organization/project role assignments, backend permission classes and scoped querysets, audit foundation | Strong reusable base. Project role assignments use a UUID project scope; investor access must not be represented as an ordinary internal project role. Build a separate relationship-scoped authorization domain. |
| Frontend and tests | Single React/TypeScript app with live module screens; backend test modules and Playwright workflow/acceptance specs | Significant baseline. Tracker records P7-01 through P7-10 complete, but P7-11 deployment docs, P7-12 deployment, and P7-13 responsive cross-role regression/release sign-off remain outstanding. EVO must add investor-specific/API isolation and site-level regression acceptance. |

## 4. Verified gaps and conflicts

### 4.1 Missing capabilities or relationships

1. **No first-class Site / work area.** `Project` has a free-text `location`, but site operations records attach to `Project`. There is no `Site` class in projects or site operations models. This blocks representing multiple physical work areas within a project and distinguishing parallel daily reports, attendance, materials, and observations by site.
2. **No investor/development partner domain.** Repository search finds no investor-related backend/frontend implementation. There are no relationship types, relationship-scoped access grants, investor dashboard, approved-update workflow, announcement audience, or investor-specific document links.
3. **Investor disclosure cannot be safely inferred from current project access.** Existing internal project roles authorize operational access. The prompt requires external access to be derived from a specific relationship and approved information. Reusing internal roles would create an unsafe authorization coupling.
4. **Progress evidence and verification need a targeted audit.** Tasks store a percentage field; contractor progress submissions store a claim; site activities can associate tasks/packages. The code must be checked to determine how these feed project progress, whether evidence/reviewer verification is required, and whether the same metric is being presented as physical or schedule progress. Avoid displaying unverified claims as verified project progress.
5. **Site-level resource accountability is incomplete by design.** Current records are project-level or report-linked. The actual linkage and lifecycle for equipment issue/return, worker employer/contractor association, and materials returned/adjusted must be verified against the full workflow before defining new schema.
6. **Document disclosure is project-centric.** Versioned documents exist, but there is no explicit investor relationship audience or investor-safe publication state. A project attachment must not become investor-readable merely because a relationship points to that project.
7. **The shared dashboard/report layer needs distinct external products.** Current reporting is internal and role-scoped. Investor views require a curated approved dataset and export/file authorization, not just filtered internal dashboards.

### 4.2 Verified design mismatches

- The conversation emphasizes daily work activities and resource records tied to a site, task, and date. Existing project scope is useful, but no physical site identifier exists on these records.
- The prompt distinguishes development, project, site, work package, and task. Existing development/phase/project/work-package/task hierarchy covers all except site.
- The prompt requires different investor relationships, including development-level and project-specific relationships, multiple relationships per person/organization, and independently controlled disclosure. None are represented in current code.
- The original product excludes property rental/sales management; the new prompt mentions plot-related relationships only as an investor relationship classification caution. EVO should not add rental, tenant, or property-sales workflows.
- The prompt proposes offline capture only if feasible and proven. Current tracker states offline sync is deferred. It must remain explicitly out of scope until separately justified and tested.

### 4.3 Not established as defects

- The existence of many operational models means workforce, procurement, approvals, and governance should not be treated as absent.
- The record model allows flexible assignments and worker records without user accounts, which supports a lean current operation; it does not force a large-company structure.
- Existing tracker evidence indicates successful prior API, role, responsive, and seed-data demonstrations. The assessment cannot claim those have regressed, and should not invalidate them without rerunning current checks.
- No decision about BSK's real sites, staffing structure, investor contracts, rights, or financial disclosures is verified by the source documents. Demo data remains synthetic.

## 5. Recommended changes

| Change | Existing state and limitation | Recommended direction | Likely impact | Verification |
|---|---|---|---|---|
| Site/work-area model | Project has a text location; operational records are project-scoped | Add a project-owned Site/work-area entity with active/status/location and lightweight responsible assignments as required. Backfill existing records to a clearly identified legacy/default site or permit nullable transition; do not silently invent physical locations. | Model/migration/API/UI/permissions; preserve records and API compatibility | Migration forward/backward checks; project with multiple sites; same-day reports per site; cross-site access denials; existing project-only records remain readable. |
| Field workflow linkage | Reports, attendance, deployments, materials/equipment are separate but project-scoped | Connect assignments, attendance, reports, observations, material movements/consumption, and equipment issue/return to site/work area and relevant tasks where appropriate; avoid duplicate data entry by aggregating actual records into daily report. | Model/API/services/UI; targeted migration; likely permission scope updates | Complete supervisor workflow and PM review; trace resource issue/use/return and retain audit; validate duplicate/quantity/status invariants. |
| Progress verification | Editable task percentages and contractor claims exist | Audit current aggregation first. Make claimed, recorded, reviewed, and verified progress states explicit; tie evidence to defined scope/milestones; label physical vs schedule vs financial metrics. Do not remove simple current workflows unless evidence shows risk. | Business logic/API/UI/tests, model change only if audit proves necessary | Tests for evidence, review, approval, aggregate calculations, overdue status, and no claims represented as verified without authorized decision. |
| Investor relationship and permission domain | No investor functionality; internal roles are project-scoped | Define investor/person-or-organization relationship records with type, development/project scope, active dates/status, authorized audience, and explicit permission checks. Keep this distinct from internal RBAC. Resolve legal/financial terms with BSK. | New models/API/permissions/UI/audit; high security priority | Direct API, queryset/object, dashboard, export, attachment and revoked-access tests across multiple relationships/investors. |
| Approved updates and disclosure | Site reports and documents are internal records; no publication lifecycle | Create a curated investor update draft → internal review → authorized approval → publish/withdraw/correction lifecycle with audience selection and history. Publish approved summaries/evidence references, not raw internal report access. | New models/services/APIs/UI/audit | Author/reviewer separation as configured, recipient audience isolation, withdrawal/revision history, no pending/rejected item visible externally. |
| Relationship-scoped documents and announcements | Versioned project documents exist, no external audience grant | Add explicit publication/link records or equivalent access grants that identify relationship(s), approved version, and status; enforce on download endpoint. Add announcements through same disclosure boundary. | API/model/permission/UI/file serving | Investor A cannot retrieve B's document by list, ID, export, or file URL; revocation immediately prevents access. |
| Role-specific dashboards/reports | Internal live dashboards/reports already exist | Refine the internal views by Development Manager, PM, Supervisor, Procurement, Finance responsibilities; create a separate investor dashboard backed only by approved disclosure data. | Mostly API/report/UI; permission tests | Role-based scenario checks, synthetic labeling, export parity with UI visibility. |
| End-to-end operational regression | Tracker contains existing integration evidence, current P7 completion incomplete | Re-run current P7 relevant acceptance scenarios, then add site-boundary and evolved workflows to Playwright/API checks. | Tests/docs and release evidence | P7 and EVO acceptance matrices with actual evidence; keep deployment/business approval separate. |

## 6. Prioritized evolution roadmap

### Priority 1 — Essential alignment and safety

- Establish current checkout baseline, map endpoints and effective permissions, and verify P7's remaining deployment/release items.
- Design and migrate the Site/work-area relationship without losing or misrepresenting existing project-level data.
- Add site scoping and assignment checks to operational workflows, with backwards-compatible behavior during migration.
- Audit progress semantics and secure evidence/verification behavior.
- Add API tests for site boundaries, internal role isolation, and existing project-only compatibility.

### Priority 2 — Practical day-to-day operations

- Complete the lean field sequence: PM plans work → assigns supervisor/contractor → supervisor records crew/attendance → requests/receives/uses/returns resources → records completed work/evidence/observations → submits daily report → PM returns or accepts and verifies.
- Prefer existing workforce, material request, stock movement, report, observation, and equipment records; add only missing links/lifecycle states.
- Make dashboards and small-screen flows action-oriented; preserve the ability for one person to hold multiple assignments.
- Keep offline sync deferred unless a separate discovery confirms need and implementation/testing scope.

### Priority 3 — Investor/development partner transparency

- Resolve relationship taxonomy, authorization owners, audiences, financial disclosure, retention, and publication/withdrawal policy with BSK before implementing entitlements.
- Build relationship-scoped access, approved milestones/updates, controlled documents and announcements, and external dashboards inside the existing React/Django app.
- Keep investor data and files inaccessible from internal operational endpoints and vice versa unless explicitly designed.
- Add isolation tests for unrelated development/project relationships, document IDs/file URLs, exports, and revocation.

### Priority 4 — Management reporting and later enhancements

- Refine development-level portfolio insight and internal resource/schedule/procurement/finance summaries after reliable site and progress data exists.
- Defer complex workflow engines, native mobile apps, real-time services, offline sync, tenant/property sales functions, and accounting-system claims until validated requirements exist.

## 7. Assumptions and decisions requiring BSK confirmation

- Whether the initial operating location/project has one or multiple named sites/work areas and how BSK wants them identified.
- Who may create/edit sites and assign supervisors; whether one supervisor can be assigned to multiple sites/projects.
- Minimum attendance capture: arrival/departure timestamps, shifts, break rules, corrections, approver, and whether worker self-service is ever intended.
- Whether workers need contractor/employer association and the minimum equipment register/issue/return fields.
- Which progress measurements are meaningful and who verifies them; what evidence is sufficient.
- Investor/development-partner relationship types and their exact legal/business meaning; property/plot relationship terminology must follow actual agreements.
- Who may see which approved project/development updates, milestones, documents, announcements, and financial summaries; who approves and may withdraw/correct them.
- Data retention and correction rules for attendance, operational records, and investor publications.

These questions should be resolved when the corresponding phase depends on them. Use conservative provisional defaults only where they do not create legal, financial, contractual, or disclosure entitlements.

## 8. Acceptance scenarios for EVO

1. **Multiple sites:** one project has at least two sites; each has independent assignments and same-day records without ambiguity.
2. **Lean site execution:** a supervisor with appropriate combined assignments can complete a daily cycle without needing a separate user for every function.
3. **Resource traceability:** material and equipment activity can be traced to project, site, activity/date, actor, and relevant source/return record where applicable.
4. **PM review:** submitted report and evidence can be returned for correction or accepted; verified progress is distinguishable from a claim.
5. **Internal isolation:** supervisor, contractor, PM, finance, and development roles see only their authorized scope, including direct API and files.
6. **Investor development relationship:** investor sees only approved development-wide content and explicitly authorized documents.
7. **Investor project relationship:** investor sees approved information for one project and cannot access an unrelated project or investor's relationship.
8. **Controlled publication:** updates move through review/approval and publish only to selected audience; correction/withdrawal retains history.
9. **Revocation and file security:** relationship removal blocks future direct API, report/export, and file URL access.
10. **Existing data continuity:** existing project-level records and current internal workflows continue to work through migration and rollout.

## 9. Conclusion

The current MVP already contains most internal construction modules. The evolution work should focus on explicit site-level operational relationships, verified progress semantics, a practical daily workflow, and a new investor disclosure boundary. The largest risk is authorization and historical data continuity, not missing CRUD screens. The accompanying EVO plan and tracker turn this assessment into sequenced, evidence-based implementation work.
