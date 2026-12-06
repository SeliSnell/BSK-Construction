# BSK City Construction & Project Management Platform

## Implementation Plan

This document defines the delivery sequence for the approved architecture in `architecture.md`. `MASTER-TRACKER.md` records progress against these steps.

Implementation should proceed in milestones. A milestone is complete only after its data model, backend, frontend, permissions, tests, and user workflow are usable together.

Frontend work is part of each domain phase, not a final build step. As each backend workflow is delivered, implement and connect its role-based screens to the live API, then validate the workflow end to end. Phase 7 is for stabilization and remaining integration coverage; it is not where operational screens first get built.

## Delivery Principles

- Build foundation first and validate it before additional modules.
- Start with a connected core rather than isolated pages.
- Complete one operational workflow before expanding breadth.
- Do not invent confirmed BSK City data or policies.
- Use synthetic records only for demonstration.
- Preserve module traceability and database integrity.
- Add functionality incrementally behind reviewed milestones.
- Do not begin coding until the architecture and foundation are approved.

## Phase 0 - Foundation Approval

**Goal:** Convert the master brief into an approved implementation baseline.

### Steps

1. Confirm the business assumptions listed in `architecture.md`.
2. Review the proposed hierarchy, roles, and permission model.
3. Approve the core entities and MVP module scope.
4. Define status values and key approval states.
5. Record decisions and open questions in `MASTER-TRACKER.md`.
6. Obtain approval before application code begins.

### Exit Criteria

- Architecture review is complete.
- MVP scope is confirmed.
- Open business decisions are explicitly recorded.
- Implementation sequence is accepted.

## Phase 1 - Product Foundation

**Goal:** Establish a working application shell, infrastructure, authentication, authorization, and design system.

### Steps

1. Create the Django backend and React frontend projects.
2. Configure Docker Compose for application, PostgreSQL, Redis, and Celery.
3. Establish environment configuration and secrets handling.
4. Implement Django app structure and shared API conventions.
5. Implement user identity, login, logout, password rules, and token handling.
6. Implement organizations, departments, roles, permissions, and audit infrastructure.
7. Create backend permission classes and project-scope authorization utilities.
8. Build the responsive application shell and navigation.
9. Implement the shared design system, tables, forms, loading states, and empty states.
10. Add database migrations, seed architecture, and automated test setup.
11. Configure file storage abstractions and basic upload validation.

### Deliverables

- Architecture document
- Database relationship design
- Role and permission matrix
- Working development environment
- Initial application shell
- Authentication and protected navigation
- Audit-log foundation

### Exit Criteria

- Authorized and unauthorized API requests behave correctly.
- A user can authenticate and receive only permitted navigation.
- Docker services start consistently.
- Database migrations run successfully.
- Test and lint commands are documented.

## Phase 2 - Core Project Management

**Goal:** Establish the complete project hierarchy and project workspace.

### Steps

1. Implement development, development phase, project, work package, and task models.
2. Add project codes, categories, locations, teams, dates, statuses, and priority.
3. Implement project creation, update, search, filtering, and detail views.
4. Add project team members and project manager assignment.
5. Implement work breakdown structures and milestones.
6. Implement task status, assignments, start dates, completion dates, and dependencies.
7. Add basic project progress derived from task or work-package records.
8. Implement project workspace navigation:
   - Overview
   - Work breakdown
   - Tasks
   - Schedule
   - Team
   - Documents
   - Activity history
9. Add project-level list, Kanban, calendar, and timeline views where appropriate.
10. Add project-scoped permissions and audit records.

### MVP Workflows

- Administrator creates a development hierarchy.
- Project manager creates or manages an assigned project.
- Team member views assigned tasks.
- Project manager updates work packages, tasks, milestones, and project status.
- Executive management views organization-wide project performance.

### Exit Criteria

- Project hierarchy works end to end.
- Project progress is calculated from real records.
- Permissions prevent cross-project access.
- All core project actions are audited where required.

## Phase 3 - Site Operations and Field Reporting

**Goal:** Connect field evidence and daily activities to project records.

### Steps

1. Implement daily and periodic site report entities.
2. Add activities, work in progress, weather, delays, and comments.
3. Implement workforce deployment and attendance records.
4. Implement equipment and material consumption records.
5. Add photographs and supporting document uploads.
6. Implement quality and safety observations.
7. Add report submission and manager review workflows.
8. Build mobile-first report entry and review screens.
9. Add issue creation from site observations.
10. Add weekly and periodic report summaries.

### MVP Workflows

- Site engineer submits a daily report.
- Project manager reviews or returns the report.
- Workforce, equipment, and material usage are linked to the project.
- Photographic evidence is attached and restricted appropriately.
- A site problem becomes a tracked issue or corrective action.

### Exit Criteria

- Reports can be submitted and reviewed.
- Reports provide a usable mobile experience.
- Attachments are validated and access-controlled.
- Offline synchronization is not implied unless implemented and tested.

## Phase 4 - Workforce, Procurement, and Inventory

**Goal:** Trace personnel, contractors, materials, and procurement to projects.

### Steps

1. Implement worker, contractor, subcontractor, contract, and assignment records.
2. Add workforce attendance and labour deployment.
3. Implement contractor progress submissions and performance summaries.
4. Implement supplier and material catalogue records.
5. Implement material requests.
6. Implement purchase requests and approval routing.
7. Implement purchase orders, deliveries, and goods received records.
8. Implement stock locations, stock balances, stock movements, and allocations.
9. Add material consumption from site reports and project assignments.
10. Implement low-stock notifications and supplier summaries.

### MVP Workflows

- Site engineer requests material.
- Procurement officer creates a purchase request.
- Authorized personnel approve or return it.
- Procurement creates and tracks a purchase order.
- Goods are received and allocated to a project.
- Material consumption is recorded against a project and work package.

### Exit Criteria

- Material and purchase records maintain complete traceability.
- Stock quantities are not updated without valid receipt or movement records.
- Contractor access is restricted to assignments.
- Procurement approvals follow the configured workflow.

## Phase 5 - Finance and Approvals

**Goal:** Connect approved budgets, expenditure, payment requests, and governance.

### Steps

1. Implement project budgets and budget categories.
2. Implement original and revised budget tracking.
3. Implement expense records and procurement expenditure.
4. Implement payment requests and contractor payments.
5. Implement configurable approval definitions and approval requests.
6. Add approval routing for budgets, revisions, purchases, and payments.
7. Implement approval decision history and status transitions.
8. Build project financial summaries and audit trails.
9. Implement GHS/GH₵ formatting and financial validation.
10. Add executive financial views with explicit permissions.

### MVP Workflows

- Project budget is created and approved.
- Expense or payment request is submitted.
- Authorized reviewer approves or returns it.
- Project budget utilization updates from approved records.
- Finance officers reconcile and report recorded expenditure.

### Exit Criteria

- Financial transactions preserve audit history.
- Unauthorized users cannot view or change protected finance records.
- Budget calculations use approved and recorded values consistently.
- Approval decisions are traceable to source records.

## Phase 6 - Issues, Quality, Documents, and Reporting

**Goal:** Complete project governance and management intelligence.

### Steps

1. Implement issue and risk registers.
2. Add escalation, responsibility, due dates, and resolution records.
3. Implement quality and safety inspections.
4. Implement corrective actions and follow-up status.
5. Implement document metadata, categorization, versions, and access restrictions.
6. Add project, work package, and task document associations.
7. Implement executive dashboards from real records.
8. Implement project status, procurement, finance, risk, and delayed-task reports.
9. Add date, project, phase, department, contractor, and status filters.
10. Add PDF and Excel exports where required.

### Exit Criteria

- Management views reflect real database values.
- Demonstration data is visibly distinguishable.
- Exported reports contain the filters and values shown in the application.
- Reports respect project and financial permissions.

## Phase 7 - Stabilization and Deployment

**Goal:** Validate production readiness and deploy an operational first release.

### Steps

1. Complete automated backend and API tests.
2. Complete role, project, contractor, and financial permission tests.
3. Complete cross-phase frontend workflow tests and close any remaining API integration gaps.
4. Validate file upload types, sizes, storage, and access.
5. Test migrations and database constraints.
6. Complete security review and dependency checks.
7. Configure backup and restore procedures.
8. Complete production Docker configuration.
9. Establish logs, monitoring, error handling, and deployment procedures.
10. Prepare initial administrator, user, and operational documentation.
11. Conduct user acceptance testing with representative roles.
12. Deploy and verify the MVP.

### Exit Criteria

- Critical workflows pass end-to-end tests.
- Permission tests pass for all initial roles.
- Backup and restore are tested.
- Production configuration is documented.
- Known risks and limitations are recorded.
- MVP is approved for controlled use.

## MVP Boundary

### Include in the First Usable Release

- Authentication and RBAC
- Organization, roles, and project administration
- Development hierarchy and project workspaces
- Work packages, tasks, milestones, dependencies, and progress
- Project and task calendar/timeline views
- Daily site reports and report review
- Workforce, contractor, and assignment records
- Material requests and purchase workflow
- Goods received, stock, allocation, and consumption
- Project budgets and expense/payment requests
- Configurable approvals
- Issues, risks, quality observations, and corrective actions
- Document management
- Executive overview and core reports
- Synthetic demonstration data clearly marked as demo

### Defer Until MVP Validation

- Advanced analytics and custom report builders
- Django Channels real-time collaboration
- Offline synchronization
- Full accounting-system integration
- Native mobile applications
- Warehouse or separate reporting database
- Complex AI-assisted planning
- Automated external system integrations
- Highly configurable multi-level workflow engines beyond initial needs

## Definition of Done

A feature is done when:

- It is implemented through a usable end-to-end workflow.
- Backend validation and authorization are enforced.
- Database relationships and constraints preserve integrity.
- User-facing loading, empty, validation, and error states exist.
- Audit or approval history is retained where required.
- Automated tests cover the primary success and permission paths.
- Documentation records relevant decisions and limitations.
- The user workflow is usable on the target desktop or mobile viewport.
