# BSK Construction Platform — UX/UI Redesign Implementation Plan

> **Architecture Reference:** [Redesign-Architecture.md](file:///c:/DEV/BSK-Construction/Redesign-Architecture.md)  
> **Progress Tracker:** [Redesign-Master-Tracker.md](file:///c:/DEV/BSK-Construction/Redesign-Master-Tracker.md)  
> **Strategy:** Incremental, phase-gated transformation preserving the live MVP and passing E2E/build checks at every milestone.

---

## 1. Delivery Principles

1. **Incremental over Big-Bang:** Build the foundation (tokens, shell, navigation) first, then personal workspaces, then field workflows, then management operations.
2. **Real Data Only:** Every redesigned view connects to existing Django REST endpoints (`/api/auth/`, `/api/projects/`, `/api/site/`, `/api/workforce/`, `/api/procurement/`, `/api/inventory/`, `/api/finance/`, `/api/issues/`, `/api/quality/`, `/api/documents/`, `/api/reports/`).
3. **Continuous Verification:** After each phase, run `npm run build` (`tsc -b && vite build`), `npm run lint` (`oxlint`), and relevant Playwright E2E specs (`e2e/workflow.spec.ts`, `e2e/user-acceptance.spec.ts`) across desktop and mobile viewports.
4. **No Broken Routes or Dead Buttons:** Keep all existing `activePage` destinations reachable while transitioning users into the new 3-level hierarchy.

---

## 2. Phase Breakdown

### Phase 1: Codebase & UX Audit
**Goal:** Establish a complete inventory of existing pages, API calls, permissions, CSS, and mobile pain points before writing shell/UI code.
- **Activities:**
  - Audit all 16+ page components in `frontend/src/components/` and map every existing workflow to the new Level 1 / Level 2 / Level 3 structure.
  - Audit `frontend/src/index.css` (~4,860 lines) to separate core tokens from legacy page-specific rules.
  - Audit `App.tsx` permission checks against `backend/apps/accounts/migrations/` (`0002` through `0011`) to confirm exact role-to-permission mappings, including the `Administration` placeholder gap.
  - Produce a concise UX Audit & Component Migration Map.
- **Exit Criteria:** Audit complete; every existing feature mapped to a target destination with zero unmapped MVP capabilities.

### Phase 2: Design System & Application Shell
**Goal:** Establish the new visual identity, responsive dual-shell (Desktop Command Centre + Mobile Field Assistant), and persistent project context.
- **Activities:**
  - Introduce structured design tokens (`tokens.css`) with **light theme as default** (`theme.ts`) and deep navy + construction amber palette, while preserving dark mode toggle.
  - Build core UI primitives: `StatusBadge`, `ProgressIndicator`, `ActionCard`, `BottomSheet`, `EmptyState`, `ConfirmationDialog`.
  - Build `ApplicationShell` with `DesktopSidebar`, `Topbar` (breadcrumbs, `ProjectSelector`, global quick actions, `NotificationPanel`, `UserMenu`), and `MobileBottomNav` (`Home`, `My Work`, `Actions`, `Activity`, `Profile`).
  - Implement role-aware `QuickActionMenu` / mobile `Actions` BottomSheet driven by user `permissions`.
  - Preserve `InvestorWorkspace` and `LoginPage` integration cleanly.
- **Exit Criteria:** Users can log in on desktop and mobile, switch organizations/projects seamlessly, open role-aware quick actions, and navigate all existing modules through the new shell.

### Phase 3: Personal Workspaces (`Home`, `My Work`, `Activity`)
**Goal:** Replace the generic `OverviewDashboard` with role-specific Home screens and a universal `My Work` queue.
- **Activities:**
  - Implement role-aware **Home** experiences for:
    - Site Engineer / Site Supervisor (assigned site, attendance/clock-in status, today's activities, quick actions)
    - Project Manager (project health, pending site reports, inspections, approvals, delays)
    - Procurement Officer (material requests, deliveries, low-stock alerts)
    - Finance Officer (pending payments/approvals, budget utilization)
    - Executive Management (portfolio health, milestones, critical exceptions)
    - Contractor / Subcontractor (assigned tasks, progress claims, issues)
  - Build **My Work** (`Needs Attention`, `To Do`, `In Progress`, `Completed`) aggregating live items from tasks, site reports, material/purchase requests, approvals, inspections, and issues.
  - Build **Activity / Notifications** view surfacing actionable updates linked to Level 3 records.
- **Exit Criteria:** Every seeded role lands on a tailored Home screen and sees a live, actionable `My Work` queue with zero mock data.

### Phase 4: Core Field Operations (Mobile-First Workflows)
**Goal:** Transform daily site workflows into fast, guided, smartphone-friendly experiences.
- **Activities:**
  - **Workday Start & Attendance:** Streamlined supervisor check-in and crew attendance flow (`/api/site/`).
  - **Guided Daily Site Report:** Multi-step `GuidedForm` (`Activities → Workforce → Materials & Equipment → Photos & Submit`) with sensible defaults and pre-filled project/date context.
  - **Activity Detail & Progress (Level 3):** Clear separation between *Reported Progress* and *Verified/Approved Progress*, inline evidence upload, and quick issue reporting.
  - **Material Usage Quick Flow:** Fast material selector scoped to site/project inventory, unit auto-fill, stock warning, and activity linkage.
  - **Equipment Usage Quick Flow:** Equipment selection, operator/duration logging, and maintenance issue flagging.
  - **Issue Reporting Quick Flow:** Category chips, camera/photo attachment, short description, and status tracking (`Reported → Under Review → Assigned → Resolved`).
- **Exit Criteria:** A site supervisor can complete clock-in, progress update, material usage, issue report, and daily site report on a `375px` mobile viewport with `>= 44px` touch targets and minimal typing.

### Phase 5: Management & Project Workspace
**Goal:** Elevate Project Workspaces, Approvals, Procurement, Inventory, Finance, Quality, and Reporting into cohesive Level 2 & Level 3 operational tools.
- **Activities:**
  - **Project Workspace (Level 2):** Unified project container with persistent project context across Overview, Activities, Daily Reports, Workforce, Materials, Equipment, Procurement, Quality/Issues, Finance, Documents, and **Project Activity Timeline**.
  - **Project Activity Timeline:** Chronological feed of real project events linking to Level 3 records with *Reported / Verified / Approved* badges.
  - **Decision-Oriented Approvals (`ApprovalsPage`):** Redesign around `ApprovalCard` (what, who, project, reason, cost/quantities, evidence, history, `Approve / Reject / Request Changes`).
  - **Procurement, Inventory & Finance:** Streamline request → PO → delivery → stock → payment flows using consistent `ResourceCard`, `SearchAndFilter`, and `ContextPanel` patterns.
  - **Quality, Issues & Reports:** Align inspections, corrective actions, risk/issue drawers, and reporting exports with the new design system.
  - **Administration Gap Check:** Document or wire remaining `Administration` (`users-manage`, `roles-manage`, `organizations-manage`) screen status cleanly without leaving dead placeholders.
- **Exit Criteria:** All desktop management workflows operate within the unified 3-level hierarchy with consistent components and preserved backend rules.

### Phase 6: Polish, Accessibility & E2E Validation
**Goal:** Verify responsiveness, accessibility, role-by-role integrity, and regression safety across the entire platform.
- **Activities:**
  - Responsive QA across Mobile (`375×812`), Tablet (`768×1024`), and Desktop (`1440×900`).
  - Role-by-role walkthrough using seeded demo accounts (`seed_demo.py`) for all 7 internal roles + investor portal.
  - Verify loading, empty, error, and form validation states on every redesigned screen.
  - Run `npm run lint`, `npm run build`, and Playwright E2E suite (`workflow.spec.ts`, `user-acceptance.spec.ts`, plus new mobile/redesign specs).
  - Document offline-first readiness roadmap (IndexedDB queue, conflict handling, sync status UI) as a clear next-stage specification.
- **Exit Criteria:** Zero TypeScript/lint errors, all Playwright E2E tests pass, and all existing MVP workflows verified intact.

---

## 3. Risks & Mitigations

| Risk | Mitigation |
|---|---|
| Breaking existing MVP API contracts or `e2e` tests | Keep `api.ts` and backend serializers intact; run existing Playwright specs after each major phase. |
| Client-side `My Work` aggregation causing too many parallel requests | Scope queries strictly by user permissions and active project/org; use `AbortController` and consider a lightweight backend summary endpoint if needed. |
| `index.css` refactor causing unintended visual regressions | Extract tokens and new shell classes cleanly with scoped prefixes before retiring legacy CSS classes page-by-page. |
| Scope creep into unbuilt backend features (offline sync, AI voice-to-report) | Treat offline sync and voice transcription as documented future phases; never fake them in the UI. |
