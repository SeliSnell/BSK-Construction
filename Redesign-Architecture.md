# BSK Construction Platform — UX/UI Redesign Architecture

> **Status:** Draft Architecture (Pre-Implementation)  
> **Scope:** Complete UX/UI transformation of the existing BSK City Construction Platform (Kpeve, Ghana)  
> **Sources of Truth:** Existing codebase (`frontend/`, `backend/`) + [Redesign-Brief.md](file:///c:/DEV/BSK-Construction/Redesign-Brief.md) + [Redesign-Convo.md](file:///c:/DEV/BSK-Construction/Redesign-Convo.md)

---

## 1. Purpose & Core Product Vision

BSK Construction is transitioning from a module-and-table-centric MVP into a **workflow-driven construction operations platform**. Rather than building one generic dashboard for all users, the redesigned frontend delivers **two complementary experiences** powered by the same backend, permissions, and data models:

1. **Desktop — Construction Operations Command Centre**  
   Designed for management, project managers, engineers, procurement officers, finance officers, and administrators. Focuses on multi-project oversight, approvals, resource/procurement/financial control, quality reviews, and operational decisions without forcing users to dig through dense tables.
2. **Mobile — Field Operations Assistant**  
   Intentionally designed for ordinary smartphones used on construction sites by site supervisors, field engineers, operators, and crew leads. Prioritizes large touch targets, minimal typing, guided step-by-step workflows, camera/photo evidence capture, and role-scoped quick actions—never a shrunken desktop UI.

---

## 2. Existing Codebase Reality & Preservation Boundaries

The existing MVP is already implemented and serves as the source of truth for business logic, data models, and API contracts:

### 2.1 Existing Technology Stack
- **Frontend (`frontend/`):** React 19, TypeScript, Vite 8, Tailwind CSS v4 (`@tailwindcss/vite`), `oxlint`, Playwright E2E (`e2e/workflow.spec.ts`, `e2e/user-acceptance.spec.ts`).
- **Routing & State:** State-driven workspace navigation in `frontend/src/App.tsx` (`activePage`, `activeOrganizationId`, `activeProjectId` persisted in `sessionStorage`), with no `react-router-dom` dependency.
- **Styling (`frontend/src/index.css`, `frontend/src/theme.ts`):** Currently defaults to `dark` mode via `getInitialTheme()` and contains ~4,860 lines of global CSS custom properties and component styles.
- **Backend (`backend/`):** Django + DRF with JWT authentication (`/api/auth/token/`, `/api/auth/token/refresh/`, `/api/auth/logout/`, `/api/auth/me/`) and 16 modular apps (`accounts`, `audit`, `contractors`, `core`, `documents`, `finance`, `inventory`, `investor_relations`, `issues`, `organizations`, `procurement`, `projects`, `quality`, `reporting`, `site_operations`, `workforce`).

### 2.2 Non-Negotiable Preservation Rules
1. **Preserve all working MVP functionality**—this is a UX/UI transformation, not a rewrite from scratch.
2. **No mock data**—every screen, counter, timeline item, and work queue item must come from live Django APIs.
3. **Preserve RBAC & permissions**—use existing `AccessPermission` codes and `RoleAssignment` scopes (organization-level and project-level) without inventing phantom roles.
4. **Preserve `InvestorWorkspace`**—external investor detection (`/api/investor-relations/access/`) and gating must remain intact.
5. **Preserve auditability & state boundaries**—never silently treat supervisor-reported progress or consumption as engineer-verified progress or approved financial expenditure.

---

## 3. UX Design Philosophy & Guiding Rule

Every redesigned screen and workflow must adhere to five principles:
1. **Action over information:** Surface what needs attention and what the user can do next before showing passive charts.
2. **Workflow before dashboards:** Organize around real construction activities (start workday, record progress, log material usage, report issue, approve request) rather than raw database CRUD.
3. **Minimum effort, maximum output:** Pre-fill project/site context, use sensible defaults, progressive disclosure, bottom sheets, and guided multi-step forms.
4. **Role-aware experiences:** Adapt navigation, home screens, and quick actions to the user's actual permissions.
5. **Simplicity without sacrificing control:** Keep the UI simple for field users while maintaining strict backend validation, approval chains, and audit trails.

**The Guiding Rule:** Every screen must clearly answer at least one of:
- *What is happening?*
- *What needs my attention?*
- *What should I do next?*

---

## 4. Visual Identity & Design Token System

### 4.1 Theme Strategy (Light-First Default)
- **Default Theme:** Switch `getInitialTheme()` in `frontend/src/theme.ts` to default to `'light'` for outdoor sunlight readability on construction sites, while preserving the `ThemeToggle` and `'dark'` mode support for desktop/office users.
- **CSS Modularization:** Refactor the monolithic `frontend/src/index.css` into structured layers (design tokens, base/typography, layout shell, reusable components, workflow-specific styles) using CSS custom properties and Tailwind v4 utilities.

### 4.2 Visual & Color Direction
- **Primary:** Deep Navy / Engineering Blue (authority, clarity, primary navigation/headers).
- **Accent:** Construction Amber / Warm Gold (`--accent`) for primary field CTAs, active highlights, and key actions.
- **Surfaces:** Soft grey / off-white app canvas (`--app-bg`), crisp white cards (`--panel-bg`) with subtle borders (`--line-soft`), avoiding heavy gradients or glassmorphism.
- **Semantic Status:** Natural green (verified/approved/completed), amber (pending/in-progress/warning), muted red (critical/delayed/rejected), engineering blue (submitted/informational).
- **Ergonomics:** Minimum `44px × 44px` touch targets on mobile, readable body typography (`>= 15px` for primary field inputs/labels), high contrast, and clear loading/empty/error states.

---

## 5. Three-Level Navigation & Dual-Shell Architecture

### 5.1 Three-Level Information Hierarchy
1. **Level 1 — Personal Workspace:** *"What is happening to me and what do I need to do?"*  
   Destinations: `Home`, `My Work`, `Activity / Notifications`, `Profile`.
2. **Level 2 — Project Workspace:** *"What is happening on this specific project or site?"*  
   Persistent project/site context across: `Project Overview`, `Activities & Tasks`, `Daily Site Reports`, `Workforce`, `Materials & Inventory`, `Equipment`, `Procurement`, `Quality & Inspections`, `Issues & Risks`, `Finance`, `Documents & Reports`, `Timeline`.
3. **Level 3 — Individual Work Item:** *"What do I need to know and do about this specific record?"*  
   Unified detail view (drawer/modal on desktop, full-screen view on mobile) showing: description, project/site, assigned people, status, evidence gallery, linked materials/equipment, audit/comment history, and primary actions.

### 5.2 Desktop Shell ("Command Centre")
- **Responsive Left Sidebar:** Brand mark (`BSK-Logo.png`), Organization switcher (when >1 org), role-filtered navigation groups, and user account card.
- **Context Topbar:** Breadcrumbs (`Workspace / Project / Section`), global **Project/Site Selector** (persisting across sections so users never re-select their project), contextual search, **Global Quick Action** trigger, Notification bell/panel, and ThemeToggle.
- **Main Canvas:** Clean action-oriented layout with optional contextual side panel for Level 3 item inspection.

### 5.3 Mobile Shell ("Field Operations Assistant")
- **Compact Mobile Header:** Current active project/site pill (tappable to switch via BottomSheet), notification indicator, and connectivity/status badge.
- **5-Item Bottom Navigation Bar:**
  1. **Home** (Role-based personal operational home)
  2. **My Work** (Prioritized personal work queue)
  3. **Actions** (Prominent center button opening a role-aware `BottomSheet` of field actions)
  4. **Activity** (Chronological updates, submissions, and notifications)
  5. **Profile** (Account, organization, theme, attendance/clock-in status, sign out)
- **Guided Full-Screen Flows:** Multi-step field workflows (e.g., Daily Site Report, Material Usage, Issue Reporting) open as focused full-screen guided flows on mobile to eliminate nested modals and tiny scroll areas.

---

## 6. Role-Based Experiences & Permission Mapping

Navigation, Home screens, and the mobile `Actions` sheet are driven by the user's live `permissions` set from `/api/auth/me/`, mapped to the actual seeded roles in `backend/apps/accounts`:

| Seeded Role (`code`) | Primary Workspace Focus | Home Screen Priorities | Mobile `Actions` Sheet Items |
|---|---|---|---|
| `site-engineer-supervisor` | Field Execution (Mobile-first) | Assigned site, clock-in/attendance status, today's activities, workforce present, material availability, pending daily reports, open site issues | Clock In / Out, Record Progress, Submit Daily Report, Record Material Usage, Record Equipment Usage, Report Issue |
| `project-manager` | Execution, Quality & Control | Assigned projects health, activities needing review, pending site reports, inspection requests, delayed tasks, pending approvals | Assign Activity, Review Site Report, Inspect Work, Approve Request, Report Issue |
| `procurement-officer` | Supply, Stock & Equipment | Pending material requests, purchase requests, expected deliveries, low-stock alerts, equipment allocation | Create Purchase Request, Receive Delivery, Issue Materials, Register Equipment |
| `finance-officer` | Cost Control & Payments | Pending payment requests, project expenditure vs. budget, procurement commitments, financial exceptions | Review Expense, Submit/Review Payment, View Project Costs |
| `executive-management` | Portfolio Health & Decisions | Overall project health, progress vs. schedule, budget utilization, critical delays, pending high-level approvals | Review Approval, View Project Timeline, View Executive Report |
| `contractor-subcontractor` | Assigned Work & Claims | Assigned work packages/tasks, progress claim status, open site issues | Submit Task Progress, Submit Progress Claim, Report Issue |
| `super-administrator` | Platform & Governance | System-wide workspace health, user/role administration, cross-project oversight | All authorized operational & administrative actions |
| *(External)* `InvestorWorkspace` | Investor Transparency | Preserved dedicated `InvestorWorkspace` experience via `/api/investor-relations/access/` | N/A (Dedicated external portal) |

> **Note:** Users holding custom roles or multiple role assignments receive the union of their authorized permissions in the active organization/project scope.

---

## 7. Universal "My Work" & Project Activity Timeline

### 7.1 Universal "My Work" Aggregator
Instead of forcing users to check 5 modules for pending responsibilities, `My Work` aggregates actionable records from existing APIs based on user permissions:
- **Buckets:** `Needs Attention` (overdue, returned reports, critical issues, pending approvals), `To Do` (assigned tasks, scheduled inspections, due reports), `In Progress` (draft reports, active tasks), `Completed` (recently finished/approved items).
- **Data Sources (Existing APIs):**
  - `/api/projects/` (tasks & milestones)
  - `/api/site/` (draft/returned/submitted site reports)
  - `/api/procurement/` (material requests, purchase requests, pending deliveries)
  - `/api/finance/` (approval requests, payment requests)
  - `/api/quality/` (inspections, corrective actions)
  - `/api/issues/` (assigned/open issues)
- **Implementation Strategy:** Start with parallel, permission-gated client-side aggregation using `apiList` with `AbortController` and caching; if payload volume or latency warrants it later, introduce a dedicated read-only `/api/projects/<id>/my-work/` aggregation endpoint without duplicating models.

### 7.2 Project Activity Timeline
A chronological feed inside the **Project Workspace** showing real operational events (clock-ins, site report submissions/reviews, material issues/consumptions, deliveries received, inspections, issues reported, approvals granted, milestones achieved).
- **Integrity Rule:** Never fabricate events. Every timeline entry links directly to its underlying Level 3 record and clearly badges whether the event is **Reported**, **Verified**, or **Approved**.

---

## 8. Core Field & Management Workflows

All field and decision workflows follow a consistent 5-step interaction pattern:  
**`Select → Enter Information → Review → Submit → Receive Confirmation`**

1. **Starting the Workday & Attendance:** Supervisor sees assigned site → clocks in / records crew attendance (`/api/site/` `AttendanceRecord` & `WorkforceDeployment`) → views today's assigned activities. GPS/QR is optional enhancement, never a hard blocker when connectivity/permissions fail.
2. **Guided Daily Site Reporting:** Step-by-step wizard (`Activities & Progress` → `Workforce` → `Materials & Equipment` → `Photos, Challenges & Submit`) building and submitting `/api/site/` `SiteReport`, `SiteReportActivity`, and `SiteReportAttachment` without exposing raw multi-tab forms.
3. **Activity Progress Updates:** Level 3 Task/Activity detail view separating **Reported Progress** (supervisor/contractor) from **Verified/Approved Progress** (engineer/PM).
4. **Material Usage (Quick Flow):** Select material available at project/site → enter quantity (auto-populated unit) → link to activity → submit (`MaterialConsumption` / `inventory` service), respecting stock validation rules.
5. **Equipment Usage:** Select equipment → assign operator / log operating hours → flag maintenance or issues (`EquipmentCustody` / `EquipmentUsage`).
6. **Issue Reporting:** Category chips (Material shortage, Equipment failure, Safety concern, Work obstruction, Quality problem, Site condition) → photo capture → short description → submit (`SiteObservation` / `Issue`), tracking `Reported → Under Review → Assigned → Resolved`.
7. **Decision-Oriented Approvals:** Approval cards showing *what* is requested, *who* requested it, *project/site*, *reason*, *quantities/cost*, *evidence*, and *history* with clear `Approve` / `Reject` / `Request Changes` actions.

### 8.1 Planned / Future Capabilities (Honest Scope)
- **Offline-First Sync & Voice-Assisted Reporting:** Identified in the redesign vision as high-value field enhancements. Because the current MVP does not have IndexedDB queuing, background sync, or speech-to-text transcription endpoints, these are **architecturally accommodated** (clean form state separation, idempotent submission patterns) but **explicitly marked as future phases**—not claimed as delivered in the UI.

---

## 9. Reusable Component System

To eliminate inconsistent per-page UIs, the redesign standardizes on a compact, composable component library under `frontend/src/components/ui/` and `frontend/src/components/shell/`:

- **Shell & Navigation:** `ApplicationShell`, `DesktopSidebar`, `MobileBottomNav`, `ProjectSelector`, `UserMenu`, `NotificationPanel`, `BottomSheet`, `QuickActionMenu`
- **Cards & Lists:** `ActionCard`, `ActivityCard`, `WorkItemCard`, `ApprovalCard`, `ResourceCard`, `TimelineItem`
- **Status & Feedback:** `StatusBadge`, `ProgressIndicator`, `EmptyState`, `ConfirmationDialog` (evolving `Feedback.tsx`)
- **Forms & Detail:** `GuidedForm`, `EvidenceGallery`, `SearchAndFilter`, `ContextPanel` (evolving `FormField.tsx` and `DetailModal.tsx`)
