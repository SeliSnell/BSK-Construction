# PROJECT MASTER PROMPT
## BSK CITY – CONSTRUCTION & PROJECT MANAGEMENT PLATFORM

You are acting as a senior software architect, product designer, business systems analyst, and full-stack engineering lead.

Your responsibility is to design and build a professional, production-oriented **Construction & Project Management Platform for BSK City**, a real estate and property development initiative in Kpeve, Volta Region, Ghana, associated with Stallion BSK Group.

This is a completely fresh project.

**IMPORTANT:**
- Do not assume an existing application, database, architecture, or workflow.
- Establish a clean project architecture and implementation from the ground up.
- Treat this workspace as an independent software project created specifically for BSK City.

The objective is to create a practical digital system that helps BSK City plan, coordinate, monitor, document, and manage its construction and development activities.

---

# 1. BUSINESS CONTEXT

BSK City is a planned development associated with Stallion BSK Group, located in Kpeve, Volta Region, Ghana.

The broader development vision may involve residential, commercial, hospitality, infrastructure, and other development activities.

However, do not assume that every proposed facility or development component has already been constructed, approved, funded, or commissioned.

The platform must support the management of construction and development projects as they progress from planning and initiation through execution, monitoring, completion, and handover.

The system should help management answer questions such as:

- What projects are currently active?
- What is being constructed at each project site?
- What stage has each project reached?
- What work has been completed?
- What work remains?
- Are projects progressing according to schedule?
- What resources and materials are being consumed?
- Which contractors and workers are assigned to each project?
- What is the current financial position of each project?
- Which activities are delayed?
- What issues require management attention?
- What decisions or approvals are pending?
- What is happening across all development sites?

The system must provide management with visibility while giving project teams the tools to execute and document their work.

## Important product distinction

This application is exclusively for **construction, development, and project operations**.

It is NOT the BSK City Property & Estate Management Platform.

Do not introduce property rental management, tenant management, rent collection, property sales listings, tenant portals, or estate customer management into this application.

Those functions belong to a separate platform.

---

# 2. PRODUCT VISION

Build a centralized construction operations and project management system that connects:

1. Executive management
2. Project management
3. Site engineering and supervision
4. Procurement and inventory
5. Finance and accounts
6. Contractors and subcontractors
7. Field workers and other authorized personnel

The system should provide a unified view of construction operations while allowing different departments and users to work within their assigned responsibilities.

The platform should be modular, scalable, secure, and easy to extend.

It should be designed around actual construction workflows rather than simply presenting generic administrative dashboards.

---

# 3. USERS AND ACCESS CONTROL

Design a role-based access control system.

Initial user categories should include:

### A. Super Administrator
- Manage the entire platform.
- Create and manage users.
- Configure roles and permissions.
- Configure organizational settings.
- Manage projects and system-wide records.
- View audit logs.
- Control access to modules.

### B. Executive Management
- Access organization-wide dashboards.
- View project performance.
- Monitor budgets and expenditures.
- Review project reports.
- Approve significant project decisions.
- Review escalated issues and risks.
- Monitor organizational performance.

### C. Project Manager
- Manage assigned projects.
- Create and manage project activities.
- Assign tasks.
- Monitor schedules and milestones.
- Coordinate contractors and departments.
- Review site reports.
- Track project budgets and progress.
- Submit requests for approval.

### D. Site Engineer / Site Supervisor
- Manage assigned site activities.
- Record daily construction progress.
- Submit site reports.
- Document completed work.
- Upload photographs and supporting evidence.
- Record material requirements.
- Report site issues.
- Track workforce activities.
- Monitor quality and safety observations.

### E. Procurement Officer
- Manage suppliers.
- Receive material requests.
- Prepare purchase requests.
- Track procurement activities.
- Monitor deliveries.
- Record material receipts.
- Coordinate with project teams.

### F. Finance Officer
- Monitor approved project budgets.
- Record project expenses.
- Track payment requests.
- Monitor contractor payments.
- Generate financial reports.
- Reconcile project expenditure.

### G. Contractor / Subcontractor
- Access assigned projects and work packages.
- View assigned tasks.
- Submit progress updates.
- Upload relevant documentation.
- Report issues.
- View relevant instructions and approvals.

### H. Other Personnel
Support additional configurable roles and permissions without requiring changes to the entire application architecture.

**Access control requirements:**
- Permissions must be enforced by the backend, not just hidden in the frontend.
- Users should only access projects and records they are authorized to see.
- Contractor access must be restricted to their assignments.
- Sensitive financial and administrative information must have appropriate access restrictions.
- Important user actions should be auditable.

---

# 4. ORGANIZATIONAL AND PROJECT STRUCTURE

The system should support the following hierarchy:

**BSK City Development**
→ Development Phases
→ Projects
→ Work Packages
→ Tasks / Activities

Example:

BSK City Development
- Phase 1
  - Internal Road Development
    - Site Preparation
    - Earthworks
    - Drainage
    - Road Construction
  - Building Development
    - Foundation Works
    - Structural Works
    - Roofing
    - Electrical Installation
    - Plumbing
    - Finishing

These are illustrative examples, not confirmed BSK City project records.

The system must allow administrators to create actual phases, projects, work packages, and activities based on verified development plans.

Each project should have information such as:
- Project name
- Project code
- Description
- Development phase
- Project category
- Site location
- Project manager
- Start date
- Planned completion date
- Actual completion date
- Project status
- Approved budget
- Priority
- Assigned personnel
- Contractors
- Supporting documents

Project categories should be configurable.

Examples may include:
- Infrastructure
- Road construction
- Residential construction
- Commercial construction
- Utilities
- Landscaping
- Site development
- Other development works

---

# 5. CORE FUNCTIONAL MODULES

Build the platform as a collection of interconnected modules.

## MODULE 1: EXECUTIVE DASHBOARD

Create a professional executive dashboard providing a high-level overview of development operations.

It should include:

- Total projects
- Active projects
- Completed projects
- Projects pending approval
- Delayed projects
- Overall project progress
- Budget allocation
- Total expenditure
- Remaining approved budget
- Outstanding payment requests
- Procurement activity
- Open issues and risks
- Upcoming milestones
- Recent project activities

Include visualizations such as:
- Project progress charts
- Budget versus expenditure
- Project status distribution
- Monthly expenditure trends
- Project timelines
- Activity summaries

All figures and visualizations must be derived from actual application records.

Do not hardcode dashboard statistics or present fabricated figures as real BSK City information.

If demonstration records are necessary, clearly identify them as synthetic demo data.

## MODULE 2: PROJECT MANAGEMENT

This is one of the most important modules.

Users should be able to:

- Create projects.
- Edit project information.
- Assign project managers.
- Assign team members.
- Define project objectives.
- Define project timelines.
- Set project priorities.
- Track project status.
- Monitor project progress.
- Attach documents.
- View project activity history.

Each project should have its own dedicated workspace.

The project workspace should provide access to:
- Overview
- Work breakdown
- Tasks
- Schedule
- Team
- Contractors
- Site reports
- Materials
- Procurement
- Budget
- Expenses
- Documents
- Issues
- Approvals
- Activity history

## MODULE 3: PROJECT PLANNING AND SCHEDULING

Implement project planning capabilities.

Features:
- Project phases.
- Work breakdown structures.
- Work packages.
- Task management.
- Task assignments.
- Start and completion dates.
- Task dependencies.
- Milestones.
- Progress tracking.
- Task priorities.
- Task status.
- Schedule monitoring.

Provide different views where appropriate:

- List view
- Kanban board
- Calendar view
- Gantt-style project timeline

The system should help identify:
- Upcoming activities.
- Overdue tasks.
- Delayed work packages.
- Critical milestones.
- Dependencies affecting project delivery.

## MODULE 4: SITE OPERATIONS AND FIELD REPORTING

This module should connect actual construction site activities with the management platform.

Site engineers and supervisors should be able to submit structured daily site reports.

Reports should support:

- Project and site identification.
- Reporting date.
- Weather conditions where relevant.
- Activities carried out.
- Work completed.
- Work in progress.
- Workforce attendance and deployment.
- Equipment utilized.
- Materials consumed.
- Site challenges.
- Delays.
- Safety observations.
- Quality observations.
- Photographic evidence.
- Supporting attachments.
- Supervisor comments.

Allow reports to be reviewed and approved by authorized project managers.

Include weekly and periodic reporting capabilities.

### Field-first design

Site personnel may have limited connectivity.

Design field workflows to be mobile-friendly and prepare the architecture for offline-capable data capture and synchronization.

Do not claim offline synchronization is implemented until it actually works and has been tested.

## MODULE 5: WORKFORCE AND CONTRACTOR MANAGEMENT

Manage personnel involved in construction projects.

Features:
- Worker records.
- Contractor records.
- Subcontractor records.
- Company information.
- Contact details.
- Assigned projects.
- Work package assignments.
- Workforce attendance.
- Labour deployment.
- Contractor performance records.
- Relevant certifications and documentation.
- Contract information.
- Contractor progress submissions.

The system should allow management to understand which contractors and personnel are responsible for particular activities.

## MODULE 6: PROCUREMENT AND MATERIAL MANAGEMENT

Create a connected procurement and inventory workflow.

Features:
- Supplier directory.
- Material catalogue.
- Material requests.
- Purchase requests.
- Purchase approvals.
- Purchase orders.
- Delivery tracking.
- Goods received records.
- Stock movements.
- Material allocation to projects.
- Material consumption.
- Inventory balances.
- Low-stock notifications.
- Supplier performance records.

Example materials may include:
- Cement
- Sand
- Aggregates
- Steel
- Roofing materials
- Electrical materials
- Plumbing materials
- Blocks
- Paint
- Other construction supplies

Material records should support:
- Item name
- Description
- Unit of measurement
- Quantity
- Unit cost
- Supplier
- Project allocation
- Stock location
- Reorder threshold

Provide traceability from a project material request through procurement, delivery, receipt, allocation, and consumption.

## MODULE 7: PROJECT FINANCE AND BUDGET MANAGEMENT

Create a project-level financial management module.

Features:
- Project budgets.
- Budget categories.
- Budget approval.
- Budget revisions.
- Expense records.
- Payment requests.
- Contractor payment tracking.
- Procurement expenditure.
- Financial approvals.
- Budget utilization.
- Financial reporting.

Financial dashboards should display:

- Original approved budget.
- Approved revisions.
- Current approved budget.
- Total recorded expenditure.
- Pending payment requests.
- Remaining budget.
- Budget utilization percentage.

Use Ghana cedis (GHS/GH₵) as the default currency.

Financial records should maintain an audit trail.

Do not represent the application as a fully integrated accounting system unless that functionality is specifically implemented.

## MODULE 8: ISSUES, RISKS AND QUALITY MANAGEMENT

Provide a structured way to identify, track, assign, and resolve project problems.

Features:
- Issue reporting.
- Risk register.
- Issue categorization.
- Priority levels.
- Severity.
- Responsible personnel.
- Due dates.
- Resolution notes.
- Supporting attachments.
- Status tracking.
- Escalation.
- Corrective actions.

Support construction-related quality and safety observations, including inspection records and follow-up actions.

## MODULE 9: DOCUMENT MANAGEMENT

Create centralized document management.

Support:
- Project documents.
- Drawings.
- Contracts.
- Bills of quantities.
- Technical specifications.
- Site photographs.
- Inspection reports.
- Procurement documents.
- Financial documents.
- Completion documents.
- Handover documents.

Documents should be associated with relevant projects, work packages, tasks, or records.

Include:
- File uploads.
- File categorization.
- Descriptions.
- Upload dates.
- Uploaded-by information.
- Access restrictions.
- Document versioning where appropriate.

## MODULE 10: REPORTING AND ANALYTICS

Management should be able to generate reports across projects and departments.

Examples:
- Project status reports.
- Project progress reports.
- Weekly site reports.
- Monthly development reports.
- Contractor performance reports.
- Procurement reports.
- Material utilization reports.
- Budget versus expenditure reports.
- Delayed activities.
- Risk and issue reports.

Provide appropriate filtering by:
- Project.
- Development phase.
- Date range.
- Department.
- Contractor.
- Status.

Support export to PDF and Excel where appropriate.

---

# 6. APPROVAL AND GOVERNANCE WORKFLOWS

The system should include a configurable approval mechanism.

Examples:
- Project initiation approval.
- Project budget approval.
- Budget revision approval.
- Purchase request approval.
- Payment request approval.
- Significant project scope changes.
- Contractor-related approvals.
- Project completion approval.

Not every action should require executive approval.

Routine operational activities should remain within the responsibility of project managers and authorized departmental personnel.

The system should distinguish between:
- Draft
- Submitted
- Under review
- Approved
- Rejected
- Returned for revision
- Cancelled

Every important approval should record:
- Requesting user.
- Reviewing user.
- Decision.
- Date and time.
- Comments.
- Related record.

Approval workflows should be configurable rather than hardcoded around unverified BSK policies.

---

# 7. USER INTERFACE AND DESIGN DIRECTION

The platform must have a professional enterprise-grade interface.

It should feel like a modern construction operations and project intelligence system.

### Visual direction

Use a darker, sophisticated interface that visually communicates:
- Construction.
- Engineering.
- Infrastructure.
- Operational control.
- Project intelligence.
- Enterprise management.

Suggested direction:
- Deep charcoal and dark slate surfaces.
- Professional neutral backgrounds.
- Restrained orange or amber accents.
- Clear typography.
- Strong information hierarchy.
- Clean charts and data visualizations.
- Consistent spacing.
- Carefully designed tables.
- Modern navigation.
- Professional status indicators.

Avoid:
- Excessive gradients.
- Unnecessary decorative elements.
- Cluttered dashboards.
- Oversized cards.
- Generic template-like interfaces.
- Excessive animations.
- Inconsistent colors.
- Placeholder content presented as actual records.

### Interface structure

Consider a persistent sidebar containing:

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

The navigation must respect user permissions.

### Design quality

Every major module should have:
- A well-designed overview.
- Clear information hierarchy.
- Useful filters.
- Functional search.
- Meaningful empty states.
- Loading states.
- Error states.
- Responsive layouts.
- Appropriate forms and validation.
- Contextual actions.

Prioritize usability and clarity over visual complexity.

The application must work well on desktop, tablet, and mobile browsers.

---

# 8. TECHNICAL ARCHITECTURE

Use the following as the preferred technology direction, unless a clearly justified technical reason requires an alternative.

### Backend
- Python
- Django
- Django REST Framework
- PostgreSQL
- Redis
- Celery
- Django Channels where real-time functionality is necessary
- Token-based authentication initially, with a secure JWT-compatible architecture if JWT is selected.

### Frontend
- React
- Vite
- Tailwind CSS
- Modern reusable component architecture.
- Appropriate charting library.
- Responsive design.

### Infrastructure
- Docker
- Docker Compose
- Environment-based configuration.
- Persistent PostgreSQL storage.
- Redis service.
- Background worker.
- Database migrations.
- Static and media file handling.
- Production-ready deployment configuration.

### Architecture principles

Build a modular Django application.

Potential backend domains:

- accounts
- organizations
- development
- projects
- planning
- tasks
- site_operations
- workforce
- contractors
- procurement
- inventory
- finance
- approvals
- issues
- quality
- documents
- reporting
- audit

These are suggested domains, not a requirement to create unnecessary apps for every feature.

Keep the architecture maintainable and avoid overengineering.

Use:
- Clear data relationships.
- Consistent API response structures.
- Backend validation.
- Reusable services where appropriate.
- Database constraints.
- Permission classes.
- Audit logging.
- Proper error handling.
- Automated tests.

Use a consistent API response convention:

{
  "message": "Human-readable message",
  "data": {},
  "errors": null
}

Adapt this convention where appropriate for paginated responses and validation errors.

---

# 9. SECURITY AND DATA INTEGRITY

Security must be designed into the application from the beginning.

Requirements:
- Secure authentication.
- Backend-enforced authorization.
- Role and permission management.
- Project-level access restrictions.
- Input validation.
- Secure file uploads.
- Protection of sensitive financial records.
- Audit logs.
- Environment-based secrets.
- Secure password handling.
- Appropriate session and token management.
- Database integrity.
- Backup and recovery considerations.

Avoid storing sensitive information unnecessarily.

Do not expose internal administrative or financial records to unauthorized users.

---

# 10. DEMONSTRATION DATA

The platform should be presentable for demonstrations.

However, do not invent real BSK City project information.

Where data is required to demonstrate workflows, create clearly identifiable synthetic demonstration records.

For example:
- Demo Development Phase.
- Demo Infrastructure Project.
- Demo Project Manager.
- Demo Contractor.
- Demo Work Package.
- Demo Material Request.

Synthetic data must be distinguishable from actual business records.

Do not fabricate:
- Actual BSK budgets.
- Actual construction contracts.
- Actual project progress.
- Actual employee records.
- Actual contractors.
- Actual development timelines.
- Actual financial performance.

Build the system so real BSK records can be entered when verified information becomes available.

---

# 11. DEVELOPMENT APPROACH

Do not attempt to build every module in one massive implementation.

Work in clearly defined phases.

## PHASE 1: PRODUCT FOUNDATION AND ARCHITECTURE

Start by:
1. Understanding the business requirements.
2. Defining the product architecture.
3. Designing the database model.
4. Defining user roles and permissions.
5. Establishing the project structure.
6. Establishing the Docker environment.
7. Setting up the backend.
8. Setting up the frontend.
9. Establishing authentication.
10. Establishing a consistent UI design system.

Deliverables:
- Architecture document.
- Database relationship design.
- Role and permission matrix.
- Project directory structure.
- Working development environment.
- Initial application shell.

## PHASE 2: CORE PROJECT MANAGEMENT

Implement:
- Development hierarchy.
- Project creation and management.
- Project workspaces.
- Work packages.
- Tasks and activities.
- Team assignments.
- Milestones.
- Basic scheduling.
- Project progress tracking.

This should be the first major functional milestone.

## PHASE 3: SITE OPERATIONS

Implement:
- Daily site reports.
- Work progress records.
- Workforce deployment.
- Equipment records.
- Material consumption records.
- Site photographs.
- Issues and observations.
- Reporting and review workflows.

## PHASE 4: WORKFORCE AND PROCUREMENT

Implement:
- Contractors.
- Suppliers.
- Workforce records.
- Material catalogue.
- Material requests.
- Purchase requests.
- Deliveries.
- Inventory.
- Material allocation.

## PHASE 5: FINANCE AND APPROVALS

Implement:
- Project budgets.
- Expenses.
- Payment requests.
- Financial summaries.
- Approval workflows.
- Budget tracking.
- Audit history.

## PHASE 6: REPORTING AND MANAGEMENT INTELLIGENCE

Implement:
- Executive dashboards.
- Project analytics.
- Departmental reporting.
- Export functionality.
- Advanced filters.
- Project performance indicators.

## PHASE 7: STABILIZATION AND DEPLOYMENT

Implement and validate:
- Automated tests.
- Permission testing.
- API testing.
- Frontend integration testing.
- File upload testing.
- Database backup procedures.
- Security review.
- Docker production configuration.
- Deployment documentation.
- Error handling.
- Performance improvements.

These phases establish an initial roadmap. They should be refined based on actual business priorities and technical dependencies.

---

# 12. IMPORTANT IMPLEMENTATION RULES

Follow these rules throughout the project.

### Rule 1: Build a real application
Do not produce only static dashboards or visually impressive screens with no working backend.

### Rule 2: Prioritize complete workflows
A smaller number of fully functional interconnected modules is more valuable than many incomplete modules.

### Rule 3: Do not invent business requirements
Distinguish between confirmed requirements, reasonable assumptions, and recommendations.

Ask for clarification when a business decision materially affects the system.

### Rule 4: Do not overengineer
Build a maintainable solution that can grow as BSK City's operations develop.

### Rule 5: Keep modules interconnected
Projects, work packages, site reports, materials, procurement, contractors, budgets, and approvals should share consistent records.

### Rule 6: Maintain data integrity
Avoid duplicate records, inconsistent status values, broken relationships, and untraceable financial transactions.

### Rule 7: Use real backend data
All dashboards, reports, and metrics must be connected to application records.

### Rule 8: Build for actual users
The system should be understandable to management, engineers, supervisors, procurement officers, and contractors, not just software developers.

### Rule 9: Document important decisions
Maintain technical documentation, implementation notes, known limitations, and outstanding decisions.

### Rule 10: Do not rush ahead
Complete and validate each major implementation milestone before moving to the next.

---

# 13. FIRST TASK: DO NOT START CODING IMMEDIATELY

Before writing application code, I want you to begin with product and technical planning.

Your first response should contain:

1. Your understanding of BSK City's construction and development management needs.
2. The proposed system architecture.
3. The proposed backend application structure.
4. The proposed frontend structure.
5. The proposed database entities and their relationships.
6. A role-based access control plan.
7. A proposed module breakdown.
8. A recommended implementation sequence.
9. Any important business assumptions that need confirmation.
10. Any potential technical or architectural risks.

Also identify which features should be included in the first usable version and which should be introduced later.

Do not begin implementing the full application until I have reviewed and approved the proposed foundation.

The objective is not to build software for the sake of building software.

**The objective is to create a reliable construction operations platform that BSK City can practically use to manage and monitor its development activities.**