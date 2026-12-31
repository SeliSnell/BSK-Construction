# BSK Construction Platform — UX/UI Redesign Master Tracker

## 1. Document Status

- **Source brief:** [Redesign-Brief.md](file:///c:/DEV/BSK-Construction/Redesign-Brief.md)
- **Brainstorming context:** [Redesign-Convo.md](file:///c:/DEV/BSK-Construction/Redesign-Convo.md)
- **Architecture source of truth:** [Redesign-Architecture.md](file:///c:/DEV/BSK-Construction/Redesign-Architecture.md)
- **Delivery source of truth:** [Redesign-Implementation-plan.md](file:///c:/DEV/BSK-Construction/Redesign-Implementation-plan.md)
- **Overall status:** Phases 1–5 Complete; Phase 6 Build/Lint Clean & E2E/Offline Specs Ready for Live Server Verification
- **Current phase:** Phase 6 — Polish, Accessibility & E2E Validation
- **Current task:** `RD-6-01`..`RD-6-03` Live browser & Playwright E2E run against running backend + frontend servers

---

## 2. How to Use This Tracker

Update this file as each task or phase progresses. Do not mark a phase complete until its exit criteria in [Redesign-Implementation-plan.md](file:///c:/DEV/BSK-Construction/Redesign-Implementation-plan.md) are verified.

### Status Legend
- `- [ ]` **Not Started**
- `- [~]` **In Progress**
- `- [x]` **Complete**
- `- [!]` **Blocked**
- `- [-]` **Deferred**

### Task Label Convention
- Format: `RD-<phase>-<sequence>` (e.g., `RD-2-03`)
- `RD-1`: Codebase & UX Audit
- `RD-2`: Design System & Application Shell
- `RD-3`: Personal Workspaces (`Home`, `My Work`, `Activity`)
- `RD-4`: Core Field Operations (Mobile-First Workflows)
- `RD-5`: Management & Project Workspace
- `RD-6`: Polish, Accessibility & E2E Validation

---

## 3. Master Phase Status

| Phase | Workstream | Status | Depends On | Primary Exit Result |
|---|---|---|---|---|
| RD-1 | Codebase & UX Audit | Complete | None | Complete UX audit & component/API migration map ([Redesign-Audit.md](file:///c:/DEV/BSK-Construction/Redesign-Audit.md)) |
| RD-2 | Design System & Application Shell | Complete | RD-1 | Light-first tokens, Desktop Command Centre & Mobile Field Assistant shells, ProjectSelector, Quick Actions |
| RD-3 | Personal Workspaces | Complete | RD-2 | Role-specific Home screens, universal `My Work` queue, Activity/Notifications |
| RD-4 | Core Field Operations | Complete | RD-2, RD-3 | Guided mobile-first Attendance, Daily Reports, Progress, Material/Equipment Usage, Issue Reporting |
| RD-5 | Management & Project Workspace | Complete | RD-2, RD-3 | 3-level Project Workspace, Activity Timeline, Decision Approvals, Procurement/Finance/Quality alignment |
| RD-6 | Polish, Accessibility & E2E Validation | In Progress | RD-4, RD-5 | `oxlint` & `tsc`/`vite build` clean; `redesign-responsive.spec.ts` & `Redesign-Offline-Roadmap.md` authored; awaiting live-server Playwright run |

---

## 4. Detailed Task Checklist

### Phase 1: Codebase & UX Audit (`RD-1`)
- [x] `RD-1-01` Audit all 16+ existing page components in `frontend/src/components/` and map each workflow to Level 1 / Level 2 / Level 3
- [x] `RD-1-02` Audit `frontend/src/index.css` (~4,860 lines) and `theme.ts` to catalog existing tokens vs. page-specific styles
- [x] `RD-1-03` Verify exact role-to-permission mappings across `backend/apps/accounts/migrations/` (`0002`–`0011`) and `App.tsx`
- [x] `RD-1-04` Document existing API endpoints used per workflow and identify any backend gaps (e.g., `Administration` module, timeline/my-work aggregation)
- [x] `RD-1-05` Finalize Component Migration Map & UX Audit summary

### Phase 2: Design System & Application Shell (`RD-2`)
- [x] `RD-2-01` Create modular design tokens (`tokens.css`) with Deep Navy primary, Construction Amber accent, soft off-white canvas, and **light theme as default** in `theme.ts` (preserving dark mode toggle)
- [x] `RD-2-02` Build core UI primitives (`StatusBadge`, `ProgressIndicator`, `ActionCard`, `BottomSheet`, `EmptyState`, `ConfirmationDialog`, `SearchAndFilter`)
- [x] `RD-2-03` Build Desktop Command Centre shell (`DesktopSidebar`, `Topbar`, breadcrumbs, `ProjectSelector`, `NotificationPanel`, `UserMenu`)
- [x] `RD-2-04` Build Mobile Field Assistant shell (`MobileBottomNav` with `Home`, `My Work`, `Actions`, `Activity`, `Profile` + mobile header project pill)
- [x] `RD-2-05` Implement role-aware `QuickActionMenu` / mobile `Actions` BottomSheet driven by live user `permissions`
- [x] `RD-2-06` Verify `LoginPage`, `InvestorWorkspace`, and existing `activePage` navigation compatibility inside the new shell

### Phase 3: Personal Workspaces (`RD-3`)
- [x] `RD-3-01` Implement role-based `Home` screen for `site-engineer-supervisor`
- [x] `RD-3-02` Implement role-based `Home` screen for `project-manager`
- [x] `RD-3-03` Implement role-based `Home` screen for `procurement-officer`
- [x] `RD-3-04` Implement role-based `Home` screen for `finance-officer`
- [x] `RD-3-05` Implement role-based `Home` screen for `executive-management` and `super-administrator`
- [x] `RD-3-06` Implement role-based `Home` screen for `contractor-subcontractor`
- [x] `RD-3-07` Build universal `My Work` aggregator (`Needs Attention`, `To Do`, `In Progress`, `Completed`) wired to live APIs
- [x] `RD-3-08` Build `Activity / Notifications` feed linking to Level 3 work items

### Phase 4: Core Field Operations (`RD-4`)
- [x] `RD-4-01` Redesign **Start Workday & Attendance** workflow (site check-in, crew attendance, today's activities; GPS/QR optional)
- [x] `RD-4-02` Build **Guided Daily Site Report** (`GuidedForm` wizard: Activities → Workforce → Materials & Equipment → Photos & Submit)
- [x] `RD-4-03` Build **Level 3 Activity Detail & Progress** view (distinct *Reported* vs. *Verified/Approved* progress, inline `EvidenceGallery`)
- [x] `RD-4-04` Build **Material Usage** quick flow (site-scoped material selector, unit auto-fill, stock warning, activity link)
- [x] `RD-4-05` Build **Equipment Usage** quick flow (equipment assignment, operator/duration logging, maintenance flag)
- [x] `RD-4-06` Build **Issue Reporting** quick flow (category chips, photo capture, short description, `Reported → Under Review → Assigned → Resolved` tracking)

### Phase 5: Management & Project Workspace (`RD-5`)
- [x] `RD-5-01` Implement unified **Level 2 Project Workspace** with persistent project context across all project sections
- [x] `RD-5-02` Build **Project Activity Timeline** from real operational records with *Reported / Verified / Approved* badges
- [x] `RD-5-03` Redesign **Approvals** (`ApprovalsPage`) around decision-oriented `ApprovalCard` (context, cost/quantities, evidence, history, `Approve / Reject / Request Changes`)
- [x] `RD-5-04` Align **Procurement & Inventory** workflows (`ResourceCard`, `ContextPanel`, request → PO → delivery → stock)
- [x] `RD-5-05` Align **Finance** workflows (budgets, expenses, payment requests) with new design system
- [x] `RD-5-06` Align **Quality, Issues & Risks, Documents, and Reports** with new components and Level 3 drawers
- [x] `RD-5-07` Address or document `Administration` (`users-manage`, `roles-manage`, `organizations-manage`) module status

### Phase 6: Polish, Accessibility & E2E Validation (`RD-6`)
- [~] `RD-6-01` Responsive QA across Mobile (`375×812`), Tablet (`768×1024`), and Desktop (`1440×900`) *(Playwright spec `e2e/redesign-responsive.spec.ts` authored; run against live servers)*
- [~] `RD-6-02` Role-by-role walkthrough using `seed_demo.py` accounts (all 7 internal roles + external investor)
- [~] `RD-6-03` Verify loading, empty, error, and validation states across all redesigned workflows
- [x] `RD-6-04` Run `npm run lint` (`oxlint`), `npm run build` (`tsc -b && vite build`), and author Playwright E2E redesign spec *(lint: 0 errors; build: 75 modules clean; Playwright live run pending server startup)*
- [x] `RD-6-05` Document Offline-First & Voice-Assisted Reporting readiness specification ([Redesign-Offline-Roadmap.md](file:///c:/DEV/BSK-Construction/Redesign-Offline-Roadmap.md))

---

## 5. Architecture & Decision Log

| Date | Decision | Rationale |
|---|---|---|
| 2026-12-31 | Light theme set as default (`theme.ts`) | Outdoor construction site readability; dark mode remains available via `ThemeToggle`. |
| 2026-12-31 | Preserve state-driven navigation & existing `/api/*` contracts | Avoids breaking MVP business logic or introducing unnecessary router/backend churn during UX pivot. |
| 2026-12-31 | Offline sync & voice-to-report scoped as future roadmap | Current MVP lacks IndexedDB queue and speech-to-text backend; UI will not claim unbuilt offline capabilities. |

---

## 6. Known Gaps & Backend Dependencies Log

- `Administration` nav item in `App.tsx` (`users-manage`, `roles-manage`, `organizations-manage`) currently renders a `WORKFLOW INTEGRATION PENDING` placeholder.
- `My Work` and `Project Activity Timeline` will initially aggregate existing `/api/*` endpoints client-side; if latency or pagination limits arise, a read-only backend aggregation endpoint should be evaluated.
