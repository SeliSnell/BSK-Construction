# BSK City Construction Platform — User Acceptance Test Cases

**Document purpose:** Structured walkthrough scenarios for manual visual testing of the full platform.
Each scenario is a story grounded in what would actually happen on the ground at BSK City, Kpeve.
A scenario is only checked off after it has been walked in the running Docker environment and confirmed solid — no broken screens, no missing data, no broken flows.

**Environment:** Docker Compose (PostgreSQL + Redis + Celery + Django + React)
**Frontend:** http://localhost:5173
**Backend API:** http://localhost:8000
**Seed command:** `docker compose exec backend python manage.py seed_demo`

---

## Login Credentials (all synthetic demo accounts)

| Role | Username | Password |
|---|---|---|
| Super Admin / Owner | `SamaWyna` | *(personal account — use your own password)* |
| Development Manager / Executive | `demo.executive` | `Demo-Access-2026` |
| Project Manager | `demo.manager` | `Demo-Access-2026` |
| Site Engineer / Supervisor | `demo.engineer` | `Demo-Access-2026` |
| Procurement Officer | `demo.procurement` | `Demo-Access-2026` |
| Finance Officer | `demo.finance` | `Demo-Access-2026` |
| Contractor | `demo.contractor` | `Demo-Access-2026` |
| Investor | `demo.investor` | `Demo-Access-2026` |

---

## Seed Data Reference

| Item | Detail |
|---|---|
| Organization | BSK City Demo Workspace |
| Developments | Demo Phase 1 – Infrastructure / Demo Phase 2 – Buildings |
| Projects | DEMO-RD-001 (Road), DEMO-BLD-001 (Residential Block A), DEMO-UTL-001 (Water & Drainage), DEMO-COM-001 (Commercial Hub) |
| Sites per project | North Yard / South Yard |
| Workers | DEMO-WKR-001 through DEMO-WKR-004 |
| Contractors | DEMO-CON-001 through DEMO-CON-004 |
| Materials | Demo Cement, Demo Reinforcement Bar, Demo Blocks |
| Supplier | Demo Construction Supplies Ltd |
| Investor | Demo Capital Investor (project-level relationship on DEMO-RD-001) |

---

## Test Status Legend

- `[ ]` — Not yet tested
- `[x]` — Passed — scenario confirmed solid
- `[!]` — Failed / issue found — patch applied before proceeding
- `[-]` — Skipped / deferred with reason

---

---

# ROLE 1 — DEVELOPMENT MANAGER / EXECUTIVE

**Account:** `demo.executive`
**Story context:** It is Monday morning. Kofi Mensah, the Development Manager at BSK City, arrives at the site office. He wants to understand what is happening across all active construction projects before the morning coordination meeting.

---

### CASE-DM-01 — Monday morning overview
**Story:** Kofi logs in and lands on his dashboard. He expects to see the full picture at a glance — active projects, any delays, pending approvals, budget position, and anything that needs his attention today.

Acceptance criteria:
- [ ] Login with `demo.executive` succeeds and redirects to the correct dashboard
- [ ] Dashboard shows active project count
- [ ] Dashboard shows at least one delayed or at-risk project (DEMO-UTL-001)
- [ ] Dashboard shows pending approval items
- [ ] Budget summary is visible (total budget, expenditure)
- [ ] Recent site reports or activity is visible
- [ ] No broken cards, no empty error states, no console crashes

---

### CASE-DM-02 — Reviewing the project portfolio
**Story:** Kofi wants to scan all four active projects. He navigates to the Projects section to see the full list with their statuses, priorities, and progress.

Acceptance criteria:
- [ ] Projects list loads and shows all 4 demo projects
- [ ] Each project shows: name, status badge, priority, project manager name
- [ ] Status badges are visually distinct (in_progress, at_risk, planning)
- [ ] Kofi can click into a project and see its detail/workspace
- [ ] The project workspace shows tabs/sections (Overview, Planning, Site Ops, etc.)

---

### CASE-DM-03 — Drilling into the at-risk project
**Story:** Kofi notices DEMO-UTL-001 (Water & Drainage) is marked "at risk." He clicks in to understand why — he expects to see the risk register entry, any overdue milestones, and the schedule situation.

Acceptance criteria:
- [ ] Project detail for DEMO-UTL-001 loads correctly
- [ ] Risk register shows the "Demo utility relocation schedule risk" entry
- [ ] Milestone for the project shows appropriate status (at_risk or planned)
- [ ] Schedule view shows the overdue task (WP-02 task has past planned completion date)
- [ ] At-risk status is clearly communicated — not buried

---

### CASE-DM-04 — Reviewing site reports waiting for attention
**Story:** Kofi wants to see which site reports have been submitted by engineers and are waiting for review by the Project Manager, and which ones have already been approved. He also wants to check that observations are being recorded on site.

**What the seed data provides:**
- DEMO-RD-001 North Yard — multiple `approved` daily reports (most recent dated today -0 and today -1)
- DEMO-BLD-001 North Yard — multiple `submitted` daily reports (waiting for PM review, today -1 and today -2)
- DEMO-UTL-001 North Yard — multiple `draft` reports (not yet submitted)
- Each report has a linked safety observation ("Demo work-area safety observation", medium severity, open)
- Each report has a linked work activity and equipment usage entry

Acceptance criteria:
- [ ] Login with `demo.executive` and navigate to Site Operations
- [ ] Reports load across all 4 projects (executive has `site-reports-review` permission)
- [ ] Status filter works — filtering by "submitted" shows the DEMO-BLD-001 reports
- [ ] Status filter "approved" shows DEMO-RD-001 and DEMO-COM-001 reports
- [ ] Each report row shows: project, site, date, type, and status badge
- [ ] Kofi can open (expand) a report and see its work summary, activities section, and observations section
- [ ] The linked safety observation ("Demo work-area safety observation") is visible inside the opened report
- [ ] "Review" / "Accept" / "Return" actions are visible on submitted reports (Kofi has `site-reports-review`)
- [ ] No "Submit" button is shown to Kofi — that is engineer-only (`site-reports-submit`)
- [ ] Draft reports from DEMO-UTL-001 are visible but show no review actions (not yet submitted)

---

### CASE-DM-05 — Checking pending financial approvals
**Story:** There is a GHS 18,500 payment request (DEMO-PAY-001) in the queue. Kofi wants to review and act on it.

Acceptance criteria:
- [ ] Finance or Approvals section shows the pending payment request
- [ ] Payment request shows payee, amount, description, submitted date
- [ ] Kofi can open the request and see its detail
- [ ] Approval action is accessible (approve / return)
- [ ] Acting on the approval records the decision with his name and timestamp

---

### CASE-DM-06 — Reviewing investor communications queue
**Story:** Kofi is the authorized approver for investor-facing updates. He wants to check whether any updates are drafted and waiting for his sign-off before publication.

Acceptance criteria:
- [ ] Investor content / update management section is accessible to the executive role
- [ ] Any drafted or submitted updates are visible
- [ ] Kofi can open a draft update and review its content, audience, and scope
- [ ] Approve action is available and gated to his role
- [ ] No internal raw data (attendance, procurement, finance) is exposed in the investor content view

---

---

# ROLE 2 — PROJECT MANAGER

**Account:** `demo.manager`
**Story context:** Ama Boateng is the Project Manager for the Demo Internal Road Network (DEMO-RD-001). She starts her day by checking what happened yesterday on site, then plans today's activities.

---

### CASE-PM-01 — Project Manager morning check
**Story:** Ama logs in and goes straight to her assigned project. She wants to see yesterday's site report from the engineer.

Acceptance criteria:
- [ ] Login with `demo.manager` succeeds
- [ ] Dashboard or Projects section shows only her assigned project(s)
- [ ] She can navigate to DEMO-RD-001 and open the Site Operations section
- [ ] Yesterday's North Yard report is visible
- [ ] Report shows activities, attendance, materials used, equipment, and observations

---

### CASE-PM-02 — Reviewing and accepting a submitted site report
**Story:** The engineer has submitted a daily report. Ama opens it, reviews the field records, and accepts it.

Acceptance criteria:
- [ ] A "submitted" report is visible for review
- [ ] Ama can open the report and see all linked field records (activities, attendance, consumption, observations)
- [ ] "Accept" action is available to the PM role
- [ ] Accepting the report changes its status to "approved"
- [ ] The reviewed_by and reviewed_at fields are recorded correctly
- [ ] Ama cannot accidentally accept her own draft reports submitted by her own account

---

### CASE-PM-03 — Returning a report for correction
**Story:** Ama notices that the submitted report from South Yard has an incomplete observation. She returns it to the engineer with a comment.

Acceptance criteria:
- [ ] "Return" action is available on a submitted report
- [ ] Ama must enter a comment when returning
- [ ] Report status changes back to allow engineer re-submission
- [ ] The return reason is visible to the engineer when they open the report

---

### CASE-PM-04 — Reviewing project planning and milestones
**Story:** Ama wants to check whether the project is on track. She looks at the work packages, tasks, and the control milestone.

Acceptance criteria:
- [ ] Planning section loads for DEMO-RD-001
- [ ] Three work packages are visible (Site Preparation — completed, Core Construction — in progress, Finishing — planned)
- [ ] Each work package shows its tasks and progress
- [ ] The Demo Control Milestone is visible with its target date
- [ ] Schedule status is shown (on track / at risk / delayed) based on dates, not just a checkbox

---

### CASE-PM-05 — Checking the contractor progress claim
**Story:** Demo Contractor 1 has submitted a progress claim. Ama reviews it and approves it.

Acceptance criteria:
- [ ] Contractors section shows Demo Contractor 1 assigned to DEMO-RD-001
- [ ] A submitted progress submission is visible for the current period
- [ ] Ama can open and review the claim (percentage, description, period)
- [ ] Approve and Return actions are available
- [ ] Approving the claim records reviewer and timestamp

---

### CASE-PM-06 — Reviewing procurement and materials status
**Story:** Ama wants to check that the cement order (DEMO-PO-001) has been delivered and that stock levels are healthy.

Acceptance criteria:
- [ ] Procurement section accessible from the project workspace
- [ ] DEMO-PO-001 is visible with status "issued"
- [ ] The delivery DEMO-DN-001 is visible with its goods received lines
- [ ] Material allocation and consumption for North Yard cement is traceable
- [ ] Stock levels show correctly (original stock minus allocated/consumed)

---

### CASE-PM-07 — Approving a milestone disclosure for investors
**Story:** The first work package (Site Preparation) is complete. Ama wants to submit the milestone for disclosure so the Development Manager can approve it for investor visibility.

Acceptance criteria:
- [ ] Milestone disclosure action is accessible from Planning
- [ ] Ama can initiate a disclosure request for the achieved/completed milestone
- [ ] The request goes into a pending state for management approval
- [ ] Ama cannot directly publish to investors — that requires the executive approver

---

---

# ROLE 3 — SITE ENGINEER / SUPERVISOR

**Account:** `demo.engineer`
**Story context:** Kweku Asante is the Site Supervisor at the North Yard of DEMO-RD-001. He arrives on site at 6:30am. His morning routine on the platform starts now.

---

### CASE-SE-01 — Starting the day: opening the daily report
**Story:** Kweku logs in on a mobile browser. He navigates to Site Operations for DEMO-RD-001, North Yard, and opens or creates today's daily report.

Acceptance criteria:
- [ ] Login with `demo.engineer` succeeds
- [ ] Site Operations section is accessible
- [ ] North Yard is selectable as the active site
- [ ] Existing demo report for North Yard is visible
- [ ] At narrow viewport (390px) — no horizontal page overflow, all actions accessible
- [ ] The report form/view is usable on a small screen

---

### CASE-SE-02 — Recording workforce attendance
**Story:** Kweku marks the workers present this morning. DEMO-WKR-001 is on site today.

Acceptance criteria:
- [ ] Workforce/Attendance section is accessible from the report or via Workforce
- [ ] Worker DEMO-WKR-001 is visible and can be marked present
- [ ] Check-in time can be recorded
- [ ] Attendance is linked to the North Yard deployment and today's report
- [ ] Duplicate attendance for the same deployment/date is rejected

---

### CASE-SE-03 — Assigning work and recording activity
**Story:** Kweku assigns the crew to the Core Construction work package today. He records what they completed.

Acceptance criteria:
- [ ] A work activity can be added to the report
- [ ] Work package and task can be selected from the project's existing planning records
- [ ] A quantity and unit can be entered (e.g. 2 lots of excavation)
- [ ] The activity is saved and visible in the report's field records

---

### CASE-SE-04 — Recording material consumption   
**Story:** The crew used 5 bags of cement from the allocated stock today. Kweku records this.

Acceptance criteria:
- [ ] Material consumption can be recorded against the North Yard report
- [ ] Cement allocation (from DEMO-RD-001 North Yard) is selectable
- [ ] Quantity consumed is recorded (5 bags)
- [ ] Consumption deducts from available allocation stock
- [ ] Over-consumption (more than available) is rejected
- [ ] Consumption is linked to the report and site

---

### CASE-SE-05 — Recording equipment usage and issuing a custody item
**Story:** The excavator (DEMO-EXC-001) was used for 3.5 hours today. Kweku also checks out the portable generator (DEMO-GEN-001) to Worker 1 for the afternoon.

Acceptance criteria:
- [ ] Equipment usage entry can be added to the report (name, identifier, hours)
- [ ] Equipment custody record (DEMO-GEN-001) shows as open/issued in the project
- [ ] A new custody issue can be initiated for a worker
- [ ] Issuing the same identifier twice concurrently is blocked

---

### CASE-SE-06 — Adding a site observation
**Story:** Kweku notices that one section of the work area has poor drainage after overnight rain. He logs a safety observation.

Acceptance criteria:
- [ ] An observation can be added to the daily report
- [ ] Category (safety / quality / general), severity, description, and location are captured
- [ ] The observation is linked to the report and visible in the report's summary

---

### CASE-SE-07 — Attaching a site photo and submitting the report
**Story:** Kweku takes a photo of the completed section and attaches it to the report. He then submits the report for the PM to review.

Acceptance criteria:
- [ ] A photo/file can be attached to the report
- [ ] The attachment is visible after upload (thumbnail or file name)
- [ ] Submitting the report changes its status to "submitted"
- [ ] The submitted_by and submitted_at are recorded
- [ ] Once submitted, Kweku cannot edit the report's core fields

---

---

# ROLE 4 — PROCUREMENT OFFICER

**Account:** `demo.procurement`
**Story context:** Efua Quaye handles procurement for BSK City. She starts her day checking what material requests are outstanding and what deliveries are expected.

---

### CASE-PO-01 — Reviewing outstanding material requests
**Story:** Efua opens the Procurement section and checks what material requests need her attention.

Acceptance criteria:
- [ ] Login with `demo.procurement` succeeds
- [ ] Procurement section shows material requests list
- [ ] The submitted cement request (awaiting review) is visible
- [ ] The approved reinforcement request is visible
- [ ] Request details (project, site, material, quantity, need-by date, status) are shown
- [ ] Efua can open a request and approve or return it

---

### CASE-PO-02 — Checking the active purchase order
**Story:** DEMO-PO-001 for Demo Road has been issued. Efua checks its delivery status.

Acceptance criteria:
- [ ] Purchase orders list shows DEMO-PO-001 with status "issued"
- [ ] Clicking in shows the order lines (Demo Cement, 30 bags)
- [ ] Delivery DEMO-DN-001 is linked and visible
- [ ] Goods received lines show accepted (28) and rejected (2) quantities
- [ ] Delivery status and receipt information are clear

---

### CASE-PO-03 — Supplier directory
**Story:** Efua wants to check the supplier record for Demo Construction Supplies Ltd.

Acceptance criteria:
- [ ] Suppliers list is accessible
- [ ] Demo Construction Supplies Ltd is listed
- [ ] Supplier detail shows contact info, status, and associated orders

---

### CASE-PO-04 — Inventory and stock levels
**Story:** Efua checks current stock levels across the central warehouse and project site stores.

Acceptance criteria:
- [ ] Inventory section is accessible
- [ ] Demo Central Warehouse stock shows Cement, Reinforcement Bar, and Blocks
- [ ] Stock quantities reflect the demo data (accounting for allocations and consumption)
- [ ] Project/site stock locations are visible
- [ ] Low-stock or reorder threshold indicators work if stock is below threshold

---

---

# ROLE 5 — FINANCE OFFICER

**Account:** `demo.finance`
**Story context:** Yaw Darko manages project finances for BSK City. He needs to check budget positions and process payment requests.

---

### CASE-FO-01 — Finance dashboard and budget overview
**Story:** Yaw logs in and reviews the financial position across all active projects.

Acceptance criteria:
- [ ] Login with `demo.finance` succeeds
- [ ] Finance section shows project budgets
- [ ] Each project shows: approved budget, total expenses, pending payment requests, remaining budget
- [ ] DEMO-RD-001 shows the monthly expenditure trend (6 months of data)
- [ ] Budget utilization percentages are correct

---

### CASE-FO-02 — Reviewing and submitting a payment request
**Story:** The outstanding payment request DEMO-PAY-001 (GHS 18,500 to Demo Road Works Supplier) is in the queue. Yaw reviews it and confirms it is correct before it goes to the executive for approval.

Acceptance criteria:
- [ ] Payment requests list shows DEMO-PAY-001 with status "submitted"
- [ ] Details show: payee, amount (GHS 18,500), due date, project association
- [ ] Approval chain / workflow status is visible
- [ ] Yaw can see the request is awaiting executive approval
- [ ] Yaw cannot approve a request that requires executive sign-off (permission boundary respected)

---

### CASE-FO-03 — Project expenses audit trail
**Story:** Yaw wants to review all recorded expenses for DEMO-RD-001 to verify the financial trail.

Acceptance criteria:
- [ ] Expenses list for DEMO-RD-001 is accessible
- [ ] Monthly trend expenses (DEMO-EXP-TREND-*) are listed
- [ ] Each expense shows: amount, date, category, status, recorded by
- [ ] Approved expenses are clearly marked
- [ ] Financial audit history is accessible

---

---

# ROLE 6 — CONTRACTOR

**Account:** `demo.contractor`
**Story context:** Demo Contractor 1 has been assigned to the Demo Internal Road Network. Their representative logs in to check their assignment and submit a progress update.

---

### CASE-CON-01 — Contractor scoped access
**Story:** The contractor logs in and should only see DEMO-RD-001 — the project they are assigned to. They must not see any other projects, financial records, or internal operational data.

Acceptance criteria:
- [ ] Login with `demo.contractor` succeeds
- [ ] Only DEMO-RD-001 is visible in the project list
- [ ] DEMO-BLD-001, DEMO-UTL-001, and DEMO-COM-001 are NOT visible
- [ ] Finance, Procurement, and Workforce internal sections are not accessible
- [ ] No internal staff records, budgets, or procurement data are visible

---

### CASE-CON-02 — Viewing assigned work
**Story:** The contractor wants to review their scope of work and the contract details.

Acceptance criteria:
- [ ] Contract DEMO-CTR-001 is visible and accessible
- [ ] Contract shows: scope of work, start/end date, contract value, status
- [ ] Assigned work packages or tasks visible within their scope

---

### CASE-CON-03 — Submitting a progress claim
**Story:** The contractor has a draft progress submission (25% completion) ready. They submit it for the Project Manager's review.

Acceptance criteria:
- [ ] Draft progress submission is visible to the contractor
- [ ] Contractor can edit and submit the draft
- [ ] Submitting changes status to "submitted"
- [ ] Contractor cannot approve their own claim
- [ ] After submission, the claim is visible in the PM's review queue

---

---

# ROLE 7 — INVESTOR

**Account:** `demo.investor`
**Story context:** Nana Adjei is an investor in the Demo Internal Road Network project. He logs into the BSK investor portal to check on the progress of his investment.

---

### CASE-INV-01 — Investor login and dashboard
**Story:** Nana logs into the platform. He should land on an investor-specific experience — not the internal construction dashboard.

Acceptance criteria:
- [ ] Login with `demo.investor` succeeds
- [ ] Investor is redirected to the investor workspace / portal — NOT the internal operations dashboard
- [ ] Internal navigation (Projects, Site Operations, Procurement, Finance, Workforce) is NOT visible
- [ ] The investor dashboard shows their associated development/project relationship

---

### CASE-INV-02 — Viewing project progress
**Story:** Nana wants to see how the road project is progressing. He expects to see approved milestones and progress updates — not raw site reports.

Acceptance criteria:
- [ ] Investor can see DEMO-RD-001 overview (name, description, public status)
- [ ] Approved milestone disclosures are visible (if any have been published)
- [ ] Raw site reports, attendance, material consumption, procurement data are NOT visible
- [ ] Progress shown is only what has been explicitly approved for investor view

---

### CASE-INV-03 — Viewing approved updates and announcements
**Story:** BSK management has published an update about the road project. Nana wants to read it.

Acceptance criteria:
- [ ] Approved updates/announcements section is visible in the investor portal
- [ ] Only published updates addressed to the investor's relationship are shown
- [ ] Pending/draft/rejected updates are NOT visible to the investor
- [ ] Update shows: title, content, date, associated project/development

---

### CASE-INV-04 — Accessing authorized documents
**Story:** A site progress photograph has been approved for Nana's relationship. He can download it.

Acceptance criteria:
- [ ] Documents section in investor portal shows only relationship-authorized documents
- [ ] Nana can download an authorized document
- [ ] Documents belonging to other investors or not authorized for his relationship return 403
- [ ] Internal project documents (procurement, finance, raw site reports) are not accessible

---

### CASE-INV-05 — Access isolation between investors
**Story:** A second investor (demo.investor2) exists and has a different relationship. They must not see each other's data.

Acceptance criteria:
- [ ] demo.investor2 (if seeded) cannot access demo.investor's relationship details
- [ ] Direct API calls to the other investor's relationship ID return 403
- [ ] Document download URLs from one investor's relationship do not work for the other
- [ ] No cross-investor data leaks through list endpoints or exports

---

---

# ROLE 8 — SUPER ADMIN

**Account:** `SamaWyna` (personal admin account)
**Story context:** The platform owner/admin performs a system-level check: users, roles, organization configuration, and audit log.

---

### CASE-SA-01 — Admin access to organization and users
**Story:** The admin logs in and can manage the full organization, users, and role assignments.

Acceptance criteria:
- [ ] Admin can access the organization management area
- [ ] All demo users are visible with their role assignments
- [ ] Admin can create a new user or modify an existing one
- [ ] Role assignments can be managed (add, remove, change scope)

---

### CASE-SA-02 — Audit log review
**Story:** The admin wants to verify that important actions (report submission, approval, expense recording) are being captured in the audit log.

Acceptance criteria:
- [ ] Audit log is accessible from admin or settings
- [ ] Log shows recent actions: who, what action, what record, when
- [ ] Site report submission and approval events are logged
- [ ] Financial approval events are logged
- [ ] Investor relationship changes are logged

---

### CASE-SA-03 — System health check
**Story:** The admin verifies that the platform is running cleanly — no errors, no broken seeds, no migration issues.

Acceptance criteria:
- [ ] Django admin is accessible at /admin/
- [ ] All models are registered and browsable
- [ ] No 500 errors on any core admin list page
- [ ] Background worker (Celery) tasks are processing (if applicable)

---

---

## Known Pre-Test Gaps (to fix before starting walk)

| ID | Gap | Action required |
|---|---|---|
| GAP-01 | No `demo.investor` account exists in the seed | Extend seed_demo.py to create investor account, relationship, grants, and a published update |
| GAP-02 | No second investor (`demo.investor2`) exists for isolation testing | Add to seed alongside GAP-01 |
| GAP-03 | Docker/PostgreSQL has never been fully migration-verified until this session | Confirmed — migrations applied successfully in this session ✓ |

---

## Patch Log

*Record all issues found and fixes applied during the walkthrough here.*

| Case | Issue found | Fix applied | Date |
|---|---|---|---|
| CASE-DM-03 | "Demo utility relocation schedule risk" not visible inside the project workspace — risks only existed in the standalone Issues & Risks module, requiring a separate navigation step | Added an Open risks panel to the project workspace (`ProjectDetail`) showing open risks grouped by level and a top-5 risk table. Also added an Overdue tasks chip to the planning facts row using existing schedule data. `canViewIssues` prop wired from `App.tsx`. Build and lint clean. | 2026-12-15 |

| CASE-DM-04 | Site Operations page showed no reports for `demo.executive` — executive role was missing `site-reports-review` permission. `canSubmit` and `canReview` were both `false`, causing `loadReports` to bail out immediately with an empty list. The nav guard still showed "Site Operations" because `materials-consumption-view` was present, making the blank page look like a bug rather than a permissions issue. | Added migration `0009_executive_site_reports_review.py` granting `site-reports-review` to the `executive-management` role. Migration applied and verified — executive now has 20 permissions including `site-reports-review`. Re-login required to refresh JWT. | 2026-12-15 |
| CASE-DM-04 | "You do not have permission to access this site report" on Evidence click — stale JWT (token issued before migration ran). Site observations also blank — executive missing `quality-view` permission; seed observations are `safety` category which requires `quality-view` or `quality-manage` on `SiteObservationPermission`. | Added migration `0010_executive_quality_view.py` granting `quality-view` to `executive-management`. Executive now has 21 permissions. **Requires logout + login to refresh JWT and pick up both new permissions.** | 2026-12-15 |

---

*Document created: pre-walkthrough baseline*
*Last updated: 2026-12-15*
