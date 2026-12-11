# BSK Construction Platform — Evolution Implementation Plan

**Status:** Proposed delivery plan  
**Created:** 2026-12-10  
**Assessment:** `EVO-Assessment.md`  
**Direction source:** `MASTER-EVOLUTION-Convo.md` and `MASTER-EVOLUTION-PROMPT.md`

## 1. Objective

Evolve the existing Django/DRF modular monolith and React/TypeScript application into a practical site-aware construction operations platform with a separately authorized investor/development-partner disclosure experience. Reuse delivered project, planning, workforce, contractor, procurement, inventory, finance, approvals, issue, quality, document, and reporting capabilities. Preserve data and current internal workflows.

This plan supplements the original MVP delivery plan; it does not replace its history or declare the original P7 deployment/release work complete. `EVO-Master-Tracker.md` is the progress record for this evolution scope.

## 2. Delivery principles

- Audit the current checkout and acceptance baseline before changing application behavior.
- Reuse current models, APIs, services, UI, and role grants where sound; introduce only relationships and workflows the assessment verified as missing.
- Keep internal construction access, investor relationship access, and publication approval as distinct authorization concepts.
- Preserve API compatibility and existing records. Use staged/nullable migrations and explicit backfill decisions; do not fabricate physical sites or investor rights.
- Do not publish operational reports, raw attendance, procurement, or finance records by default.
- Distinguish claimed, recorded, reviewed, and verified progress; distinguish physical, schedule, and financial progress.
- Keep demo records clearly synthetic. Do not encode unconfirmed BSK legal, financial, staffing, procurement, or disclosure policy.
- Keep offline synchronization, native apps, property rental/sales, and complex workflow engines out of scope absent validated requirements.
- Update the tracker with implementation evidence. A local test pass is not a production deployment or business-owner approval.

## 3. Current baseline

The source assessment is in `EVO-Assessment.md`. In brief, the MVP already has development/phase/project/work-package/task/milestone hierarchy; project-scoped operations; workforce, contractor, procurement, inventory, finance, approvals, governance, documents, reports, and live frontend screens. The principal verified structural gaps are no first-class Site/work-area and no investor relationship/disclosure feature set. Current tracker status says P0–P5 and FI-01–FI-08 complete, P6 complete, and P7 in progress; P7-11 deployment documentation, P7-12 deployment, and P7-13 responsive regression/release sign-off remain outstanding.

Before feature work, re-run relevant checks against the current checkout and confirm actual endpoint/UI behavior; prior tracker evidence is valuable but not a substitute for the EVO baseline.

## 4. Delivery phases

### EVO-0 — Baseline audit and design decisions

**Purpose:** Establish verified current behavior and a safe migration/security design.

**Work:**

1. Run repository status/diff review; do not overwrite existing user changes.
2. Inventory project/site-sensitive APIs, serializers, permissions, queryset scoping, file endpoints, reports, and frontend flows.
3. Review progress aggregation and contractor claims end to end; identify fields shown as actual progress and evidence/review requirements.
4. Re-run focused backend checks, frontend lint/build, and current acceptance scenarios; record results and failures separately.
5. Decide a provisional Site/work-area schema and migration/backfill approach. Identify legacy records that cannot be assigned to a real site without BSK input.
6. Record business decisions needed before investor entitlements or financial disclosure are implemented.

**Exit criteria:** Baseline and endpoint/permission map recorded; migration approach preserves existing records; legal/financial/disclosure blockers explicitly listed; no application behavior changed by the audit.

### EVO-1 — Site/work-area foundation and data continuity

**Purpose:** Make the physical execution location explicit without breaking project-only workflows.

**EVO-1-01 schema contract:** Site is a UUID-keyed project-owned entity (required Project FK; many Sites per Project) with required name (max 200), required slug code (max 50, unique within project), optional description, optional free-form location (max 255), active/inactive status, and created/updated timestamps. Enforce uniqueness on `(project, code)` and `(project, name)`; no global code uniqueness. Do not add unconfirmed site taxonomy, coordinates, supervisor fields, or duplicate organization ownership. Validate that every linked operational record and its related task/package/report belong to the same project. Inactive Sites remain available in history and are excluded from new selections; referenced Sites are deactivated rather than directly deleted. The detailed contract and compatibility rules are in `EVO-Master-Tracker.md`.

**Work:**

1. Add a project-owned Site/work-area model with stable code/name, descriptive location, active/status fields, timestamps, and only validated assignment fields.
2. Decide how existing records are represented. Prefer nullable transition and explicit “legacy/unassigned” treatment over a fake site name; do not invent location data.
3. Add scoped APIs, serializers, admin, project workspace UI, and site selection.
4. Add site-aware assignment and backend object/queryset checks. Project access alone must not accidentally grant cross-site permissions if finer site access is introduced.
5. Add migration and rollback/data-continuity coverage; update API documentation.

**Exit criteria:** Multiple sites can belong to a project; authorized users can create/view/assign them; unauthorized users cannot enumerate or access them; existing project records remain usable; migration and rollback checks pass.

### EVO-2 — Connected daily field operations

**Purpose:** Support a realistic, low-friction field-to-management sequence through existing domains.

**Work:**

1. Scope site reports, report activities, attachments, and observations to Site, keeping project/task/work-package relationships consistent.
2. Scope workforce assignments/deployments and attendance to the relevant Site and work date; preserve non-login Worker records and allow combined responsibilities.
3. Connect material requests, goods receipt/allocations/consumption/returns or adjustments to site/work area where current lifecycle supports them; fill only verified gaps.
4. Audit equipment models and add a lightweight issue/return lifecycle only if the current usage record cannot demonstrate custody and return accountability.
5. Make the daily report aggregate or reference actual attendance, work, resource, and observation records; avoid duplicate entry and preserve source links.
6. Add supervisor and PM UI flow: assigned work → workforce/attendance → resource request/use → work/evidence/observation → submit → return/accept/review.
7. Add audit events and quantity/status constraints for material/equipment changes.

**Exit criteria:** Complete API and responsive UI workflow; traceable records; no horizontal overflow at target mobile viewport; reviewers can return/accept; site and project isolation tests pass; existing workflows pass regression checks.

### EVO-3 — Measurable and verified progress

**Purpose:** Make progress claims credible and safe for internal oversight and future disclosure.

**Work:**

1. Document current task percentage, contractor submission, milestone, report activity, and project rollup semantics.
2. Confirm a minimal measurable-scope/evidence approach with BSK; keep weights optional/configurable unless approved.
3. Distinguish reported/claimed progress from reviewed/verified progress and retain author/reviewer/time/evidence.
4. Label physical progress separately from schedule condition and financial metrics in API/UI/report output.
5. Derive schedule classifications from dated plan/progress data; do not infer “on schedule” from a completion checkbox alone.
6. Add calculation, transition, permissions, and audit tests before using the data in investor views.

**Exit criteria:** Documented formulas and labels; verified state requires authorized review; evidence and history retained; no arbitrary unverified value is shown as verified; reports distinguish metric types.

### EVO-4 — Investor relationships and access boundary

**Purpose:** Define who can see which external information without reusing internal project roles.

**Prerequisite:** BSK confirms relationship taxonomy/terminology, responsible access administrators, and any legal/contractual scope constraints. Do not invent financial entitlements.

**Work:**

1. Model investor person/organization relationships independently from internal `RoleAssignment`; allow multiple relationships per account and development-level or project-specific scope.
2. Model active/revoked status, effective dates, relationship type, and explicit access grants needed for content categories. Avoid putting sensitive investment terms in generic profile fields.
3. Implement backend queryset, object, export, dashboard, and file authorization from the active relationship and explicit content scope.
4. Add investor authentication/navigation and a dedicated external experience within the existing React app.
5. Keep investor permissions isolated from internal operational roles and default-deny every internal record type.
6. Add audit history for relationship creation/change/revocation and access decisions as appropriate.

**Exit criteria:** Development and project relationship scenarios work; multiple relationships do not cross-share; direct API/object/export/file requests are denied outside scope; revocation blocks future access; internal role behavior remains intact.

### EVO-5 — Approved updates, documents, announcements, and investor dashboard

**Purpose:** Publish a curated view of verified development information.

**Prerequisite:** BSK confirms approvers, audiences, correction/withdrawal policy, retention expectations, and whether any financial summaries are disclosable.

**Work:**

1. Implement update draft → review → approval → publication/withdrawal lifecycle with author, reviewer, dates, audience, project/development scope, and revision history.
2. Expose approved milestones and verified progress through a curated DTO/read model, never by exposing raw internal reports.
3. Add explicit relationship/audience grants for documents and announcements; secure list, detail, export, and file-download paths.
4. Provide investor dashboard with relationship summaries, approved updates, milestones, authorized documents, and contact information only where approved.
5. Add optional financial summary only after disclosure authorization and metric definitions are explicit.
6. Keep internal dashboards/reports separate and audit publish, withdraw, correction, and access changes.

**Exit criteria:** Only approved content reaches intended audience; rejected/pending/withdrawn content is not visible; corrections retain history; no raw internal data leaks through API, exports, or files; investor UI displays approved metrics with clear meaning.

### EVO-6 — End-to-end acceptance and release readiness

**Purpose:** Validate integrated workflows, security boundaries, and operational readiness.

**Work:**

1. Run acceptance scenarios for development oversight, planning, daily execution, resource traceability, PM review, investor relationship types, publication, and revocation.
2. Test backend/API authorization for internal roles and investors, including IDs, query filters, reports, exports, and file URLs.
3. Test narrow-screen field and investor flows and all meaningful loading/empty/error states.
4. Re-run full backend and frontend suites; migration forward/backward checks; security/storage configuration review; `git diff --check`.
5. Update EVO tracker with command/output evidence and unresolved defects.
6. Coordinate original P7-11 through P7-13 and deployment status without marking deployment or owner approval complete prematurely.

**Exit criteria:** EVO acceptance scenarios pass with clearly synthetic data; release blockers listed; original P7 deployment state accurately retained; business-owner sign-off separately recorded.

## 5. Cross-cutting implementation requirements

- **Compatibility:** Keep current routes and response shapes stable where possible; document intentional changes and transitional behavior.
- **Data migration:** Additive first; inspect row counts and references; preserve IDs and audit trail; include rollback validation. Do not turn unknown locations into asserted facts.
- **Security:** Backend is authoritative. Enforce at queryset, object, serializer/action, export, and file download layers. Test denial paths, not only navigation visibility.
- **Audit:** Retain who changed, reviewed, approved, published, withdrew, or corrected high-impact operational and disclosure records.
- **UX:** Role-oriented actions, mobile-first field forms, useful empty/error states, and no investor-facing implementation detail clutter.
- **Demo data:** Synthetic and labeled. Add scenario seed data only when needed for acceptance; never represent it as BSK actuals.
- **No premature policy:** Put unresolved business questions in tracker; use conservative defaults only when no legal, contractual, financial, or disclosure right is created.

## 6. Out of scope unless separately approved

- Property rental, tenant management, rent collection, property listing/sales CRM.
- Accounting-system integration or representation as a complete accounting platform.
- Offline sync (conversation suggests it, current MVP tracker defers it, prompt says do not claim it without tested implementation).
- Native mobile application, complex real-time collaboration, generic workflow engine.
- Investor returns/ownership entitlements or financial rights not confirmed by agreements.
- Automatic investor access to internal reports, attendance, procurement, finance approvals, or raw project documents.

## 7. Change control and documentation

- Record progress and evidence in `EVO-Master-Tracker.md`.
- Keep `MASTER-TRACKER.md` authoritative for original MVP delivery and P7 status.
- Update `architecture.md` only for accepted architectural changes; update `implementation-plan.md` only if original MVP scope/sequence changes.
- Record business decisions and rationale before implementing behavior that depends on them.
- Every phase completion should identify migration, tests, role scenarios, UI evidence, and remaining limitations.
