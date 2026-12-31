# BSK Construction Platform — Phase 1 Codebase & UX Audit

> **Audit Date:** 2026-12-31  
> **Phase:** `RD-1` (Codebase & UX Audit)  
> **Status:** Complete  
> **Sources Verified:** `frontend/src/*`, `frontend/package.json`, `backend/config/urls.py`, `backend/apps/accounts/migrations/0002`–`0014`

---

## 1. Baseline Build & Lint Health

Verified in `frontend/` prior to any redesign edits:
- **`npm run lint` (`oxlint`):** Exit code `0` — **0 errors, 24 warnings** (all `react/set-state-in-effect` across 31 files).
- **`npm run build` (`tsc -b && vite build`):** Exit code `0` — **43 modules transformed in 2.08s** (`index.js` 626.19 kB, `index.css` 83.32 kB; note Vite chunk-size warning >500 kB, opportunity for lazy-loading in Phase 2/5).
- **E2E Suite (`frontend/e2e/`):** `workflow.spec.ts`, `user-acceptance.spec.ts` exist as regression safety nets.

---

## 2. Frontend Architecture & Shell Audit

### 2.1 Navigation & Routing (`frontend/src/App.tsx`)
- **Pattern:** State-driven navigation (`activePage` string state, no `react-router-dom`).
- **Context Persistence:** `sessionStorage` stores `bsk-active-organization` and `bsk-active-project:<orgId>`.
- **Current UX Pain Points:**
  1. **Flat 4-group sidebar (`WORKSPACE`, `DELIVERY`, `RESOURCES`, `MANAGEMENT`):** 15 items total; mirrors database modules rather than construction workflows.
  2. **No Mobile Bottom Navigation:** On mobile (`<= 960px`), users must open a hamburger drawer (`isSidebarOpen`) to switch modules, with no persistent quick actions or bottom bar.
  3. **Generic `OverviewDashboard`:** All roles with `projects-view` or `reports-view` land on the same dashboard regardless of whether they are a Site Supervisor, Procurement Officer, Finance Officer, or Executive.
  4. **No Universal `My Work` Queue:** Pending tasks, site reports, material requests, inspections, and approvals are scattered across 6+ separate pages.
  5. **Dead Nav Item (`Administration`):** Present in `navigationGroups` (`users-manage`, `roles-manage`, `organizations-manage`), but renders the `WORKFLOW INTEGRATION PENDING` placeholder.

### 2.2 Styling & Theme Audit (`frontend/src/theme.ts`, `frontend/src/index.css`)
- **Theme Default:** `getInitialTheme()` in `theme.ts` currently defaults to **`dark`** (`color-scheme: dark`). Light mode exists under `:root[data-theme='light']`.
- **CSS Structure:** `index.css` is **4,860 lines** in a single file mixing design tokens, layout shell, page-specific rules, and ~20 scattered `@media` breakpoints (`1150px`, `960px`, `900px`, `760px`, `720px`, `560px`, `520px`, `480px`).
- **Action for Phase 2:** Flip default theme to `'light'` for outdoor field legibility (keeping dark mode toggle), extract a clean `tokens.css` (Deep Navy primary + Construction Amber accent + standardized breakpoints), and modularize shell/component CSS.

### 2.3 Existing Reusable Components (`frontend/src/components/`)
| Component | Current Role | Redesign Disposition |
|---|---|---|
| `Icon.tsx` | Central SVG icon registry | **Keep & Extend** (add mobile nav/action icons as needed) |
| `ThemeToggle.tsx` | Dark/Light switcher | **Keep** (place in Desktop Topbar & Mobile Profile) |
| `Feedback.tsx` | `EmptyState`, `LoadingState` | **Evolve** into standard `EmptyState`, `LoadingState`, plus add `StatusBadge`, `ConfirmationDialog` |
| `FormField.tsx` | Accessible `<input>` wrapper | **Evolve** with `>= 44px` mobile touch targets and pair with `GuidedForm` / `BottomSheet` |
| `DetailModal.tsx` | Generic dialog with facts grid + Escape/backdrop close | **Evolve** into desktop `ContextPanel` / modal and mobile full-screen Level 3 detail view |

---

## 3. Page-by-Page & Workflow Migration Map

| Current Page (`App.tsx`) | Live APIs Consumed | Target Level & Destination | Redesign Priority |
|---|---|---|---|
| `LoginPage.tsx` | `/api/auth/token/` | Entry (preserved) | Keep auth contract; align visual tokens |
| `InvestorWorkspace.tsx` | `/api/investor-relations/access/`, investor endpoints | External Portal (preserved) | Keep gating & portal intact |
| `OverviewDashboard.tsx` | `/api/projects/`, `/api/site/`, `/api/reports/executive-summary/` | **Level 1: Role-Based `Home` + `My Work`** | **High (Phase 3)** — Replace generic dashboard |
| `ProjectsWorkspacePage.tsx` | `/api/projects/`, hierarchy/sites/team | **Level 2: `Project Workspace`** | **High (Phase 5)** — Persistent project container + Timeline |
| `PlanningPage.tsx` | `/api/projects/work-packages/`, `tasks/`, `milestones/` | **Level 2: `Project → Activities & Tasks` + Level 3 Task Detail** | **High (Phase 4/5)** — Separate Reported vs. Verified progress |
| `SiteOperationsPage.tsx` | `/api/site/reports/`, `activities/`, `attachments/`, `observations/`, `equipment-usage/`, `equipment-custody/`, `material-consumption/`, `/api/inventory/material-allocations/` | **Level 1 `Actions` + Level 2 `Daily Reports / Equipment / Issues` + Level 4 Guided Flows** | **Critical (Phase 4)** — Break 986-line page into guided mobile-first flows |
| `WorkforcePage.tsx` | `/api/workforce/workers/`, `attendance/`, `deployments/` | **Level 2: `Workforce` + Phase 4 `Start Workday / Attendance`** | **High (Phase 4)** — Tap-friendly check-in instead of table-first |
| `ContractorsPage.tsx` | `/api/projects/contractors/`, `contractor-assignments/`, `/api/contractors/contracts/`, `progress-submissions/` | **Level 2: `Contractors` + `My Work` (for contractor role)** | Medium (Phase 5) |
| `InventoryPage.tsx` | `/api/inventory/` (`materials`, `stock-locations`, `stock-balances`, `material-allocations`) | **Level 2: `Materials & Inventory` + Phase 4 `Material Usage`** | **High (Phase 4/5)** |
| `ProcurementPage.tsx` | `/api/procurement/` (`suppliers`, `material-requests`, `purchase-requests`, `purchase-orders`, `deliveries`) | **Level 2: `Procurement` + Phase 3 `Procurement Home`** | Medium (Phase 5) |
| `FinancePage.tsx` | `/api/finance/` (`budgets`, `expenses`, `payment-requests`, `approval-requests`, `approval-definitions`) | **Level 2: `Finance` + Phase 3 `Finance Home`** | Medium (Phase 5) |
| `ApprovalsPage.tsx` | `/api/finance/approval-requests/`, `/api/procurement/material-requests/`, `purchase-requests/` | **Level 1 `My Work` + Level 2 `Approvals` (`ApprovalCard`)** | **High (Phase 5)** — Decision-oriented cards |
| `GovernancePage.tsx` | `/api/issues/`, `/api/quality/` (`inspections`, `corrective-actions`) | **Level 2: `Quality & Issues` + Phase 4 `Report Issue`** | **High (Phase 4/5)** |
| `DocumentsPage.tsx` | `/api/documents/`, `/api/investor-relations/management/document-disclosures/` | **Level 2: `Documents`** | Low/Medium (Phase 5) |
| `ReportsPage.tsx` | `/api/reports/filter-options/`, `/api/reports/<type>/` | **Level 2: `Reports & Insights`** | Low/Medium (Phase 5) |
| `InvestorAnnouncementsPage.tsx` | `/api/investor-relations/` | **Level 2: `Investor Content`** | Low (Phase 5) |
| *(Placeholder)* `Administration` | None wired in frontend | **Gap (Documented)** | Verify/document in Phase 5 |

---

## 4. Verified Role & Permission Matrix (`backend/apps/accounts/migrations/0002`–`0014`)

Verified exact seeded roles and key permission grants:

1. **`super-administrator`**: All permissions (`PERMISSIONS` dict).
2. **`executive-management`**: `projects-view`, `projects-manage` (0011), `planning-view` (0008), `site-reports-review` (0009), `quality-view` (0010), `procurement-view`, `inventory-view`, `workforce-view`, `contractors-view`, `finance-view`, `payments-approve`, `budgets-approve`, `purchase-requests-approve`, `approvals-review`, `issues-view`, `documents-view`, `reports-view`, `audit-view`.
3. **`project-manager`**: `projects-view`, `projects-manage`, `planning-view`, `planning-manage`, `site-reports-review`, `workforce-view`, `workforce-manage`, `contractors-view`, `contractors-manage`, `procurement-view`, `procurement-manage` (0012), `inventory-view`, `finance-view`, `purchase-requests-submit`, `payments-submit`, `issues-view`, `issues-manage`, `quality-view`, `quality-manage`, `documents-view`, `documents-manage`, `reports-view`, `investor-updates-draft` (0014), `investor-relations-view` (0014).
4. **`site-engineer-supervisor`**: `projects-view`, `planning-view`, `site-reports-submit`, `materials-consumption-view/manage` (0005), `equipment-view/manage` (0004), `workforce-view`, `workforce-manage`, `contractors-view`, `materials-request`, `issues-view`, `issues-manage`, `quality-view`, `quality-manage`, `documents-view`, `documents-manage`.
5. **`procurement-officer`**: `projects-view`, `contractors-view`, `suppliers-manage`, `procurement-view`, `procurement-manage`, `purchase-requests-submit`, `goods-receive` (0006), `inventory-view`, `inventory-manage`, `materials-request`, `documents-view`, `documents-manage`, `reports-view`.
6. **`finance-officer`**: `projects-view`, `finance-view`, `finance-manage`, `payments-submit`, `documents-view`, `documents-manage`, `reports-view` *(note: `payments-approve`, `budgets-approve`, `approvals-review` were explicitly removed by migration `0013`)*.
7. **`contractor-subcontractor`**: `projects-view`, `planning-view`, `tasks-progress-submit`, `contractor-progress-submit` (0007), `contracts-view`, `issues-view`, `issues-manage`, `documents-view`, `documents-manage`.

---

## 5. Identified Gaps & Backend Dependencies

1. **`Administration` Module Gap:** `App.tsx` exposes `Administration` for `users-manage`, `roles-manage`, `organizations-manage`, but renders a placeholder. Needs decision in Phase 5 whether to wire a lightweight admin view or hide until backend/UI scope is ready.
2. **Aggregation Endpoints (`My Work` & `Timeline`):** No single `/my-work/` or `/timeline/` endpoint currently exists. Phase 3 & 5 will aggregate existing list endpoints client-side with `AbortController` and permission guards, keeping backend contracts untouched.
3. **Offline Sync & Voice-to-Report:** Not present in current frontend or backend; documented as post-Phase 6 roadmap items.
