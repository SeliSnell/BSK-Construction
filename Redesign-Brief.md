# BSK CONSTRUCTION PLATFORM — COMPLETE UX/UI TRANSFORMATION & REDESIGN BRIEF

## 1. PROJECT CONTEXT

You are working on the existing BSK Construction & Project Management Platform.

Your task is to transform the existing application's UX/UI into a modern, intuitive, workflow-driven construction operations platform.

This is NOT a request to simply refresh colours, improve styling, add animations or make the existing dashboard look more attractive.

We want to fundamentally improve how people interact with the platform.

The objective is to make the platform:

- Extremely easy to understand and use.
- Practical for people working physically on construction sites.
- Mobile-first for field operations.
- Professional and sophisticated for management.
- Workflow-driven rather than dashboard-driven.
- Suitable for users with different levels of technical literacy.
- Consistent across all modules and user roles.
- Visually modern without introducing unnecessary complexity.

I will also share a previous ChatGPT brainstorming conversation with you. Treat that conversation as additional product and UX context. Read it carefully before making implementation decisions.

The existing codebase is the source of truth for what has actually been implemented. Do not assume that every feature discussed in the brainstorming conversation already exists.

---

## 2. THE CORE PRODUCT VISION

We want BSK Construction to feel like two complementary products operating on one platform:

### A. Desktop: Construction Operations Command Centre

The desktop experience should be designed primarily for:

- Management.
- Project managers.
- Engineers.
- Procurement officers.
- Finance officers.
- Administrative personnel.

It should provide a comprehensive overview of construction operations while making it easy to perform actual work.

Desktop users should be able to:

- Understand the status of projects.
- Monitor construction activities.
- Manage workforce and resources.
- Review and approve submissions.
- Monitor procurement and expenditure.
- Investigate issues and delays.
- Review reports and project performance.
- Make operational decisions.

The desktop experience can accommodate more information, but it must remain organised, intuitive and action-oriented.

### B. Mobile: Field Operations Assistant

The mobile experience should primarily serve people physically working on construction sites.

Examples include:

- Site supervisors.
- Engineers.
- Field officers.
- Construction workers.
- Equipment operators.
- Other authorised site personnel.

The mobile experience must prioritise:

- Large touch targets.
- Simple navigation.
- Minimal typing.
- Quick actions.
- Guided workflows.
- Photo capture and evidence submission.
- Attendance and time tracking.
- Activity updates.
- Material and equipment reporting.
- Issue reporting.

Do not simply shrink the desktop application to fit a mobile screen.

Design the mobile experience intentionally around field operations.

A person who is not particularly computer-literate should be able to open the application and understand what to do within seconds.

---

## 3. UX DESIGN PHILOSOPHY

All design decisions should follow these principles.

### Principle 1: Action over information

Do not make users interpret dashboards before they can perform their responsibilities.

Show them what needs their attention and what they can do next.

### Principle 2: Workflow before dashboards

The platform should be organised around actual construction processes, not merely database models.

Instead of designing around CRUD operations, design around real activities such as:

- Starting a workday.
- Recording site progress.
- Assigning work.
- Requesting materials.
- Receiving deliveries.
- Recording material consumption.
- Tracking equipment.
- Reporting site problems.
- Conducting inspections.
- Approving requests.
- Reviewing project performance.

### Principle 3: Minimum effort, maximum output

Reduce the number of steps required to complete everyday tasks.

Use:

- Sensible defaults.
- Context-aware forms.
- Reusable information.
- Preselected project/site information where appropriate.
- Inline actions.
- Progressive disclosure.
- Guided submissions.
- Clear confirmation messages.

Avoid unnecessarily long forms.

### Principle 4: Role-aware experiences

Different people should see different interfaces according to their responsibilities and permissions.

Do not give every user the same dashboard and navigation structure.

### Principle 5: Simplicity without sacrificing operational control

The interface should be simple, but the underlying application must maintain:

- Accurate records.
- Approval workflows.
- Audit trails.
- Data relationships.
- Role-based access control.
- Operational accountability.
- Financial accountability.

Never sacrifice business logic or data integrity to achieve visual simplicity.

---

## 4. VISUAL DESIGN DIRECTION

Establish a consistent visual identity for BSK Construction.

We want something that feels like professional construction and engineering software.

Avoid generic admin-dashboard aesthetics.

### Suggested colour direction

- Primary: Deep navy / engineering blue.
- Accent: Construction amber / warm gold.
- Main background: Soft grey or off-white.
- Surfaces: White cards and subtle borders.
- Success: Natural green.
- Warning: Amber.
- Critical: Muted red.

Use the existing BSK branding where available. Inspect the existing application before replacing established branding.

### Visual characteristics

- Clean layouts.
- Generous spacing.
- Strong visual hierarchy.
- Readable typography.
- Rounded but professional cards.
- Subtle borders and shadows.
- Clear status indicators.
- Meaningful icons.
- Consistent component spacing.
- Well-designed empty states.
- Helpful loading and error states.

Avoid:

- Excessive gradients.
- Excessive glassmorphism.
- Overuse of colourful cards.
- Unnecessary decorative elements.
- Tiny typography.
- Dense tables everywhere.
- Excessive charts.
- Too many navigation items.
- Unnecessary animations.

The platform should feel premium, dependable and practical.

Use a light theme as the default, especially for field operations. Maintain support for dark mode if the existing application already implements it.

---

## 5. APPLICATION NAVIGATION ARCHITECTURE

Redesign the navigation around three levels.

### Level 1: Personal Workspace

This is the user's personal operational environment.

Potential destinations:

- Home.
- My Work.
- Notifications / Activity.
- Profile.

### Level 2: Project Workspace

This represents a particular project or construction site.

Potential sections:

- Project Overview.
- Activities and Tasks.
- Daily Site Reports.
- Workforce.
- Materials and Inventory.
- Equipment.
- Procurement.
- Quality and Inspections.
- Issues.
- Finance.
- Reports and Evidence.

### Level 3: Individual Work Item

This is the detailed experience for a particular activity, request, inspection, issue or other operational record.

Provide relevant information such as:

- Description.
- Project and site.
- Assigned people.
- Current status.
- Supporting evidence.
- Related materials.
- Related equipment.
- History.
- Comments.
- Available actions.

Maintain logical navigation between these levels.

Users should never feel lost or have to repeatedly reselect their project.

---

## 6. DESKTOP APPLICATION SHELL

Redesign the desktop application shell.

Explore a professional sidebar-based layout.

Suggested navigation:

1. Home.
2. My Work.
3. Projects & Sites.
4. Site Operations.
5. Workforce.
6. Resources & Inventory.
7. Finance & Procurement.
8. Quality & Approvals.
9. Reports & Insights.
10. Settings.

This is a conceptual structure, not a mandatory exact list.

Inspect the actual implemented modules and organise navigation around existing functionality.

### Desktop shell requirements

Include:

- Consistent application branding.
- User profile and account controls.
- Notifications.
- Project/site selector.
- Context-aware page titles.
- Breadcrumbs where useful.
- Global quick actions.
- Responsive sidebar.
- Clear active navigation state.

Do not expose modules the current user cannot access.

Avoid excessively deep navigation.

The application should maintain context when users move between sections of the same project.

---

## 7. MOBILE APPLICATION SHELL

Create a genuinely mobile-optimised experience.

Suggested bottom navigation:

1. Home.
2. My Work.
3. Actions.
4. Activity.
5. Profile.

The central Actions destination should be prominent.

However, its contents must be determined by the current user's permissions and responsibilities.

### Example: Site supervisor actions

- Clock In / Clock Out.
- Record Daily Progress.
- Record Material Usage.
- Record Equipment Usage.
- Report Site Issue.
- Submit Daily Report.

### Example: Procurement officer actions

- Create Material Request.
- Receive Delivery.
- Issue Materials.
- Register Equipment.
- Review Procurement.

### Example: Engineer actions

- Inspect Work.
- Review Submission.
- Approve Work.
- Report Defect.
- Review Activities.

Do not expose all possible actions to everyone.

Keep navigation consistent while adapting available actions to the user.

---

## 8. ROLE-BASED HOME EXPERIENCES

Redesign home screens around actual responsibilities.

Do not create a universal dashboard for all users.

Inspect the existing user roles, permissions and authentication system before implementing role-specific experiences.

The following are proposed experience categories. Map them to the actual roles supported by the application.

### A. Site Supervisor Home

Prioritise:

- Assigned project/site.
- Clock-in status.
- Today's activities.
- Workforce attendance.
- Material availability.
- Equipment availability.
- Pending reports.
- Issues requiring attention.

Prominent actions:

- Record Progress.
- Manage Attendance.
- Record Material Usage.
- Record Equipment Usage.
- Report Issue.

### B. Engineer / Project Manager Home

Prioritise:

- Assigned projects.
- Activities requiring attention.
- Inspection requests.
- Pending approvals.
- Project milestones.
- Delayed activities.
- Site reports.
- Outstanding issues.

Prominent actions:

- Assign Activity.
- Review Submission.
- Inspect Work.
- Approve Request.
- Raise Issue.

### C. Procurement / Inventory Home

Prioritise:

- Material requests.
- Pending deliveries.
- Stock availability.
- Material movements.
- Equipment allocation.
- Low-stock warnings.
- Supplier-related activities.

Prominent actions:

- Receive Delivery.
- Issue Materials.
- Create Purchase Request.
- Register Equipment.

### D. Finance Home

Prioritise:

- Pending financial approvals.
- Project expenditure.
- Budget status.
- Procurement commitments.
- Payment records.
- Financial exceptions.

Prominent actions:

- Review Expense.
- Review Purchase Request.
- Record Payment.
- Review Project Costs.

### E. Management Home

Prioritise:

- Overall project health.
- Construction progress.
- Budget performance.
- Important delays.
- Outstanding approvals.
- Workforce overview.
- Resource availability.
- Recent project activity.

Management can access detailed reports and analytics without making these the primary interaction pattern for everyone else.

---

## 9. INTRODUCE A UNIVERSAL "MY WORK" EXPERIENCE

This is one of the most important parts of the redesign.

Create a centralised My Work experience.

It should aggregate responsibilities from different operational modules.

Examples:

- Assigned activities.
- Tasks due today.
- Pending submissions.
- Material requests awaiting action.
- Inspections requiring attention.
- Approvals.
- Outstanding issues.
- Upcoming responsibilities.

Organise information using understandable categories such as:

- Needs attention.
- To do.
- In progress.
- Completed.

Each item should provide enough context to understand what is required.

Allow users to open the relevant record or perform an authorised action directly.

The My Work interface must be role-aware.

Do not simply build another generic task-management module disconnected from existing construction workflows.

Reuse existing task, activity, approval and workflow structures wherever possible.

---

## 10. REDESIGN CORE FIELD WORKFLOWS

Prioritise these workflows.

### Workflow A: Starting the workday

A site supervisor should be able to:

1. Open the application.
2. See their assigned site.
3. Clock in.
4. Review today's activities.
5. Review relevant workforce and resource information.

Consider location verification and QR-based attendance where supported.

Do not make GPS mandatory for every action.

### Workflow B: Daily site reporting

Create a guided daily reporting experience.

Suggested steps:

1. Select/review today's work activities.
2. Record work completed and progress.
3. Record workers involved.
4. Record materials used.
5. Record equipment used.
6. Capture photos and supporting evidence.
7. Report challenges or delays.
8. Review and submit.

Keep the workflow as short as possible.

Do not force users to fill in irrelevant fields.

Where existing records already contain the required information, reuse it.

### Workflow C: Activity progress updates

An activity detail screen should communicate:

- What work is being done?
- Where is it happening?
- Who is responsible?
- What is the current progress?
- What has already been reported?
- What needs to happen next?

Provide prominent actions:

- Update Progress.
- Add Evidence.
- Report Issue.

Distinguish clearly between:

- Reported progress.
- Reviewed/verified progress.
- Approved or completed work.

Never silently treat a supervisor's reported progress as independently verified progress.

### Workflow D: Material usage

Make recording material usage extremely simple.

A user should be able to:

1. Select a material.
2. Enter quantity.
3. Select the relevant activity/site section.
4. Add a note or evidence if necessary.
5. Submit.

Reuse available inventory and project context.

Where appropriate, update connected stock and usage records through existing business rules.

Prevent invalid stock movements and preserve transaction history.

### Workflow E: Equipment usage

Provide a simple workflow for:

- Selecting equipment.
- Recording its assignment or usage.
- Identifying the responsible operator.
- Recording operating hours or usage duration where applicable.
- Reporting equipment problems.
- Recording maintenance requirements.

### Workflow F: Issue reporting

Allow users to report problems using a simple interface.

Issue categories may include:

- Material shortage.
- Equipment failure.
- Safety concern.
- Work obstruction.
- Quality problem.
- Unexpected site condition.

Support:

- Photo attachments.
- Short descriptions.
- Voice notes where feasible.
- Project/activity association.
- Priority.
- Assignment.
- Status tracking.

A basic issue lifecycle could be:

Reported → Under Review → Assigned → Resolved.

Use existing workflow states if already implemented.

### Workflow G: Approvals

Redesign approvals as decision-oriented experiences.

An approval screen should provide:

- What is being requested?
- Who requested it?
- Which project/site is involved?
- Why is it needed?
- Relevant quantities and costs.
- Supporting evidence.
- Approval history.

Provide clear actions such as:

- Approve.
- Reject.
- Request Changes.

Enforce the existing approval permissions and audit requirements.

---

## 11. INTRODUCE A PROJECT ACTIVITY TIMELINE

Explore a chronological project activity feed.

Instead of forcing users to navigate several modules to understand what happened, provide a unified view of important project events.

Examples:

- Worker clock-ins.
- Work started.
- Activity progress submitted.
- Materials issued.
- Equipment allocated.
- Deliveries received.
- Inspections completed.
- Issues reported.
- Approvals granted.
- Milestones reached.

Each timeline item should link to its original record.

Use existing event/activity data where possible.

Do not fabricate historical events or create misleading project activity.

Distinguish between operational events, submitted reports and verified milestones.

---

## 12. MOBILE-FIRST AND FIELD USABILITY

The mobile application must be practical in actual construction environments.

Important considerations:

- Large touch targets.
- Readable typography.
- Strong contrast.
- Minimal typing.
- Clear feedback after actions.
- Camera integration.
- File and photo attachments.
- Responsive layouts.
- Simple selectors.
- Minimal modal complexity.
- Clear confirmation and error messages.

Where appropriate, use bottom sheets for quick selections and full-screen guided flows for more involved submissions.

### Offline readiness

Evaluate the existing architecture and identify what is required to support offline field operations.

The desired experience should eventually support:

- Saving incomplete reports locally.
- Queuing submissions.
- Capturing photos offline.
- Synchronising when connectivity returns.
- Showing sync status.
- Handling failed submissions.
- Preventing duplicate transactions.

Do not claim a workflow is offline-capable unless it actually is.

If offline infrastructure does not currently exist, treat this as a planned implementation rather than pretending it has been delivered.

---

## 13. CONNECTED DATA AND CROSS-MODULE EXPERIENCES

The UX should make the underlying platform feel connected.

For example:

When a supervisor records material usage, the appropriate connected records should be updated according to the existing business rules.

Potential relationships:

- Material consumption.
- Inventory transactions.
- Activity resource usage.
- Daily site reports.
- Project expenditure, where applicable.
- Project activity timeline.

Similarly, when an activity is completed:

- The relevant activity status should be updated.
- Required evidence should be available.
- Verification should be possible.
- Related milestones should reflect the appropriate status.

Do not implement duplicate data models just to make the UI easier.

Use the existing backend services and data relationships.

Maintain proper separation between reported information, approved transactions and verified project progress.

---

## 14. DESIGN A CONSISTENT COMPONENT SYSTEM

Create or refine reusable components.

Potential components:

- ApplicationShell.
- DesktopSidebar.
- MobileBottomNavigation.
- ProjectSelector.
- UserMenu.
- NotificationPanel.
- QuickActionMenu.
- ActionCard.
- ActivityCard.
- WorkItemCard.
- StatusBadge.
- ProgressIndicator.
- EvidenceGallery.
- TimelineItem.
- ApprovalCard.
- ResourceCard.
- GuidedForm.
- EmptyState.
- ConfirmationDialog.
- BottomSheet.
- SearchAndFilter.
- ContextualInformationPanel.

Build these as reusable components rather than repeating slightly different implementations throughout the application.

Maintain consistent:

- Spacing.
- Typography.
- Colours.
- Borders.
- Radius.
- Iconography.
- Interaction behaviour.
- Responsive behaviour.

Avoid creating an unnecessarily complicated component abstraction system.

---

## 15. TECHNICAL IMPLEMENTATION REQUIREMENTS

Before implementing anything, inspect the existing project.

Understand:

- Frontend architecture.
- Backend architecture.
- Existing routes.
- Authentication.
- User roles.
- Permissions.
- Existing modules.
- Existing API endpoints.
- Data structures.
- Reusable components.
- Existing styling conventions.
- Existing mobile responsiveness.

The existing application is already an MVP.

This is a redesign and UX improvement exercise, not an invitation to rebuild the entire platform from scratch.

### Critical rules

1. Preserve all existing working functionality.
2. Do not remove backend features because they are not immediately visible in the new design.
3. Do not replace real API integrations with mock data.
4. Do not invent business logic.
5. Do not invent roles or permissions without checking the existing implementation.
6. Do not break authentication or authorisation.
7. Do not introduce duplicate backend functionality unnecessarily.
8. Do not hardcode project information.
9. Maintain existing API contracts unless a justified change is required.
10. Ensure all new interfaces use real application data.
11. Maintain loading, error and empty states.
12. Keep existing routes functional or provide appropriate redirects.
13. Maintain accessibility and responsive behaviour.
14. Do not create buttons that look functional but have no actual action.

If an intended UX feature requires backend functionality that does not exist, document that dependency and implement it only when it can be done safely within the existing architecture.

### Existing technology stack

Inspect the actual repository and preserve its established technology choices.

Do not introduce a new framework or replace existing libraries simply because you prefer another approach.

Follow the existing project's conventions for API communication, state management, routing and component architecture.

---

## 16. IMPLEMENTATION STRATEGY

Do not attempt to redesign every module simultaneously without understanding the current application.

Work in stages.

### PHASE 1: CODEBASE AND UX AUDIT

Inspect the complete existing application.

Identify:

- Existing pages.
- Existing modules.
- Existing navigation.
- Existing role-based experiences.
- Existing reusable components.
- Current UX problems.
- Inconsistent visual patterns.
- Poor mobile experiences.
- Unnecessary workflow complexity.

Produce a concise audit.

Map existing functionality to the proposed UX structure.

Identify what can be reused, what needs redesigning and what is genuinely missing.

### PHASE 2: APPLICATION SHELL

Implement:

- Updated design tokens.
- Consistent visual identity.
- Desktop application shell.
- Mobile application shell.
- Responsive navigation.
- Project/site selector.
- Global quick actions.
- User menu.
- Notification experience.

This establishes the foundation for the remaining redesign.

### PHASE 3: PERSONAL WORKSPACES

Redesign:

- Home experiences.
- My Work.
- Notifications and activity.
- Role-specific navigation.

Ensure the interface reflects the user's actual permissions.

### PHASE 4: FIELD OPERATIONS

Prioritise:

- Attendance.
- Activity details.
- Progress reporting.
- Daily site reports.
- Material usage.
- Equipment usage.
- Issue reporting.

These workflows should be particularly well optimised for smartphones.

### PHASE 5: MANAGEMENT OPERATIONS

Redesign:

- Project overview.
- Approvals.
- Procurement.
- Inventory management.
- Financial views.
- Quality and inspections.
- Reports and insights.

### PHASE 6: POLISH AND VALIDATION

Test:

- Desktop responsiveness.
- Mobile responsiveness.
- Tablet responsiveness.
- Different user roles.
- Navigation consistency.
- Form validation.
- Real API interactions.
- Error handling.
- Loading states.
- Existing feature compatibility.

Verify that previously working functionality remains intact.

---

## 17. IMPORTANT UX QUALITY STANDARD

Use these questions to evaluate every redesigned screen:

1. Can a first-time user understand this screen without assistance?
2. Is the primary action immediately obvious?
3. Can the user complete the intended task with minimal effort?
4. Is the information relevant to their role?
5. Does the screen work properly on an ordinary smartphone?
6. Are unnecessary fields and interactions removed?
7. Does the interface communicate the current state clearly?
8. Does every action have a meaningful outcome?
9. Is the data coming from the actual application?
10. Does the screen fit into the wider construction workflow?

Our guiding rule:

**Every screen should answer at least one of these questions:**

- What is happening?
- What needs my attention?
- What should I do next?

If a screen does not help answer any of these questions, reconsider its purpose.

---

## 18. HOW I WANT YOU TO WORK

I want you to behave like a combination of:

- Senior Product Designer.
- UX Researcher.
- Frontend Architect.
- Experienced Construction Software Product Engineer.

Do not approach this as a purely visual redesign.

Understand the operational context behind each feature.

Do not blindly follow the existing interface if there is a better way to organise the experience.

However, do not make assumptions about BSK's actual business processes. Where the real workflow is unknown, preserve existing behaviour or clearly identify your assumptions.

### First, do the following:

1. Inspect the existing repository and application.
2. Read the shared ChatGPT brainstorming conversation.
3. Understand the current implementation and functionality.
4. Produce a UX/UI audit.
5. Propose the revised application structure.
6. Identify the existing components and functionality that can be reused.
7. Identify the most important redesign opportunities.
8. Present a phased implementation plan.

After the audit and plan, proceed with the redesign in manageable stages.

Do not stop after producing a design proposal if the repository and development environment allow implementation.

Do not unnecessarily ask me to approve every small design decision. Make sensible professional decisions and explain important assumptions.

However, stop and ask when an implementation decision could materially change existing business logic, data integrity, permissions or operational workflows.

---

# FINAL PRODUCT OBJECTIVE

We are not trying to build another construction management dashboard.

We are building an intuitive construction operations platform that connects management, engineers, supervisors, procurement, finance and field personnel through simple, understandable workflows.

Someone working on a construction site should be able to use the mobile application to perform their daily responsibilities without fighting the software.

Someone managing several projects should be able to understand operational performance and make decisions without digging through endless tables.

The system should make complicated construction operations feel simple.

**Design for the people doing the work, not just the people looking at the numbers.**