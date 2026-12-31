# BSK City Construction & Project Management Platform

## 1. Purpose

This document defines the authoritative technical architecture for the BSK City Construction & Project Management Platform. It is derived from `bsk.prompt.md` and should be updated when architecture decisions change.

The platform manages construction operations from planning through handover. It does not manage property sales, rentals, tenants, rent collection, or estate customer relationships.

## 2. Architectural Goals

- Provide a secure, centralized construction operations system.
- Connect projects, field work, procurement, finance, documents, approvals, and reporting.
- Enforce access control at the backend for every protected action.
- Keep the system maintainable and modular without creating unnecessary services.
- Support desktop, tablet, and mobile browsers.
- Use real database records for dashboards and reports.
- Clearly separate verified business data from identifiable demonstration data.
- Avoid claims about offline synchronization until it is implemented and tested.

## 3. Recommended Technology

### Backend

- Python
- Django
- Django REST Framework
- PostgreSQL
- Redis
- Celery
- Django Channels only when real-time updates become a demonstrated requirement
- JWT-compatible token authentication or Django REST Framework token authentication initially

### Frontend

- React
- Vite
- Tailwind CSS
- Reusable component-based architecture
- A charting library for approved dashboards and reports

### Infrastructure

- Docker
- Docker Compose
- Environment-based configuration
- Persistent PostgreSQL storage
- Redis
- Celery worker
- Database migrations
- Media and static-file handling
- Production deployment configuration

## 4. System Overview

```text
React / Vite / Tailwind
        |
        | REST APIs
        v
Django / Django REST Framework
        |
        +-- Authentication and RBAC
        +-- Domain services and validation
        +-- Document and media handling
        +-- Approval workflows
        +-- Audit logging
        +-- Reporting and exports
        |
        +--> PostgreSQL
        +--> Redis
        +--> Celery
        +--> Object or document storage
```

Use a modular Django application structure with shared infrastructure for authentication, permissions, audit logging, pagination, API responses, file handling, and configuration.

## 5. Suggested Backend Structure

```text
backend/
  config/
  apps/
    accounts/
    organizations/
    development/
    projects/
    planning/
    tasks/
    site_operations/
    workforce/
    contractors/
    procurement/
    inventory/
    finance/
    approvals/
    issues/
    quality/
    documents/
    reporting/
    audit/
  tests/
```

Applications should be combined if they are too small or tightly coupled. Suggested domain boundaries:

- `accounts`: users, identities, authentication, and assigned roles
- `organizations`: company settings, departments, locations, and organizational structure
- `development`: development phases and the BSK City hierarchy
- `projects`: project definitions, workspaces, teams, and project status
- `planning`: work breakdown structures, work packages, schedules, milestones, and dependencies
- `tasks`: assignments and task progress
- `site_operations`: daily reports, attendance, equipment, observations, and progress evidence
- `workforce`: workers and labour records
- `contractors`: contractor companies, contracts, assignments, performance, and submissions
- `procurement`: suppliers, material requests, purchase requests, purchase orders, and receipts
- `inventory`: catalogue, stock locations, balances, movements, allocations, and consumption
- `finance`: budgets, categories, expenses, revisions, payment requests, and financial summaries
- `approvals`: configurable approval definitions, requests, decisions, and history
- `issues`: issues and risks
- `quality`: inspections, quality observations, corrective actions, and safety observations
- `documents`: metadata, categorization, versions, access, and file storage
- `reporting`: queried aggregates, report definitions, and exports
- `audit`: append-oriented security and change history

No domain should bypass backend permission checks or write financial or status records without proper validation.

## 6. Suggested Frontend Structure

```text
frontend/
  src/
    app/
    layouts/
    routing/
    features/
      overview/
      projects/
      planning/
      site-operations/
      workforce/
      contractors/
      procurement/
      inventory/
      finance/
      issues/
      documents/
      reports/
      approvals/
      administration/
    components/
      ui/
      charts/
      tables/
      forms/
      file-upload/
    services/
    hooks/
    stores/
    types/
    utils/
  tests/
```

### Navigation

Use a persistent responsive sidebar:

1. Overview
2. Projects
3. Planning & Schedule
4. Site Operations
5. Workforce
6. Contractors
7. Procurement
8. Inventory
9. Finance
10. Issues & Risks
11. Documents
12. Reports
13. Approvals
14. Administration

Navigation and data actions must be restricted by backend permissions. The frontend hides unavailable actions as usability, but never as security.

Use one role-based frontend application for internal users. Roles receive tailored navigation, dashboards, and workflows within this shared application. A separate contractor portal may be considered later only if validated UX or isolation needs justify the additional surface.

### UI Principles

- Deep charcoal and dark slate surfaces
- Restrained amber or orange accents
- Clear typography and strong information hierarchy
- Responsive tables and forms
- Explicit loading, empty, validation, and error states
- Mobile-appropriate site operation workflows
- Real values only from application data
- Synthetic records clearly marked as demonstration data

### Dashboard Visual Reference

The user-provided construction dashboard image is a visual reference for the interface direction, not a source of business data or a fixed screen specification. The initial dashboard design should draw on its:

- Branded, dark navy sidebar with clear icon-and-label navigation
- Charcoal operational workspace with strong contrast and compact information density
- Subtle construction imagery used as context, not as a distraction from operational data
- At-a-glance project indicators, project overview table, progress visualization, and recent activity
- Contextual quick actions and upcoming milestone summaries
- Clear status colors for on-track, in-progress, at-risk, and pending work

Adapt the composition to each user's role and viewport. Project names, values, percentages, dates, and activity shown in the reference image must not be copied as real BSK City records. Dashboard metrics must come from authorized application data; any synthetic examples must be clearly identified as demo data.

## 7. Core Data Model

The following are core entities and their primary relationships.

### Organization

- `Organization`
- `Department`
- `Location`
- `User`
- `Role`
- `AccessPermission`
- `RoleAssignment`

### Development and Project Hierarchy

- `Development` → `DevelopmentPhase` → `Project` → `WorkPackage` → `Task`
- `ProjectTeamMember`
- `ProjectContractor`
- `Milestone`
- `TaskDependency`

Key project fields include code, name, description, category, phase, location, project manager, dates, status, priority, approved budget, and completion details.

### Initial Project Categories

Project categories must be configurable. The following baseline categories are proposed for the initial MVP:

- Infrastructure
- Road construction
- Residential construction
- Commercial construction
- Utilities
- Landscaping
- Site development
- Other development works

These categories are planning defaults derived from the master brief, not confirmed BSK City project records. Administrators must be able to add, rename, deactivate, or reclassify categories without changing application code.

### Planning and Site Operations

- `ScheduleItem`
- `DailySiteReport`
- `SiteReportActivity`
- `WorkforceDeployment`
- `EquipmentUsage`
- `MaterialConsumption`
- `SiteReportAttachment`
- `SiteObservation`

### Workforce and Contractors

- `Worker`
- `Contractor`
- `Contract`
- `ContractorAssignment`
- `AttendanceRecord`
- `ContractorProgressSubmission`

### Procurement and Inventory

- `Supplier`
- `Material`
- `MaterialRequest`
- `MaterialRequestLine`
- `PurchaseRequest`
- `PurchaseOrder`
- `PurchaseOrderLine`
- `Delivery`
- `GoodsReceivedLine`
- `StockLocation`
- `StockMovement`
- `MaterialAllocation`
- `StockBalance`

The initial supplier and material catalogues are organization-scoped. A material has a unit of measure, optional category and default supplier, GHS unit cost, and reorder threshold. Supplier references must belong to the same organization as the material. Stock locations are organization-scoped and may optionally be tied to one project. Stock movements form an append-only ledger; balances are maintained per material and location. Confirmed goods receipts add accepted quantities to a selected location, transfers move existing stock between locations, and adjustments require a reason or reference. Project allocations transfer stock into a project location, and site consumption is charged against an allocation. Negative balances are rejected.

### Finance

- `ProjectBudget`
- `BudgetCategory`
- `BudgetLine`
- `BudgetRevision`
- `Expense`
- `PaymentRequest`
- `ContractorPayment`

### Governance and Quality

- `ApprovalDefinition`
- `ApprovalRequest`
- `ApprovalDecision`
- `Issue`
- `Risk`
- `QualityInspection`
- `CorrectiveAction`

### Documents and Audit

- `Document`
- `DocumentVersion`
- `DocumentCategory`
- `AuditLog`

## 8. Important Relationships

- One development contains many development phases.
- One phase contains many projects.
- A project belongs to one development phase and may have many work packages.
- A work package contains tasks and activities.
- Tasks may depend on one or more other tasks.
- Project members and contractors are assigned through explicit membership records.
- Site reports belong to a project and may include task, activity, workforce, equipment, material, issue, and document references.
- Equipment usage is recorded per project and date, with an equipment label, optional identifier, operating hours, and optional operator; it may reference a same-project, same-day draft site report.
- Material allocations transfer stock from an organization or same-project location into a project stock location and track the remaining allocated quantity; they may reference an approved purchase-request line. New material-consumption records link to an allocation and same-project draft site report/work package/task context, then create a stock consumption movement and decrement both the allocation remainder and location balance. Stock-linked consumption records are immutable so the ledger stays consistent.
- Suppliers belong to an organization and may be referenced as a material's default supplier; materials are organization-scoped catalogue items with unit, optional category, GHS unit cost, and a reorder threshold. Catalogue records do not imply stock on hand.
- Material requests belong to a project and requester, may reference a work package and task, and contain one or more catalogue material lines with requested quantities. Material name and unit are snapshotted on each line. Requests move through draft, submitted, approved, or returned states; procurement review is a P4 baseline and configurable approval routing remains later work.
- A purchase request is created from one approved material request and snapshots its requested items and current catalogue estimate. It follows draft, submitted, approved, or returned status. Purchase orders reference an approved purchase request, a same-organization supplier, and one or more requested lines; multiple orders may split quantities, but the combined active order quantity cannot exceed the approved request. Deliveries reference issued purchase orders and record goods received against order lines, with accepted and rejected quantities, receiver, timestamp, and audit history. Multiple partial deliveries are allowed, but confirmed quantities cannot exceed ordered quantities. Confirming a delivery adds accepted quantities to its stock location through receipt movements; rejected goods remain in the receipt record and do not increase stock.
- Site report attachments store photographs and supporting documents under opaque storage names; only report-authorized users can retrieve them through the API.
- Site observations record quality, safety, and site-issue categories against a report, with severity, ownership, due date, and resolution tracking; issue-category observations are the field-level issue workflow, separate from the broader Phase 6 issue/risk register.
- Quality inspections are project-level quality or safety records with an inspection date, scope, findings, outcome, and inspector attribution; optional work-package and task links must belong to the same project. These formal inspections remain separate from report-linked site observations.
- Corrective actions belong to a project and reference exactly one source issue, quality inspection, or site observation; source records cannot be deleted while referenced. They support an assignee, due date, open/in-progress/resolved follow-up, and resolution attribution; resolving an action requires a resolution note.
- Material requests trace through purchase-request lines, purchase orders, deliveries, goods received records, optional allocations, and stock-linked site consumption.
- Budgets and expenditure belong to a project and, where applicable, a budget category.
- Approval requests reference a source record and retain decision history.
- Documents belong to a project, use an organization-scoped category, and may reference a work package or task in that same project. Each uploaded file is an immutable version stored under an opaque name; project-scoped document permissions control metadata access and downloads. Links to contractor, procurement, and finance records remain future extensions.
- Audit logs record important create, update, status, permission, and approval actions.
- Financial summaries count approved expenses and recorded contractor payments as recorded expenditure. Approved-but-unpaid payment requests reserve budget separately; utilization and remaining budget include approved expenses plus approved or paid payment requests against the current approved budget.

`AuditLog` is an append-only event record containing the actor, action, entity type and ID, organization/project scope, timestamp, summary, and safe metadata. Existing organization, department, role, permission, and assignment admin changes are recorded with changed field names only, not field values. Future domain services must explicitly record status and approval actions through the shared audit helper; credentials and full request payloads must not be stored. Audit viewing is read-only and filtered by active `audit-view` grants at organization or matching project scope; superusers may view all events.

## 9. Role-Based Access Control

The initial roles are:

- Super Administrator
- Executive Management
- Project Manager
- Site Engineer / Site Supervisor
- Procurement Officer
- Finance Officer
- Contractor / Subcontractor
- Configurable Other Personnel

Authorization should combine:

- User role
- Permission
- Organization scope
- Project membership
- Record ownership or assignment
- Department or operational scope when confirmed requirements call for it; the initial implementation supports organization and project scopes

Contractors must not receive organization-wide access through generic role membership. Their access must be limited to projects and records in their assignments.

Financial permissions must be explicit and separate from normal project management permissions.

Every protected API endpoint must use a backend permission class or equivalent authorization guard.

The initial backend stores configurable role templates and permission grants, plus user role assignments scoped to an organization and optionally a project. Baseline permissions and role templates are seeded through a migration and can be managed through Django admin. Permission checks read current active assignments from the database, and project querysets are filtered by those grants. The authenticated user profile exposes only the current user's active role assignments and permission codes as frontend navigation hints; backend permission checks remain authoritative.

The initial authorization utilities enforce organization and project scope; department-specific scopes and record-ownership rules require domain-specific implementation as those workflows are introduced. The project domain is introduced in Phase 2. Until then, `RoleAssignment.project_id` is a UUID scope reference without a database foreign key and is not exposed for editing in Django admin. Phase 2 must convert it to a `Project` foreign key and validate that the assigned project belongs to the same organization before project-scoped assignments are operationally managed.

### Initial MVP Permission Matrix

Permissions are denied unless the role is explicitly granted for the relevant organization or project scope.

| Capability | Super Administrator | Executive Management | Project Manager | Site Engineer / Supervisor | Procurement Officer | Finance Officer | Contractor / Subcontractor | Other Personnel |
|---|---|---|---|---|---|---|---|---|
| Manage users and roles | Full | None | None | None | None | None | None | Configurable |
| View organization settings | Full | Read | Assigned scope | Assigned scope | Assigned scope | Assigned scope | None | Configurable |
| View audit logs | Full | Approved audit summaries | Project audit where permitted | None | Procurement audit where permitted | Financial audit where permitted | None | Configurable |
| View all projects | Full | Full | Assigned projects | Assigned projects | Assigned procurement projects | Assigned financial projects | Assigned contracts/projects only | Configurable |
| Create or edit projects | Full | Approve only | Assigned projects | None | None | None | None | Configurable |
| Manage work packages and tasks | Full | Read | Assigned projects | Assigned activities | Read where relevant | Read budget context | Assigned work packages/tasks | Configurable |
| Submit site reports | Full | None | Review | Submit for assigned sites | None | None | Submit assigned progress | Configurable |
| Review site reports | Full | Read | Full for assigned projects | Assigned reports | Read consumption context | None | None | Configurable |
| Record attendance and workforce deployment | Full | Read | Assigned projects | Assigned projects | Read | None | Assigned workforce only | Configurable |
| Manage contractors | Full | Read | Assign/review in assigned projects | View assigned contractors | Supplier coordination | Payment context | View self only | Configurable |
| Manage supplier catalogue | Full | Read | Read | Read | Full | Read | View assigned supplier data only | Configurable |
| Create material requests | Full | Read | Assigned projects | Assigned projects | Review | Read | Assigned work packages where permitted | Configurable |
| Create purchase requests | Full | Read | Assigned projects within limits | None | Full | Read | None | Configurable |
| Approve purchase requests | Full | Configurable | Configurable by delegated policy | None | Review/submit only | Read | None | Configurable |
| Create purchase orders | Full | Read | Read | None | Full | Read | None | Configurable |
| Receive goods | Full | Read | Confirm when delegated | Confirm assigned deliveries | Full | Read | Confirm assigned delivery where permitted | Configurable |
| Manage stock and allocations | Full | Read | Allocate assigned projects | Consume/allocate assigned project materials | Full | Read | View/request assigned allocations | Configurable |
| Manage project budgets | Full | Read/approve configured records | Prepare assigned project budgets | Read assigned budget context | Procurement context | Full for assigned finance scope | Read assigned contract budget only | Configurable |
| Record expenses | Full | Read | Submit for assigned projects | Submit where delegated | Procurement-related costs | Full | Submit assigned contract costs | Configurable |
| Submit payment requests | Full | Read | Submit assigned project payments | None | Procurement-related payments | Full | Submit assigned contract payments | Configurable |
| Approve financial records | Full | Configurable | Configurable policy only | None | None | Configurable | None | Configurable |
| Create issues and risks | Full | Read | Assigned projects | Assigned projects | Assigned procurement risks | Assigned financial risks | Assigned work risks | Configurable |
| Review/escalate issues | Full | Full | Assigned projects | Assigned reports | Procurement issues | Financial issues | Assigned issues only | Configurable |
| Manage documents | Full | Read | Assigned project documents | Upload/review assigned project documents | Procurement documents | Finance documents | Assigned contract documents | Configurable |
| View executive reports | Full | Full | Assigned project reports | Assigned project reports | Procurement reports | Financial reports | Assigned contractor reports | Configurable |
| Configure approval workflows | Full | None | None | None | None | None | None | Configurable |

This matrix is a baseline. The final permission matrix must be reviewed against confirmed BSK policies before implementation.

## 10. API Conventions

Use a consistent response convention:

```json
{
  "message": "Human-readable message",
  "data": {},
  "errors": null
}
```

Paginated collection responses may include `count`, `next`, `previous`, and `results`.

Validation and authorization errors must use structured errors and appropriate HTTP status codes.

The backend should implement this through a shared success-response helper, a DRF exception handler that preserves validation details, and a standard paginator that nests pagination metadata inside `data`. Unhandled server errors must not be converted into success-shaped responses.

## 11. Approval Workflow

Approval records should support:

- Draft
- Submitted
- Under Review
- Approved
- Rejected
- Returned for Revision
- Cancelled

Approval configurations must be metadata-driven rather than dependent on unverified BSK policies. They should define the record type, eligible reviewers, sequence or routing, and status behavior.

Each decision should retain requester, reviewer, decision, timestamp, comments, and related record.

## 12. Security and Data Integrity

- Secure password handling
- Token expiration and rotation as selected
- Environment-based secrets
- Backend-enforced role and object permissions
- Secure file upload validation
- Restricted financial and administrative endpoints
- Database constraints and transaction boundaries
- Explicit status transition validation
- Idempotency or uniqueness controls where duplicate financial or procurement actions are possible
- Audit history for important actions
- Environment-separated configuration
- Backups and restore procedures

### Initial File Handling Baseline

- Use Django's storage interface with local `FileSystemStorage` for development; production storage remains an open decision.
- Persist development media in the Compose `media_data` volume shared by the backend and worker.
- Start with a configurable 10 MiB limit and signature-checked PDF, JPEG, PNG, and WebP uploads.
- Store uploads under generated names. Do not expose media through public static URLs; site report downloads must enforce report access, and future download endpoints must enforce their own authorization.
- Confirm accepted formats, maximum sizes, storage provider, retention, and access policies before operational use.

### Initial Authentication Baseline

- Use JWT bearer authentication for API clients.
- Use short-lived access tokens (10 minutes) and rotating refresh tokens (one day).
- Blacklist refresh tokens on logout and after rotation.
- Require authentication by default for DRF endpoints; public endpoints must opt in explicitly.
- Expose a minimal authenticated current-user profile.
- Do not enable public self-registration; user provisioning is administrative until a user-management workflow is implemented.
- Use Django's built-in user model with username-based login for the initial baseline; review the login identifier before onboarding real users.
- Logout revokes refresh capability; access tokens remain usable until their short expiry.

## 13. Reporting and Data Sources

Dashboard and report values must be calculated from application records. No real BSK budgets, employee details, contractors, progress, or timelines may be fabricated.

Each demonstration fixture must be explicitly marked or identified by an obvious demo prefix or demo status. Synthetic data must never be returned as verified business data.

The reporting module will initially use database queries or service aggregation. Introduce a warehouse or reporting database only if measured scale or reporting complexity warrants it.

## 14. Integration and Growth Boundaries

The first implementation is a modular monolith within Django. It is more maintainable and easier to deploy than premature independent services.

Redis and Celery may support asynchronous work such as exports, notifications, and file processing. Django Channels is deferred until real-time requirements are implemented.

Offline field synchronization is deferred. The initial web workflows must be mobile-friendly and should not claim offline capability until synchronization and conflict resolution are tested.

## 15. Implementation Risks

1. Unconfirmed BSK City project records may be mistaken for approved information.
2. Approval policies may change after initial implementation.
3. Project status calculations can become inconsistent across modules.
4. Broad role permissions can unintentionally expose project or financial records.
5. File uploads can become a security or storage liability without validation.
6. Procurement traceability can become fragmented if each step is modeled independently.
7. Dashboard and report definitions may multiply without stable KPI definitions.
8. Mobile field workflows can fail in low-connectivity environments.
9. Too many Django apps or abstractions can slow delivery.
10. Replacing business processes with assumptions can reduce practical adoption.

## 16. Business Decisions Requiring Confirmation

Before implementation, confirm:

- Confirmed development phase and project structure
- Initial project category list
- Initial role and permission matrix
- Project manager assignment rules
- Procurement approval thresholds and routing
- Budget revision policy
- Payment approval policy
- Project completion and handover criteria
- Status values and allowed transitions
- Document retention and access requirements
- Whether file storage will be local or cloud-hosted
- Permitted upload formats and maximum file sizes
- Requirements for mobile/offline operation
- Required PDF and Excel report formats
- Production hosting and backup responsibilities

## 17. Architectural Source-of-Truth Rules

- This document governs technical structure and cross-module relationships.
- `implementation-plan.md` governs delivery sequence and acceptance goals.
- `MASTER-TRACKER.md` governs current project status and completed milestones.
- `bsk.prompt.md` remains the original business requirements source.
- Do not begin implementation without foundation approval recorded in the tracker.
