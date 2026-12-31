# BSK City Construction Platform — Project Brief

## Purpose

BSK City Construction is a web-based construction and development operations platform. It is intended to manage work from project planning through site execution, procurement, financial control, governance, reporting, and handover. It is not a property sales, rentals, tenant, or estate-management system.

The product goal is a practical, secure system for management, project managers, engineers and supervisors, procurement and finance staff, contractors, and other authorized personnel. Dashboards and reports should use application records. Fictional demonstration records must remain clearly identified and must not be presented as verified BSK City operational data.

## Architecture and Stack

- **Application shape:** Modular monolith, with one React frontend and one Django API/backend. Keep domain boundaries clear without splitting into unnecessary services.
- **Backend:** Python, Django, Django REST Framework, JWT authentication, and PostgreSQL.
- **Background and shared services:** Redis and a Celery worker; Django Channels is deferred until a demonstrated real-time requirement exists.
- **Frontend:** React, TypeScript, Vite, and Tailwind CSS; responsive for desktop, tablet, and mobile browsers.
- **Runtime:** Docker Compose for local development and a separate production Compose configuration. PostgreSQL, Redis, uploaded media, and collected static files use persistent storage.
- **Main request flow:** Browser UI → REST API → Django domain logic and authorization → PostgreSQL; Redis supports shared cache/throttling and Celery tasks.

The architecture, implementation sequence, requirements prompt, and task status have separate source-of-truth documents: `architecture.md`, `implementation-plan.md`, `bsk.prompt.md`, and `MASTER-TRACKER.md` respectively. The tracker is authoritative for completion status.

## Product Areas

The delivered scope covers:

1. Authentication, organizations, roles, permissions, and audit history.
2. Development and project hierarchy, project workspaces, teams, work packages, tasks, dependencies, milestones, schedules, and progress.
3. Site reports, evidence and attachments, workforce deployment and attendance, equipment and material use, observations, submission, and review.
4. Contractors, contracts and assignments, workforce records, suppliers, materials, material requests, purchasing, deliveries, goods received, inventory, allocation, and consumption.
5. Project budgets, categories and revisions, expenses, payment requests, approval rules and decisions, financial summaries, and audit history.
6. Issues, risks, quality and safety inspections, corrective actions, project documents and versions, executive dashboards, management reports, filters, and PDF/XLSX exports.

The initial roles include Super Administrator, Executive Management, Project Manager, Site Engineer/Supervisor, Procurement Officer, Finance Officer, Contractor/Subcontractor, and configurable other personnel.

## Security and Data Rules

- Backend authorization is authoritative; hiding a frontend action is not a security control.
- Permissions are scoped to organization and, where applicable, project. Contractor access must remain restricted to assigned projects and records.
- Financial actions have explicit permissions and validation. Approval decisions retain reviewer, time, comments, and history.
- Important changes are audited; audit records must not contain credentials or full request payloads.
- File uploads use opaque storage names, validation, versioning where applicable, and permission-checked downloads.
- Do not invent BSK City policies or operational data. Mark assumptions and synthetic demo data clearly.

## Current Project State

Status below reflects `MASTER-TRACKER.md` as of **2026-12-09**:

- Foundation and product planning (P0), product foundation (P1), core project management (P2), site operations (P3), workforce/procurement/inventory (P4), finance/approvals (P5), governance/reporting (P6), and frontend-first API wiring (FI-01 through FI-08) are recorded complete.
- Stabilization tasks P7-01 through P7-10 are recorded complete. Evidence includes backend/API and permission tests, frontend workflow tests, upload and migration rollback checks, security review, backup/restore verification, production Docker configuration, monitoring/error handling, and seeded-role UAT.
- P7 remains in progress. The next tracked task is **P7-11: Complete deployment documentation**. Remaining tasks are **P7-12: Deploy MVP** and **P7-13: Complete responsive cross-role frontend regression and release sign-off**. Business-owner approval is still required for final release sign-off.
- A production Compose baseline and `.env.production.example` exist. Production rollout and environment-specific operational decisions remain separate from the verified local/technical acceptance work.

The repository includes a repeatable `seed_demo` Django management command for a fictional organization and example projects/workflows. Use it for visual and role-based demonstrations only; it is not verified business data.

## Open Business and Operational Decisions

Confirm these with the relevant BSK City owners before treating them as policy:

- Project hierarchy/categories, role grants, and status transitions where the business needs differ from the current baseline.
- Procurement approval thresholds/routing, budget revision policy, payment approval policy, and project completion/handover criteria.
- Document retention and access rules, allowed upload types and size limits, and organization-specific PDF/Excel formats.
- Production hosting ownership, storage provider, backup encryption/retention/schedule, recovery objectives, and operational monitoring.
- Whether offline field operation or real-time updates are required. Neither should be promised until implemented and tested.

## Deferred Scope

Unless the product owner changes the plan, defer advanced custom analytics/report builders, full accounting-system integration, native mobile apps, offline synchronization, Django Channels real-time collaboration, separate warehouse/reporting databases, complex AI planning, external integrations, and highly configurable multi-level workflows beyond validated initial needs.

## Working Guidance for the Next Agent

- Read `MASTER-TRACKER.md` before selecting work; do not repeat completed tasks or mark tasks complete without evidence.
- Follow `architecture.md` for technical structure and cross-module data rules, and `implementation-plan.md` for phase goals and acceptance criteria.
- Prefer complete, permission-aware workflows backed by real APIs over static screens or invented business rules.
- Keep seed data fictional, repeatable, and visibly labeled. For non-feature infrastructure tasks, do not add seed records without a concrete demonstration need.
- Preserve the existing modular Django and shared React application unless a documented requirement justifies a structural change.
