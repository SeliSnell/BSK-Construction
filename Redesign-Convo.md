what would be the best UX/UI for the BSK construction platform that will feel simple and make sense to use on the field and every body on the platform.i want us to brainstorm on this.. the idea is to make things simple to use and no just show dashoards and tables.. if you get what i mean
Yes, I get exactly what you mean. And I think this is one of the most important design decisions we can make for the BSK Construction & Project Management Platform.

I want us to approach this differently from how most developers approach enterprise management software.

We shouldn't be designing a platform that people visit to look at information. We should be designing a platform that helps people get their work done.

There is a big difference.

A construction worker, site supervisor, engineer, procurement officer and project manager shouldn't all open the platform and be greeted with the same dashboard containing statistics, charts, tables and navigation menus.

They have different responsibilities, different working environments and different levels of technical familiarity.

Someone working under the sun at a construction site shouldn't have to navigate five pages, fill out a 20-field form and understand complicated terminology just to record that 15 bags of cement were used.

That's the kind of friction I want us to eliminate.

Let's break this down.

1. The fundamental UX philosophy
I would establish five principles for the entire platform.

Action over information

Instead of showing people information they must interpret, show them what they need to do next.

Mobile-first for field operations

The field experience should be excellent on an ordinary smartphone, not just a desktop computer.

Minimum effort, maximum output

Fewer fields, sensible defaults, reusable information, quick actions and guided workflows.

Role-aware experiences

Everyone sees the tools and information relevant to their responsibilities.

Workflow before dashboards

Organize the application around how construction work actually happens, rather than around database entities.

2. Different people, different experiences
This is where I would start restructuring the UX.

We should think about the platform as having different workspaces rather than one universal dashboard.

Here is how I imagine the experience.

Field Teams Lose Bids While Stuck with Desktop Tools - BidNext
Site supervisor workspace

Their primary concern is what is happening on the site today.

Record daily site progress.

Clock in or verify workers.

Record materials used.

Report equipment usage.

Capture issues with photos.

Review assigned activities.

Project Execution & Construction Management | Adonai Engineering
Engineer / project manager workspace

Their concern is execution, quality and progress.

Review work activities.

Assign tasks.

Inspect completed work.

Approve or reject submissions.

Track milestones.

Resolve site issues.

Sistema de Gestão de Estoque para Lojas de Materiais de Construção: O Que considerar
Procurement / inventory workspace

Their concern is materials, equipment and supply.

Receive materials.

Process material requests.

Issue materials to sites.

Monitor stock.

Track equipment allocation.

Record suppliers and deliveries.

Construction job costing: How to improve profitability | QuickBooks
Management workspace

Their concern is the overall business and project performance.

See project health.

Monitor expenditure.

Review approvals.

Identify delays.

Monitor teams and resources.

Review reports and investor-facing progress.

Notice something important: all these people work with the same underlying data, but they interact with it differently.

That is what we should aim for.

3. Rethinking the home screen
I would completely rethink the conventional dashboard.

For example, imagine a site supervisor opening the platform on their phone.

Instead of this:

Dashboard

Traditional approach
Total Workers
124
Tasks
38
Materials
540
Issues
7
Illustrative dashboard data

I would rather give them something like this:

GOOD MORNING
Kwame 👋
Site Supervisor · Main Development Site

Site is operational

Your daily site activities are ready.

What would you like to do?

Record progress

Update today's work
Workers

Attendance and teams
Materials

Record usage
Report an issue

Photo or description
Today's activity

Foundation work

In progress
Assigned team · Foundation section A

Reported progress

60%

Illustrative mobile supervisor home screen
The key difference?

The interface immediately communicates:

Who am I?

Where am I working?

What needs my attention?

What can I do right now?

No need to interpret a bunch of charts before starting work.

4. The most important part: Action-based workflows
This is where I think we can make the platform genuinely enjoyable to use.

Instead of designing pages around database models, design them around real-world activities.

Let's explore some examples.

A. Daily site reporting
Imagine a supervisor finishing work for the day.

Instead of opening a complicated form with 20 fields, they select:

Record today's progress.

Then the application guides them through a short process.

Daily site report

Step 1 of 4
What work was done today?

Foundation excavation

Completed
Concrete preparation

Ongoing
Add another activity

How much progress was made?

60%
Add evidence

Take photo

Voice note

Additional observations
Describe anything management should know...

Continue

Conceptual workflow screen · Illustrative data
The other steps could cover:

Work activities and progress.

Workers and attendance.

Materials and equipment used.

Photos, challenges and submission.

The supervisor doesn't need to understand the underlying reporting system. They just need to answer simple questions.

And when submitted, the platform automatically builds the structured daily report.

B. Material usage
This is another area where we should avoid traditional inventory tables.

Imagine someone wants to record cement usage.

Instead of navigating:

Inventory → Materials → Transactions → Create Transaction

They should be able to do:

Record material usage

Material
Cement

Quantity used
15
Bags
Used for
Foundation construction
Location / work section
Main site · Section A
This entry will update the material usage records automatically.

Save material usage

Eventually, we can make this even smarter:

The user sees materials available at their assigned site.

The application remembers frequently used materials.

Quantity units are automatically populated.

The application warns when usage exceeds available stock.

Material usage is linked to the relevant construction activity.

One action, multiple records updated behind the scenes.

C. Worker attendance
I would avoid making attendance a spreadsheet-like experience.

Think of it as a simple workforce check-in experience.

Today's workforce

32 / 40
Workers checked in
Site active
Present
32
Not checked in
8
Quick actions

Scan worker QR code

Register attendance manually

View workforce

Conceptual attendance interface
Later, CCTV integration could support workforce monitoring, but I would keep attendance records and verification workflows independently reliable. Camera-based detection should not automatically become an official attendance record without a verification process.

5. Introduce a universal activity and task experience
This is one of my strongest recommendations.

Rather than making users navigate separate modules to understand their responsibilities, introduce a central concept:

My Work

Every user gets a personalized work queue.

For example:

My Work
Tuesday, 30 December · Main Development Site

4
To do
2
Ongoing
3
Done
Needs your attention

Approve material request

Pending
Requested by: Site Supervisor
50 bags of cement · Foundation section A

Review

Inspect foundation work

Due today
Assigned to you · Main site
View activity

Upcoming

Review weekly site progress

Tomorrow · 9:00 AM
Illustrative My Work experience
The beauty of this approach is that the same concept works for different roles.

Supervisor: tasks to execute and reports to submit.

Engineer: inspections and approvals.

Procurement: purchase requests and deliveries.

Finance: payments and expenditure approvals.

Management: decisions and escalations.

Everyone has a clear understanding of what requires their attention.

6. Design around the actual construction lifecycle
I also think our navigation should represent the construction process.

Not simply:

Dashboard, Projects, Workers, Inventory, Reports, Settings.

Instead, we could organize the platform around these operational areas:

Construction workspace
Plan

Activities, schedules, assignments and milestones.

Execute

Daily work, attendance, progress and site reports.

Resources

Workers, materials, equipment and procurement.

Monitor

Inspections, issues, delays, quality and site evidence.

Control

Budgets, expenditures, approvals and financial records.

Report

Management reports, project performance and investor transparency.

These are the main operational areas. We can still maintain separate underlying modules and data models.

The important thing is that the user experiences a coherent process.

7. Some UX features I strongly think we should introduce
These are not just aesthetic improvements. They can significantly reduce the effort required to use the platform.

Types of UI Buttons  | Uxcel Lesson
Quick Action Button

A persistent action button that lets users quickly report progress, record usage, add an issue or submit a request without navigating through menus.

Raken Competitors: Timemark, the Best App for Construction Photo Management
Photo-first reporting

Let people capture evidence directly from their phones. Automatically associate it with the relevant project, activity and submission.

Audio Recorder - UI Design by JERFIN29 on Dribbble
Voice-assisted reporting

A supervisor can describe what happened verbally. AI can help turn that into a structured report, with the supervisor reviewing it before submission.

Offline-first мобильные приложения: правила синхронизации | ТакПросто.ai
Offline-first operations

Construction sites may have poor connectivity. Allow users to save reports, capture records and queue actions offline, then synchronize when connectivity returns.

Notification Center UI – Clean, Organized & Actionable Updates by Mateen Haider on Dribbble
Contextual notifications

Don't just say "You have a notification." Say "Your material request was approved" or "Your inspection needs attention."

Lending Stream — Charlotte Fortin
Progressive disclosure

Only show additional fields when they are needed. Don't overwhelm users with every possible option at once.

8. Desktop versus mobile
I would not simply shrink the desktop interface to fit a phone.

We should have two related but intentionally different experiences.

Buildbone - Construction Project Management Dashboard by Lilit Harutyunyan on Dribbble
Desktop experience

Detailed project overview.

Multiple projects and teams.

Approvals and reviews.

Financial management.

Reporting and analytics.

Administrative configuration.

Construction To Do List Software - UDA ConstructionOnline™
Mobile experience

Quick actions.

My Work.

Attendance.

Daily reports.

Materials and equipment.

Photos and issue reporting.

Both should use the same design language, terminology and underlying workflows.

But their priorities should be different.

9. My proposed overall navigation
This is the navigation structure I would explore for the platform.

Desktop navigation

BSK Construction

Home
My Work
Projects & Sites
Site Operations
Workforce
Resources & Inventory
Finance & Procurement
Quality & Approvals
Reports & Insights
Settings

Conceptual desktop navigation. Actual visibility depends on permissions.
Mobile navigation

I would keep the bottom navigation to approximately five destinations:

Home
My Work
Actions
Activity
Profile
Illustrative mobile navigation
The Actions button opens the most relevant actions based on the person's role and permissions.

10. One more thing: Make the application feel like a construction operations assistant
This is perhaps the bigger idea I want us to consider.

Instead of thinking of the platform as a collection of management modules, think of it as an assistant that guides construction operations.

For example:

A project manager logs in.

The system tells them:

Two site activities are behind schedule.

One material request needs approval.

A supervisor submitted today's report.

An inspection is waiting for review.

They don't need to go searching through four modules to discover these things.

A supervisor logs in.

The system tells them:

Three activities are assigned to their site.

Twelve workers have not checked in.

A material delivery has arrived.

Yesterday's report needs additional information.

The application is effectively telling each person what is happening and what they can do about it.

This is where we can make the platform feel intelligent without necessarily introducing complicated AI everywhere.

11. How I would approach redesigning our existing MVP
I don't think we should throw away the existing MVP or start rebuilding everything.

I would approach this as a UX transformation, preserving the business logic and functionality that already work.

My proposed sequence:

Phase

What we redesign

1

Overall navigation, role-based home screens and My Work

2

Mobile-first field operations

3

Guided daily reporting, attendance and material usage

4

Approvals, inspections and issue management

5

Desktop management and project intelligence

6

Offline synchronization and advanced interactions

The first four phases would give us a much more approachable operational experience.

My biggest recommendation
I want us to establish a simple design rule:

Every screen should answer one of three questions:

What is happening?

What needs my attention?

What should I do next?

If a screen doesn't help answer one of these questions, we should question whether it needs to exist in that form.

Let's settle one important UX direction before going deeper
I want to hear your thoughts on the overall feel of the platform.

1. What should the overall experience feel like?


Hybrid enterprise + simple field app

Professional desktop management experience, extremely simple mobile field experience.


Mobile-first everywhere

The entire platform follows a very simple, approachable mobile-app philosophy, even on desktop.


Modern enterprise software

More sophisticated management interface, but with simplified operational workflows.

2. What devices should we optimize for at the construction site?


Ordinary smartphones first

Tablets and smartphones equally

Phones, tablets and desktop equally
3. What should drive the entire UX?


Workflows and guided actions

Role-specific workspaces

Activity feeds and real-time updates

A combination of all three
I personally lean towards the hybrid approach, with ordinary smartphones as the primary field device and guided workflows as the foundation.

I want someone who isn't particularly computer-literate to be able to pick up a phone, open BSK Construction, and understand what they need to do within seconds. That's the standard I would aim for.

For the BSK Construction Platform UX direction: Overall experience: hybrid. Field devices: phone. Main UX driver: workflow. Let's continue developing the design direction.
Good. I think we've established a strong direction for BSK Construction.

We're going with:

Overall experience: Hybrid enterprise + simple field application.

Primary field device: Ordinary smartphones.

UX philosophy: Workflow-driven, not dashboard-driven.

Now I want us to move from general UX ideas into something more concrete: what the actual BSK Construction application should feel like, how people should navigate it, and how individual workflows should behave.

I also want to introduce an important distinction:

The desktop application should feel like a construction operations command centre, while the mobile application should feel like a field operations assistant.

They are two experiences of the same platform.

1. Establish the product's design identity
I would give BSK Construction a visual identity that communicates professionalism, engineering, reliability and operational control.

Not a generic SaaS template.

Not a typical admin dashboard with a dark sidebar, hundreds of tables and tiny buttons.

Something that feels like purpose-built construction management software.

Proposed visual direction
BSK
CONSTRUCTION

Engineering progress. Operational clarity.
Primary identity
BSK Construction

Project overview
Everything happening across your projects.

View project

Light operational surfaces
My suggested palette:

Element

Direction

Primary

Deep navy / engineering blue

Accent

Construction amber / warm gold

Background

Soft grey / off-white

Cards

White with subtle borders

Success

Natural green

Warning

Amber

Critical

Muted red

I would use a light theme as the default for field operations. It provides good readability outdoors and feels approachable.

We can offer dark mode for desktop users, but I wouldn't make dark mode the defining identity of the application.

2. Build around three levels of navigation
One thing I want to avoid is making users navigate through endless nested menus.

I propose three navigation levels.

LEVEL 1
Personal workspace

What is happening to me and what do I need to do?

Home · My Work · Notifications · Profile

LEVEL 2
Project workspace

What is happening on this particular project or site?

Overview · Activities · Workforce · Resources · Reports

LEVEL 3
Individual work item

What do I need to know or do about this particular activity?

Details · Evidence · Assigned people · Materials · History · Actions

This hierarchy is important.

For example:

A supervisor opens BSK Construction → selects their project → opens Foundation Work → records progress.

Everything has a logical relationship.

3. The mobile application: our most important UX challenge
Let's design this first because it is where people will interact with the platform while physically working.

I would use a bottom navigation layout.

Construction Project Management Application Design by Ajay Shekhawat on Dribbble

The five destinations:

Navigation

Purpose

Home

Personal operational overview

My Work

Assigned activities and responsibilities

Actions

Create records and perform tasks

Activity

Updates, submissions and notifications

Profile

Personal details, settings and attendance

The centre Actions button should be visually prominent.

But there's an important detail: it shouldn't open a generic list of every possible action.

It should be context-aware.

For example:

A supervisor sees Record Progress, Record Material Usage, Clock In and Report Issue.

A procurement officer sees Receive Delivery, Create Purchase Request and Issue Materials.

An engineer sees Inspect Work, Review Submission and Raise Defect.

This prevents unnecessary complexity.

4. The project workspace
Now let's look at what happens when someone enters a project.

I want projects to feel like individual operational environments.

Not just a project details page containing statistics.

Construction Management App for Builders in India | SiteSetu

A project workspace could have these sections:

Project home

Current project status.

Important milestones.

Work requiring attention.

Recent site updates.

Progress summary.

Work execution

Activities.

Tasks.

Daily reports.

Work assignments.

Site progress.

People and resources

Workforce.

Equipment.

Materials.

Procurement.

Quality and control

Inspections.

Issues.

Approvals.

Financial records.

Project intelligence

Progress reports.

Timeline.

Evidence gallery.

Investor transparency information.

The key is that the project workspace provides context. Users shouldn't have to keep selecting the project every time they move between its activities.

5. Let's redesign the actual field workflows
This is where I think the biggest improvements will happen.

I want us to use a consistent interaction pattern across the platform.

Select → Enter information → Review → Submit → Receive confirmation.

No unnecessarily complicated forms.

Here are four workflows I would prioritize.

Workflow A: Starting the workday
Imagine a site supervisor arriving at the site.

Logiciel conducteur de travaux | Pilotez vos chantiers | Kizeo Forms

Their experience:

Good morning, Kwame

Site assigned
Main Development Site

Your assigned location

Main construction area
Today's schedule

4 activities assigned
Start your day

Clock in

Record your arrival
After clock-in

Review today's activities

Check workforce attendance

Review available materials

Illustrative field workflow
We can introduce location verification, QR codes or supervisor-assisted attendance depending on the worker's role.

But we should never make GPS availability a requirement for every action. Connectivity and location permissions can fail.

Workflow B: Recording work progress
This is probably one of the most frequently used workflows.

A supervisor should be able to open an assigned activity and immediately understand its state.

Construction task management software: Minimizing project delays - PlanRadar

An activity detail page should contain:

Activity name.

Location or construction section.

Assigned team.

Planned work.

Current progress.

Previous updates.

Materials and equipment associated with the activity.

Then the user gets three prominent actions:

Update progress

Add evidence

Report issue

I would also introduce a distinction between:

Work physically completed.

Work reported by the supervisor.

Work verified by an authorized engineer.

This is important for accurate project progress and investor reporting.

Workflow C: Reporting problems
Construction work doesn't always go according to plan.

A worker discovers a problem. Perhaps a material shortage, equipment failure, safety concern or unexpected site condition.

The reporting experience should be extremely simple.

Report a site issue

What happened?
Material shortage

Equipment problem

Safety concern

Work obstruction

Attach a photo

Show us what happened.
Describe the problem

Short description or voice note.
Submit issue

Illustrative issue-reporting interaction
Once submitted, the system routes it to the appropriate person.

The reporter can see its status:

Reported → Under Review → Assigned → Resolved.

They shouldn't have to chase people physically to know whether their report was addressed.

Workflow D: Approvals
This is where desktop and mobile should work together particularly well.

A manager may be reviewing a purchase request on desktop, while an authorized project manager may approve a straightforward request from their phone.

I would use an approval experience built around a decision rather than a spreadsheet.

Material request

Awaiting approval
50 bags
Cement

Main Development Site · Foundation section A

Requested by

Site Supervisor

Request date

30 Dec 2026

Required by

[Requested date]

Reason for request
Additional cement required for ongoing foundation work.

Supporting documents

View attached evidence
Request changes

Approve

Illustrative approval interface. Approval is subject to authorization.
An important UX detail: approvals should always explain what the person is approving, show relevant evidence and preserve an audit trail.

6. Introduce a visual project timeline
I want to explore something beyond traditional tables for project progress.

Construction is naturally chronological.

Activities happen, resources are consumed, workers execute tasks, inspections occur, problems arise and milestones are reached.

Why not make that visible?

Construction Progress Photo Tracking | TimeMarkerGps

Imagine a project activity timeline:

Main Development Site

Project activity · 30 December 2026
Work started

7:30 AM
Supervisor and workforce checked in.

Materials issued

9:15 AM
Cement issued to foundation team.

Progress evidence submitted

11:40 AM
New site photos attached to foundation activity.

Site issue reported

1:20 PM
Equipment maintenance required.

Illustrative project timeline, not verified BSK records.
This can become a very useful experience for managers.

They can understand what happened without opening multiple modules.

And it naturally supports the investor transparency experience we previously discussed.

7. The design system should have reusable interaction patterns
Rather than letting every module have its own design language, I would establish reusable components.

Component

Purpose

Action card

Start a workflow

Activity card

Display work and progress

Status indicator

Communicate current state

Evidence gallery

Photos and attachments

Timeline item

Show chronological events

Approval card

Review and make decisions

Resource card

Show material/equipment information

Bottom sheet

Quick actions and selections

Guided form

Multi-step submissions

Context panel

Relevant project information

This is important for implementation as well.

We don't want the AI coding agent building ten different styles of forms and cards across the platform.

We want a consistent component system.

8. One architectural UX decision: Separate operational data from presentation
This is something I particularly want us to get right.

A user should never have to manually update five different screens because one real-world event occurred.

For example:

A supervisor records that 15 bags of cement were used.

Behind the scenes, this should potentially update:

Material consumption records.

Available stock, where applicable.

Activity resource usage.

Project expenditure records, where the costing rules support it.

Daily site reporting.

Project activity timeline.

One field action should produce multiple connected records.

However, these updates need proper business rules. For example, reported usage should not silently become an approved financial expense.

The UX should hide unnecessary complexity, but the backend should preserve accountability.

9. What I want us to design next
Rather than jumping straight into redesigning every page, I propose we work through the platform in this order:

BSK Construction UX blueprint
Current direction established
Design philosophy and visual identity

Hybrid enterprise + field-first workflow UX.

Next
Application shell and navigation

Desktop layout, mobile layout, role-aware navigation and project switching.

Personal home screens

Supervisor, engineer, procurement, finance and management experiences.

Core field operations

Attendance, daily reports, materials, equipment and task execution.

Management operations

Approvals, project control, monitoring and reporting.

Investor transparency

A simplified external-facing view of verified project progress.

One thing I want to emphasize before we proceed
We should not assume that every person working at BSK is comfortable using sophisticated software.

A site supervisor might be comfortable using WhatsApp but not an enterprise application. A labourer might only need two or three interactions. A management executive might want detailed financial reports.

Our design should accommodate all these people without making the software feel fragmented.

My proposed next step is to design the actual application shell first: the desktop sidebar, mobile navigation, project selector, home screen structure, global actions and role-based navigation.

Once that foundation is right, every other screen will have somewhere logical to fit.





---

A few instructions I would give the agent alongside the prompt
There are three things I particularly want to avoid during this redesign.

1. Don't let it turn into a dashboard redesign exercise.

AI coding agents often interpret UI improvement as adding better-looking cards, graphs, gradients and statistics. That's not our objective. The actual workflows must become easier.

2. Don't let it destroy the working MVP.

The platform already has functionality. We are improving the way people interact with it, not throwing away the existing business logic.

3. Don't let it implement everything as one giant frontend exercise.

The application shell, navigation, personal workspaces and field workflows should be developed systematically.
My suggested first milestone
I would have the agent complete these four things first:
Milestone 1
UX Foundation
- [ ] Repository and UX audit.
- [ ] New design system and tokens.
- [ ] Desktop application shell.
- [ ] Mobile application shell.
- [ ] Role-aware navigation.
- [ ] Project selector.
- [ ] Quick action architecture.
Only after this foundation is in place should we start redesigning individual workflows.

One final thought: I would strongly encourage you to have the agent implement the new UX in the existing application while keeping the old implementation recoverable through Git. That gives us room to experiment with the design without risking the working MVP.

The end goal is for BSK Construction to feel less like software that people have to learn and more like a tool that naturally fits into their daily work.