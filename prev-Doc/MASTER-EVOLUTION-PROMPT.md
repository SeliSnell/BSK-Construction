# MASTER EVOLUTION PROMPT — BSK CITY CONSTRUCTION & DEVELOPMENT PLATFORM

## 1. Your role and objective

You are working on an existing, substantially implemented MVP for the **BSK City Construction & Development Platform**.

Your responsibility is to understand the current application, its architecture, existing functionality, implementation history, and the product direction described in the accompanying project brief and conversation context.

You are not being asked to build a new application.

You are being asked to **evaluate, refine, and evolve the existing MVP so that it supports a realistic construction and development management operation, while also providing a secure and structured way for BSK City to keep its different categories of investors and development partners informed.**

The application should ultimately help BSK City manage development activities internally and communicate verified progress externally.

The product must remain practical. We do not know BSK City's actual internal operating procedures, organizational structure, procurement policies, workforce arrangements, or investor agreements yet. Therefore, the workflows described in the accompanying discussion are proposed operational models, not verified descriptions of BSK City's current practices.

Treat them as a direction for product design and assumptions to validate, not as established company policy.

Your job is to make the existing platform flexible enough to support these workflows without introducing unnecessary complexity.

---

## 2. Read the existing project documentation first

Before modifying anything, inspect the repository and understand the current implementation.

The following documents are important:

- `architecture.md` — authoritative architectural guidance.
- `implementation-plan.md` — implementation phases, requirements, and acceptance criteria.
- `bsk.prompt.md` — original product requirements and development direction.
- `MASTER-TRACKER.md` — authoritative implementation status and task tracking.

Also inspect the Django models, serializers, views, permissions, services, API routes, frontend pages, components, navigation, tests, and seed data.

The existing project brief supplied alongside this prompt describes the current state of the MVP. Verify important claims against the repository rather than assuming the brief captures every implementation detail.

### Critical instructions

1. Do not rebuild the application from scratch.
2. Do not replace the existing architecture without a compelling, documented technical reason.
3. Do not repeat completed implementation tasks.
4. Do not remove existing functionality simply because the product direction has become clearer.
5. Do not introduce duplicate models, pages, APIs, or workflows where existing implementations can be extended.
6. Do not mark existing or new tasks complete without implementation and test evidence.
7. Keep the modular Django monolith and shared React application.
8. Preserve the existing authentication, authorization, audit, financial controls, and data integrity mechanisms.
9. Keep the existing Docker and deployment arrangements intact unless a documented requirement necessitates a change.

The current MVP is already substantial. Your primary responsibility is product alignment and operational refinement.

---

# PART A — THE PRODUCT DIRECTION

## 3. Understand the two connected sides of the platform

The platform has two major responsibilities.

### A. Internal construction and development operations

This is where authorized BSK personnel and assigned contractors manage actual development work.

It should help answer questions such as:

- What developments are currently underway across BSK City?
- Which construction projects are active?
- Who is responsible for each project?
- Which physical sites or work areas are involved?
- What work is planned for today?
- Which workers and contractors are deployed?
- What work has been completed?
- What materials have been received, issued, used, returned, or remain available?
- Which equipment is assigned to a particular project or work area?
- What issues, delays, risks, quality concerns, or safety incidents have been reported?
- How much has been budgeted, committed, requested, approved, and spent?
- Is the project progressing according to its approved schedule?
- What requires management attention?

This side of the platform is operational and potentially sensitive.

### B. Investor and development partner transparency

This side allows authorized external stakeholders to understand the development activities relevant to their relationship with BSK City.

It should help answer questions such as:

- What development am I associated with?
- What is the current development status?
- What milestones have been achieved?
- What is currently being worked on?
- What progress has been made since the previous update?
- Are there important announcements?
- Are there approved photographs, videos, documents, or reports available?
- Are there financial summaries or investment documents that BSK has authorized me to access?
- Who can I contact regarding my investment or development relationship?

This side is not a window into every internal construction operation.

**The investor experience must be based on controlled disclosure, not unrestricted access to internal records.**

---

# PART B — CONSTRUCTION AND DEVELOPMENT OPERATIONS

## 4. Model the BSK City development hierarchy

The platform must support management at three distinct levels.

### Level 1: Development Manager

Responsible for overseeing the wider BSK City development.

Example responsibilities:

- View the overall development portfolio.
- Monitor all projects and their status.
- Assign Project Managers.
- Review project proposals and execution plans.
- Monitor major budgets and resource allocations.
- Review escalated issues and risks.
- Approve decisions within their authority.
- Monitor overall development progress.
- Review management reports.
- Approve information intended for external stakeholders.

The Development Manager operates at the broader development level.

### Level 2: Project Manager

Responsible for delivering a particular construction project.

Example projects could include:

- Internal road development.
- Residential building construction.
- Commercial building development.
- Drainage infrastructure.
- Water infrastructure.
- Electrical infrastructure.
- Other development projects.

Responsibilities include:

- Managing the project workspace.
- Developing or coordinating the execution plan.
- Organizing work packages and milestones.
- Assigning site supervisors.
- Coordinating contractors and technical personnel.
- Reviewing site reports.
- Monitoring project schedules and budgets.
- Coordinating procurement and resource requirements.
- Reviewing project progress.
- Escalating issues to Development Management.

### Level 3: Site Engineer / Site Supervisor

Responsible for supervising day-to-day work at a particular site or work area.

Responsibilities may include:

- Recording daily site attendance.
- Deploying workers and contractor teams.
- Assigning daily work.
- Recording task progress.
- Reporting material usage.
- Recording equipment usage.
- Reporting site observations.
- Capturing photographs and supporting evidence.
- Reporting delays, issues, safety concerns, and quality problems.
- Preparing and submitting daily site reports.

### Important organizational design principle

Do not assume that these three levels must correspond to three separate employees.

One person may perform more than one function, particularly in a small operation.

The permission model should support:

- Organizational roles.
- Project assignments.
- Site assignments.
- Scoped permissions.
- Multiple responsibilities where authorized.

Do not hard-code a rigid employee hierarchy.

For example, an engineer may provide technical oversight across several projects without being the Project Manager of any of them.

Similarly, a contractor may have their own supervisor and workforce.

Financial authority must be determined by explicit permissions and approval rules, not merely by someone's job title.

---

## 5. Separate the development, project, site, work package, and task concepts

Review the existing data model and ensure the application distinguishes these concepts appropriately.

### Development

The wider BSK City development or development portfolio.

### Project

A defined construction or infrastructure undertaking within the development.

Example: Internal Road Development.

### Site / Work Area

The physical location where a project or part of a project is executed.

A project may involve more than one physical site or work area.

### Work Package

A defined section of the project scope.

Example:

- Site preparation.
- Excavation.
- Drainage installation.
- Road base preparation.
- Concrete works.
- Finishing.

### Task

A specific activity within a work package.

Example:

- Excavate a defined section.
- Transport gravel to the work area.
- Install a drainage section.
- Compact a prepared surface.

Do not create unnecessary complexity if the existing model already supports these distinctions.

The important thing is that users should be able to navigate from the overall development down to individual execution activities.

---

## 6. Proposed construction project lifecycle

The following is a proposed workflow to guide product refinement.

### Stage 1 — Project initiation

The Development Manager identifies or receives a proposed construction project.

The project should have appropriate basic information:

- Project name.
- Description.
- Project category.
- Development association.
- Location.
- Objectives and scope.
- Proposed start and end dates.
- Estimated budget, where available.
- Responsible Project Manager.
- Initial status.

The Development Manager may create the project and assign a Project Manager.

The system should support project initiation without requiring every project to have an elaborate planning document immediately.

### Stage 2 — Project planning

The assigned Project Manager prepares the execution plan.

This may include:

- Work packages.
- Tasks and dependencies.
- Milestones.
- Expected durations.
- Required resources.
- Contractors.
- Responsible supervisors.
- Budget allocations.
- Expected deliverables.

The Project Manager submits the plan for the appropriate review or approval.

Avoid inventing a universal approval policy. Existing approval mechanisms should be reused and made configurable where necessary.

### Stage 3 — Workforce and contractor engagement

The platform must accommodate different workforce arrangements.

Do not assume all construction workers are directly employed by BSK.

Potential arrangements include:

1. BSK-managed workers.
2. Contractor-managed workers.
3. Subcontractor teams.
4. Specialist technical personnel.
5. Temporary or daily labour.

The system should support assigning a contractor or workforce team to a project or work package.

It should also distinguish:

- A worker's employment or engagement arrangement.
- Their attendance.
- Their assigned work.
- Their actual work progress.
- Their payment or contractual compensation.

Attendance does not automatically mean a worker has completed a particular task.

Likewise, task completion should not automatically determine payment unless an explicit approved business rule establishes that relationship.

### Stage 4 — Procurement and resource allocation

The Project Manager or Site Supervisor identifies resource requirements.

Depending on the existing permission and approval structure, a request may be created for:

- Construction materials.
- Tools.
- Equipment.
- Services.
- Contractor support.

The request moves through the appropriate review and procurement workflow.

The system should distinguish:

- Requested quantities.
- Approved quantities.
- Purchased quantities.
- Received quantities.
- Available stock.
- Reserved stock.
- Issued stock.
- Consumed quantities.
- Returned quantities.
- Damaged or lost quantities.

Do not represent all these states using one editable quantity field.

Where inventory functionality already exists, review whether it maintains a traceable movement history.

Material adjustments should retain their reason, author, timestamp, and relevant approval history.

### Stage 5 — Daily site execution

This is one of the most important areas of the platform.

The Site Supervisor should have a practical daily workflow.

A proposed scenario:

**Morning**

1. Open or start the site's daily work record.
2. Record workers or deployed teams present.
3. Record contractor teams on site.
4. Review the day's planned activities.
5. Assign work to individuals, teams, or contractors.
6. Record the materials and equipment required.
7. Capture relevant site conditions or initial observations.

**During the day**

1. Record work progress.
2. Record additional resource requests.
3. Record material issues and returns.
4. Record equipment checkout, assignment, and return where applicable.
5. Capture delays or unexpected events.
6. Record quality and safety observations.
7. Attach supporting photographs or documents.

**End of day**

1. Record completed and partially completed work.
2. Record actual quantities achieved where measurable.
3. Reconcile materials used, remaining, returned, or damaged.
4. Record equipment condition and return status.
5. Record outstanding issues.
6. Prepare the daily site report.
7. Submit the report for review.

The daily site report should aggregate information from actual application records wherever possible.

Do not force supervisors to manually re-enter information already recorded in attendance, tasks, materials, and equipment workflows.

### Stage 6 — Review, verification, and reporting

The Project Manager reviews submitted site reports.

They should be able to:

- Review attendance and workforce deployment.
- Review task progress.
- Review quantities completed.
- Review resource movements.
- Review photographs and evidence.
- Identify incomplete or inconsistent records.
- Return reports for correction.
- Add comments.
- Accept or flag reports.
- Escalate relevant issues.

Where an engineer or technical officer is responsible for verifying technical work, the application should support a separate verification step.

Do not automatically treat a supervisor's reported progress as independently verified progress.

---

## 7. Materials, inventory, and equipment

Review the existing procurement, inventory, and resource modules against the following operational requirements.

### Materials

A practical materials workflow should support:

1. Material request.
2. Request review and approval.
3. Procurement.
4. Delivery.
5. Goods received.
6. Storage or stock allocation.
7. Reservation for a project or work package.
8. Issue to a supervisor or work team.
9. Recording actual consumption.
10. Return of unused material.
11. Recording damaged, missing, or wasted material.

The application should retain a traceable transaction history.

A material quantity should not simply be overwritten to represent a new state.

Support different units of measurement where appropriate, including:

- Bags.
- Pieces.
- Cubic metres.
- Tonnes.
- Metres.
- Litres.
- Units.

Avoid assuming every material is measured in the same way.

### Equipment and tools

Distinguish reusable equipment from consumable materials.

Equipment examples:

- Excavators.
- Compactors.
- Generators.
- Concrete mixers.
- Vehicles.
- Hand tools.

A practical initial workflow:

1. Register equipment.
2. Record its availability and condition.
3. Assign it to a project or work area.
4. Record who is responsible for it.
5. Record checkout and return.
6. Record condition on return.
7. Report damage or faults.

More advanced functionality such as fuel tracking, operating hours, scheduled maintenance, and service history can be phased in if not already implemented.

Do not overcomplicate the initial equipment workflow.

---

## 8. Workforce and attendance

Review whether the existing workforce module reflects the different arrangements described above.

A flexible model should support:

- BSK-managed workers.
- Contractor workers.
- Subcontractor workers.
- Temporary workers.
- Site supervisors.
- Technical personnel.

The initial operational approach should not require every worker to have an individual application account or mobile device.

A supervisor-assisted attendance workflow may be more practical initially.

The system should support recording:

- Worker or team.
- Project.
- Site.
- Date.
- Attendance status.
- Time information where captured.
- Recording user.
- Relevant notes.

Individual worker self-service or clock-in can be introduced later if validated by actual operating needs.

Do not introduce biometric attendance, GPS restrictions, or complex time tracking without a real requirement.

Keep attendance, work assignment, task completion, and payroll conceptually separate.

---

# PART C — INVESTOR TRANSPARENCY

## 9. Understand the different investor and development partner relationships

The investor side must accommodate multiple kinds of relationships.

Potential categories include:

### A. Development-level capital investors

People or organizations that invest in the wider BSK City development.

They may need access to approved information about overall development progress.

### B. Project-specific financiers

Investors or financiers whose capital is associated with a particular construction project.

Example: financing an infrastructure or building project.

They may need access to information relevant to that particular project.

### C. Property or plot-related investors

People whose relationship with BSK concerns a particular property, plot, or development opportunity.

Be careful not to automatically classify every property purchaser as a financial investor. Their legal and commercial relationship must follow the actual agreement and BSK's terminology.

### D. Development partners

Organizations or individuals participating in development activities through partnership, joint development, or another agreed arrangement.

They may require access to information relevant to their partnership.

### Data-model principle

A single person or organization may have more than one relationship with BSK City.

For example, the same investor may:

- Have a development-level investment.
- Finance a particular project.
- Have a property-related interest.

Avoid creating a completely separate account for each relationship.

The application should support a user or organization having multiple investment or development relationships, each with its own associated records, permissions, documents, and disclosure scope.

Review the existing organization, user, investor, and project models before deciding how to implement this.

Do not assume a specific ownership percentage, return arrangement, investment structure, or legal status.

Investment amount, project budget, expenditure, ownership, and expected returns are different concepts and must not be conflated.

---

## 10. Investor portal experience

The investor experience should be professional, simple, and focused on relevant information.

An authorized investor should be able to sign in and see the development relationships associated with their account.

A possible structure:

### Investor dashboard

- Overall development overview, if authorized.
- Associated investments or development relationships.
- Relevant project progress.
- Recent approved updates.
- Upcoming milestones.
- Important announcements.
- Recent documents.
- Notifications.

### Investment / relationship details

Each relationship should show only information authorized for that particular relationship.

Potential information:

- Relationship or investment name.
- Associated development, project, or property.
- Agreement details.
- Relevant documents.
- Approved progress updates.
- Authorized financial summaries.
- Important communications.

### Development progress

Investors may see:

- Project name.
- Project description.
- Current public-facing status.
- Approved milestones.
- Progress photographs.
- Approved videos.
- Relevant completion information.
- Expected next activities.
- Management-approved explanations of delays or changes.

### Documents

Support controlled access to documents such as:

- Investment agreements.
- Approved reports.
- Relevant project documents.
- Official announcements.
- Other documents specifically authorized for the relationship.

### Communication

Consider a structured announcements or investor-update mechanism.

The initial implementation should not require a complicated real-time messaging system.

A well-designed announcement and update system may be sufficient for the MVP.

---

## 11. Internal data must not automatically become investor-facing data

This is a critical requirement.

Investors must not automatically see:

- Individual worker attendance.
- Individual worker records.
- Internal task assignments.
- Internal site discussions.
- Material issue transactions.
- Supplier quotations.
- Procurement negotiations.
- Internal expenses.
- Unapproved budgets.
- Payment requests.
- Internal approval discussions.
- Sensitive contractor information.
- Unresolved internal incidents.
- Private management notes.

These records may contribute to management's understanding of project progress, but that does not make them suitable for external disclosure.

### Proposed disclosure workflow

The platform should support a controlled flow:

**Internal site activity → Project Manager review → Management approval → Investor-facing update**

For example:

1. A Site Supervisor submits a daily report.
2. The Project Manager reviews the reported work and evidence.
3. Project progress and milestone records are updated or verified as appropriate.
4. Authorized management reviews information intended for investors.
5. Management approves a progress update.
6. The approved update becomes visible to the relevant investors or development partners.

An update may be associated with:

- The overall BSK City development.
- A particular project.
- A particular investment relationship.
- A particular investor or partner group.

The application must support selecting the intended audience rather than automatically publishing everything to everyone.

### Approval and auditability

External updates should retain:

- Author.
- Reviewer, where applicable.
- Approval status.
- Approval date.
- Publication date.
- Intended audience.
- Associated development or project.
- Attachments.
- Revision history where practical.

Only authorized users should publish or withdraw investor-facing content.

If a published update requires correction, preserve an appropriate audit trail rather than silently rewriting its history.

---

## 12. Progress measurement and investor reporting

Do not use a single arbitrary percentage to represent every aspect of a construction project.

The system should distinguish at least:

### Physical progress

How much of the actual planned construction scope has been completed?

For example, a road development project may be divided into measurable work packages and milestones.

Each milestone may have:

- Defined scope.
- Expected completion.
- Responsible party.
- Weight or contribution to overall project progress.
- Completion evidence.
- Verification status.

Where weighted progress is used, the weights should be defined and approved by the appropriate project authority.

Avoid allowing arbitrary progress percentages without supporting records.

### Financial progress

Financial progress is not the same as physical construction completion.

The application should distinguish, where the existing financial module supports them:

- Approved budget.
- Budget revisions.
- Purchase commitments.
- Payment requests.
- Approved payments.
- Recorded expenditure.

Any financial summary shown to investors must be explicitly authorized and should clearly explain what it represents.

### Schedule progress

The platform should also be able to communicate whether a project or milestone is:

- On schedule.
- At risk.
- Delayed.
- Completed.

The calculation or classification should be based on available schedule and progress records.

Do not automatically claim that a project is on schedule merely because a task has been marked complete.

### Investor update example

An investor-facing update might say:

"Internal Road Development — Progress Update

The project has completed the approved site preparation activities for the current work section. Drainage works are progressing, with the next milestone focused on completing the remaining planned drainage section.

The project team is monitoring the outstanding activities and will provide another update following the next milestone review."

This is an illustrative example only. Never use fictional progress statements as verified BSK City information.

---

# PART D — DASHBOARDS, REPORTS, AND USER EXPERIENCE

## 13. Dashboards should reflect responsibility

Review the existing dashboards and make sure they answer the questions each user needs to act on.

### Development Manager dashboard

- Overall development status.
- Active projects.
- Project health.
- Major milestones.
- Budget summaries, subject to permissions.
- Escalated risks and issues.
- Pending approvals.
- Recently submitted reports.
- Investor communication awaiting approval.

### Project Manager dashboard

- Assigned projects.
- Project progress.
- Upcoming milestones.
- Delayed or at-risk activities.
- Pending site reports.
- Resource requests.
- Procurement status.
- Budget position, subject to permissions.
- Issues requiring attention.

### Site Supervisor dashboard

- Assigned sites.
- Today's work.
- Attendance.
- Assigned teams.
- Active tasks.
- Material requests.
- Equipment assigned.
- Outstanding site issues.
- Daily report submission.

### Procurement dashboard

- Pending requests.
- Purchase orders or procurement records.
- Supplier activities.
- Expected deliveries.
- Goods received.
- Stock levels.
- Material allocations.
- Outstanding procurement tasks.

### Finance dashboard

- Pending payment requests.
- Approval queues.
- Budget allocations.
- Commitments.
- Recorded expenditure.
- Financial summaries.
- Audit history.

### Investor dashboard

- Relevant investments or development relationships.
- Approved project updates.
- Milestone progress.
- Relevant documents.
- Announcements.
- Authorized financial summaries.

Do not force all these dashboards into one generic screen with many unrelated cards.

Reuse the existing UI architecture and navigation where possible.

---

# PART E — FLEXIBILITY AND IMPLEMENTATION PRINCIPLES

## 14. Design for different operating arrangements

Because BSK City's internal practices are not yet confirmed, avoid hard-coding assumptions that may later prove incorrect.

Examples:

- BSK may employ its own workforce, use contractors, or use both.
- A contractor may manage their own workers.
- Some materials may be stored centrally; others may be delivered directly to a work site.
- Some equipment may be owned by BSK; other equipment may be rented.
- Some approvals may be handled by the Project Manager; others may require executive approval.
- Investor disclosure may differ depending on the actual agreement.
- A project may have several sites, work packages, or contractors.
- The same person may manage more than one responsibility.

The application should provide sensible defaults and configurable assignments without becoming an excessively complex enterprise system.

Do not create a large generic workflow engine unless there is a demonstrated requirement.

---

## 15. Technical and security requirements

Preserve the existing technology stack:

- Django.
- Django REST Framework.
- PostgreSQL.
- JWT authentication.
- Redis.
- Celery.
- React.
- TypeScript.
- Vite.
- Tailwind CSS.
- Docker Compose.

Maintain the existing modular monolith.

### Authorization

Backend authorization remains authoritative.

Investor permissions must be separate from internal construction permissions.

Enforce access restrictions on:

- API endpoints.
- Querysets.
- Individual records.
- File downloads.
- Documents and attachments.
- Reports.
- Exports.
- Dashboard data.

Do not rely on frontend visibility controls alone.

A contractor must only see assigned projects and authorized records.

An investor must only see information associated with their authorized relationships.

A user with access to one investment must not automatically gain access to another investment belonging to a different person or organization.

### Audit history

Important actions should remain auditable, including:

- Project creation and assignment.
- Changes to project scope and schedules.
- Approval decisions.
- Resource movements.
- Attendance submissions and corrections.
- Site report submissions and reviews.
- Financial actions.
- Investor update creation, approval, publication, and correction.
- Changes to investor access and relationship permissions.

### Data quality

- Do not silently overwrite important historical records.
- Preserve transaction history.
- Validate quantities and status transitions.
- Avoid duplicate records.
- Use database transactions where operations involve multiple related changes.
- Preserve file permissions and secure download behavior.
- Keep seed data clearly fictional.

---

## 16. Mobile and field usability

The platform must be usable on desktop, tablet, and mobile browsers.

Site Supervisors may be using phones while working in the field.

Prioritize:

- Clear daily workflows.
- Large, usable controls.
- Minimal unnecessary navigation.
- Quick access to assigned work.
- Simple attendance recording.
- Easy report submission.
- Easy photo attachment.
- Clear task and resource statuses.

Do not promise offline operation unless it is actually implemented and tested.

Do not introduce native Flutter applications or complex real-time functionality as part of this refinement unless separately justified.

---

# PART F — HOW TO WORK ON THE EXISTING MVP

## 17. First perform a product and implementation gap assessment

Do not immediately start changing code.

First compare the current implementation with the direction in this prompt and the accompanying conversation.

Produce a structured assessment containing:

### A. Existing functionality

Identify which of the proposed workflows are already supported.

For each area, state:

- Existing models.
- Existing APIs.
- Existing frontend screens.
- Existing permissions.
- Existing tests.
- What works adequately.
- What needs refinement.

### B. Missing or incomplete functionality

Identify functionality that is genuinely missing or insufficient.

Separate:

- Missing data relationships.
- Missing business logic.
- Missing permission rules.
- Missing user workflows.
- Missing frontend experiences.
- Missing reporting capabilities.
- Missing tests.

### C. Conflicts and design problems

Identify any existing implementation that conflicts with the new direction.

Examples might include:

- A rigid organizational hierarchy.
- A project model that cannot support multiple sites.
- An inventory model that does not preserve stock movement history.
- Attendance records that cannot distinguish contractor workers.
- Progress records that are not linked to measurable work.
- Investor information that is mixed with internal operational data.
- Dashboards that expose information beyond a user's responsibility.

Do not assume these problems exist. Verify them.

### D. Recommended changes

For each proposed change, explain:

1. What currently exists.
2. What the problem or limitation is.
3. What should change.
4. Whether it requires a model change, API change, UI change, or permission change.
5. Whether existing data or functionality is affected.
6. How it will be tested.

### E. Prioritized implementation roadmap

Classify the changes into:

- **Priority 1 — Essential alignment:** required to make the current MVP support the agreed product direction safely.
- **Priority 2 — Operational improvements:** important improvements to make day-to-day construction workflows practical.
- **Priority 3 — Investor transparency:** investor relationships, controlled disclosure, investor updates, and the external experience.
- **Priority 4 — Later enhancements:** features that should wait until real operating requirements are validated.

Do not rebuild already completed functionality just to match this categorization.

---

## 18. Implementation approach

After completing the assessment, implement the required changes incrementally.

Follow these principles:

1. Reuse existing models and services whenever appropriate.
2. Extend existing workflows instead of creating parallel ones.
3. Keep backend and frontend changes consistent.
4. Maintain API compatibility where practical.
5. Add migrations carefully.
6. Preserve existing data.
7. Update tests alongside implementation.
8. Test authorization at the API level.
9. Test the actual workflows across the relevant user roles.
10. Update the implementation tracker with evidence.

Where a significant business decision is unknown, do not invent a BSK policy.

Instead:

- Identify the uncertainty.
- Choose a safe, flexible default if implementation can reasonably proceed.
- Make the assumption explicit.
- Avoid irreversible design decisions.
- Record the decision as requiring BSK confirmation.

Do not stop every time a small business detail is unknown. Use a reasonable, clearly documented provisional design.

However, if a decision affects legal ownership, financial entitlements, investment returns, contractual obligations, or disclosure rights, do not invent the answer.

---

## 19. Suggested implementation priorities

Use the existing `MASTER-TRACKER.md` and implementation plan to determine how these priorities fit into the actual project.

### Priority 1 — Align the construction operating model

Review and refine:

- Development/project/site relationships.
- Development Manager, Project Manager, and Site Supervisor responsibilities.
- Project and site assignments.
- Contractor and subcontractor relationships.
- Workforce deployment and attendance.
- Work packages, tasks, and milestones.
- Daily site reporting.
- Material movement and consumption.
- Equipment assignment and return.
- Project progress verification.

### Priority 2 — Improve day-to-day operational workflows

Focus on the actual sequence of work rather than isolated CRUD screens.

Ensure a user can complete a realistic workflow:

Project Manager prepares work → Supervisor receives assigned work → Workforce is deployed → Materials and equipment are allocated → Work is executed → Progress is recorded → Daily report is submitted → Project Manager reviews it.

The relevant screens and APIs should support this sequence without requiring unnecessary duplicate entry.

### Priority 3 — Implement investor relationships and transparency

Review the existing platform for any investor-related functionality.

Extend it to support:

- Multiple investor relationship types.
- One user or organization with multiple relationships.
- Development-level and project-specific access.
- Relationship-scoped documents.
- Management-approved investor updates.
- Approved project milestones and progress.
- Announcements.
- Controlled financial disclosure.
- Secure investor dashboards.

The investor experience may be a dedicated area within the existing React application unless the existing architecture or a demonstrated requirement justifies another frontend.

Do not introduce a second frontend or backend merely for architectural neatness.

### Priority 4 — Improve executive reporting

Ensure internal management can understand:

- Development-wide project status.
- Project delivery progress.
- Schedule risks.
- Resource utilization.
- Procurement status.
- Financial position.
- Issues requiring intervention.
- Investor communications awaiting approval.

External investor reports must remain separate from internal management reports.

---

# PART G — ACCEPTANCE CRITERIA

## 20. What the evolved MVP must demonstrate

The platform should ultimately be capable of demonstrating the following scenarios using clearly labeled fictional seed data.

### Scenario 1 — Development-level project oversight

1. Development Manager opens the development dashboard.
2. Reviews multiple construction projects.
3. Creates or reviews a project.
4. Assigns a Project Manager.
5. Monitors project-level progress and escalated issues.

### Scenario 2 — Project planning and assignment

1. Project Manager opens an assigned project.
2. Creates or reviews work packages.
3. Defines tasks and milestones.
4. Assigns supervisors, contractors, and other responsible personnel.
5. Submits the plan for the appropriate review.

### Scenario 3 — Daily site execution

1. Site Supervisor opens an assigned site.
2. Records deployed workers and contractor teams.
3. Reviews the day's activities.
4. Assigns tasks.
5. Records material and equipment requirements.
6. Records progress and site observations.
7. Submits a daily site report with supporting evidence.

### Scenario 4 — Procurement and inventory accountability

1. A supervisor or authorized user requests materials.
2. The request is reviewed and approved.
3. Procurement records the relevant purchasing and delivery activity.
4. Goods are received.
5. Materials are allocated and issued.
6. Consumption, returns, and adjustments are recorded.
7. Authorized management can trace the material movement history.

### Scenario 5 — Project Manager review

1. Project Manager receives a submitted daily report.
2. Reviews progress, attendance, resource use, and evidence.
3. Requests correction or accepts the report.
4. Records relevant comments.
5. Updates or verifies project progress as appropriate.
6. Escalates relevant issues.

### Scenario 6 — Investor with a development-level relationship

1. An investor signs in.
2. Sees their authorized development relationship.
3. Reviews approved development-wide progress.
4. Reads approved announcements.
5. Accesses authorized documents.

### Scenario 7 — Investor with a project-specific relationship

1. An investor signs in.
2. Sees their authorized project relationship.
3. Reviews approved progress for that project.
4. Accesses relevant approved milestones and documents.
5. Cannot access unrelated projects or internal operational records.

### Scenario 8 — Management-approved investor update

1. Internal site activity is recorded.
2. A Project Manager reviews the relevant evidence.
3. Appropriate progress information is prepared.
4. Authorized management reviews and approves the update.
5. The update is published to the intended investor audience.
6. Its author, approval, publication, and audience history are retained.

### Scenario 9 — Permission isolation

Demonstrate that:

- A Site Supervisor cannot access unauthorized financial functions.
- A Contractor cannot access another contractor's assigned project.
- A Project Manager cannot access unrelated projects unless explicitly authorized.
- An Investor cannot access internal attendance, procurement, financial approval, or operational records.
- An Investor cannot access another investor's private relationship or documents.
- Removing an investor's relationship access prevents further unauthorized access, including through direct API requests and file URLs.

These scenarios should be tested at the backend/API level as well as in the UI.

---

## 21. Documentation and tracker updates

As changes are implemented:

- Update `MASTER-TRACKER.md`.
- Update `implementation-plan.md` where the scope or sequencing changes.
- Update `architecture.md` only when architectural decisions actually change.
- Document important business assumptions and unresolved decisions.
- Add or update API documentation.
- Add tests for new business logic and permissions.
- Update seed data only where needed for realistic demonstrations.

Keep the tracker authoritative for implementation status.

Do not mark deployment or business-owner approval tasks complete merely because local development tests pass.

---

# FINAL INSTRUCTION

The goal is not to make the application look like a large enterprise construction platform.

The goal is to build a practical, credible, secure system that BSK City could realistically begin using and gradually expand as its construction and development activities grow.

Think in terms of actual people, responsibilities, decisions, records, and workflows.

Prioritize operational usefulness over feature count.

Keep internal construction operations and investor transparency connected through reliable project information, but separate them through permissions, approval, and controlled disclosure.

Most importantly:

**Evolve the existing MVP. Do not rebuild it. Understand what has already been completed, identify what genuinely needs to change, and make targeted, tested improvements.**

Begin with the repository audit and gap assessment before modifying code.