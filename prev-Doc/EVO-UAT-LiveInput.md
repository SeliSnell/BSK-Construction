# BSK City Construction Platform — Live Input UAT

**Document purpose:**
A clean-slate, manual walkthrough where every piece of data is entered by the tester.
No seed data. The database starts empty (after a flush). You play every role by switching
accounts as the story moves. Scenarios are sequential and dependent — what is created in
one scenario is used in the next.

**What this tests that the seed walkthrough cannot:**
- Every creation form, field, and validation path
- Empty states and first-use experiences
- The full data lifecycle from first record to investor-facing disclosure
- Permission boundaries discovered through real navigation, not just API checks
- The actual onboarding sequence a real BSK administrator would follow on day one

**Environment:** Docker Compose — http://localhost:5173

**How to reset the database to a clean slate:**
```
docker compose exec backend python manage.py flush --no-input
```
Roles and permissions are defined in a migration and survive a flush automatically.
Verify they came back with:
```
docker compose exec backend python manage.py shell -c "from apps.accounts.models import Role; print(list(Role.objects.values_list('code', flat=True)))"
```

**How the platform handles first access — three distinct entry points:**

| Entry point | Who uses it | How |
|---|---|---|
| `createsuperuser` | The very first admin — no UI exists for this | Django management command in the terminal |
| Self-registration | Any subsequent staff user (or contractor after a project exists) | "Create an account" button on the login page — picks organization, role, password |
| Executive-provisioned account | Investors / external partners | **Investor Content → Investors & Access** in the frontend (zero internal roles; created by Executive Management or Super Admin) |

The Super Administrator role is excluded from self-registration.
Contractor accounts must select a project at registration.
There is no email verification or admin approval step — accounts are live immediately.
`ALLOW_PUBLIC_SIGNUP=true` controls whether the registration button appears on the login page (in non-debug/Coolify testing deployments, also set `DJANGO_ALLOW_PUBLIC_SIGNUP_TESTING=true`).

---

## Character Reference

| Character | Role | Username to create | Account creation | Purpose |
|---|---|---|---|---|
| Platform Admin | Super Administrator (`is_superuser`) | `platform.admin` | `createsuperuser` (terminal) | Bootstraps the platform, creates the organization, and checks Django admin |
| Kofi Mensah | Development Manager / Executive (`executive-management`) | `kofi.mensah` | Self-registration | Sets up developments/phases/projects/sites (`projects-manage`), oversees portfolio, approves payments, provisions investor accounts/relationships/grants/disclosures in-app, and reviews audit trail using real Executive Management permissions (not superuser) |
| Ama Boateng | Project Manager | `ama.boateng` | Self-registration | Manages the road project end to end |
| Kweku Asante | Site Engineer / Supervisor | `kweku.asante` | Self-registration | Records daily site work at North Yard |
| Efua Quaye | Procurement Officer | `efua.quaye` | Self-registration | Handles materials and suppliers |
| Yaw Darko | Finance Officer | `yaw.darko` | Self-registration | Manages budget and payment requests |
| Kofi Acheampong | Contractor Representative | `kofi.acheampong` | Self-registration (after RD-001 exists) | Assigned to the road project only |
| Nana Adjei | Investor | `nana.adjei` | Created by `kofi.mensah` in **Investor Content → Investors & Access** | Project financier for the road project (no internal role) |

> **Important:** Do **not** run `createsuperuser` for `kofi.mensah`. A Django superuser bypasses every permission check, which would prevent this walkthrough from testing the real `executive-management` role. `executive-management` now includes `projects-manage` (to set up developments, phases, projects, and sites), while `organizations-manage`, `users-manage`, `roles-manage`, and `approvals-configure` stay with `platform.admin`.

**Password for all test accounts (your choice — suggested):** `BSK-Live-Test-2026`

---

## Test Status Legend

- `[ ]` Not yet tested
- `[x]` Passed — confirmed solid
- `[!]` Failed / issue found — patch applied before proceeding
- `[-]` Skipped / deferred with reason

---

## Patch Log

*Record all issues found and fixes applied during this walkthrough.*

| Case | Issue found | Fix applied | Date |
|---|---|---|---|
| — | — | — | — |

---

---

# ACT 1 — AUTHENTICATION AND ONBOARDING
## Getting the platform ready and all users onto it

---

### CASE-LI-01 — Creating the first admin account (terminal, no UI)

**Story:**
The database is empty. There is no login page that can help yet — the Super Administrator
account does not exist and cannot be self-registered. Create a dedicated `platform.admin`
superuser via the terminal before anything else can happen. (Do **not** use `kofi.mensah`
here — Kofi is tested later as a real Executive Management user, not a superuser.)

**What to do:**
```
docker compose exec backend python manage.py createsuperuser
```
When prompted:
- Username: `platform.admin`
- Email: `admin@bskcity.test`
- Password: your chosen test password

**Verify:**
- [ ] Command completes without errors
- [ ] Navigating to http://localhost:5173 shows the login page
- [ ] Logging in with `platform.admin` succeeds
- [ ] `platform.admin` lands on a dashboard — empty states, no errors
- [ ] The "Create an account" self-registration button is visible on the login page

---

### CASE-LI-02 — Platform state on first login (empty slate)

**Story:**
`platform.admin` is inside the platform for the first time. Navigate every section
before creating anything to see what a truly empty platform looks like.

**What to do:**
Navigate through each main section without creating anything:
Overview / Dashboard, Projects, Site Operations, Procurement, Workforce, Finance, Documents, Reports

**Verify:**
- [ ] Every section loads without errors (no 500s, no white screens)
- [ ] Every section shows a clean empty state with helpful messaging
- [ ] No broken cards, no NaN values, no undefined text appearing anywhere
- [ ] Navigation sidebar shows the full platform menu (even with no organization or role assignments yet)
- [ ] Organization header shows **No active organization** and role shows **Super Administrator**
- [ ] No section crashes because there is no organization or data yet

---

### CASE-LI-03 — Creating the organization

**Story:**
Nothing meaningful can happen until there is an organization.
`platform.admin` creates BSK City as the organization.

**What to do:**
Log in to Django admin (`/admin/`) as `platform.admin` (note: the in-app **Administration**
screen is currently a placeholder) and create an Organization:
- Name: `BSK City`
- Code: `bsk-city`
- Description: `BSK City construction and development operations — Kpeve, Volta Region`
- Active: Yes

**Verify:**
- [ ] Organization creation is accessible to `platform.admin` (super admin)
- [ ] All fields accept input
- [ ] Organization is saved and visible
- [ ] Duplicate code is rejected if attempted again
- [ ] After creation, the organization appears in the self-registration dropdown
  (verify by opening a new incognito window and checking the register form)

---

### CASE-LI-04 — Staff self-registration (Ama registers herself)

**Story:**
`platform.admin` tells Ama her role is Project Manager and directs her to the platform.
Ama visits the login page and registers her own account.

**What to do:**
Open a new browser window (or incognito) at http://localhost:5173.
Click "Create an account" and fill in:
- First name: `Ama`
- Last name: `Boateng`
- Email: `ama@bskcity.test`
- Username: `ama.boateng`
- Organization: `BSK City`
- User type: `Project Manager`
- Password: your chosen test password (minimum 10 characters)
- Confirm password: same

**Verify:**
- [ ] The registration form is accessible via the login page
- [ ] Organization dropdown shows `BSK City`
- [ ] All role types appear in User type (except Super Administrator)
- [ ] A short password is rejected with a clear message (try 5 characters)
- [ ] Mismatched passwords are caught before submission
- [ ] Successful registration shows a "sign in now" notice or redirects to login
- [ ] Ama can immediately sign in — no admin approval step needed
- [ ] After sign in, Ama sees the Project Manager experience, not an admin view

---

### CASE-LI-05 — Staff self-registration (Kofi Mensah, Kweku, Efua, Yaw register themselves)

**Story:**
The remaining staff members — including Kofi Mensah as a regular **Executive Management**
user (not a superuser) — register in the same way.

**What to do:**
Register four more accounts via the self-registration form:

| Name | Username | Email | Role |
|---|---|---|---|
| Kofi Mensah | `kofi.mensah` | `kofi@bskcity.test` | Executive Management |
| Kweku Asante | `kweku.asante` | `kweku@bskcity.test` | Site Engineer / Site Supervisor |
| Efua Quaye | `efua.quaye` | `efua@bskcity.test` | Procurement Officer |
| Yaw Darko | `yaw.darko` | `yaw@bskcity.test` | Finance Officer |

**Verify for each:**
- [ ] Registration succeeds and each user can log in immediately
- [ ] Each lands on the correct role-appropriate experience
- [ ] Registering a duplicate username (`ama.boateng`) is rejected with a clear error
- [ ] Registering a duplicate email (`ama@bskcity.test`) is rejected with a clear error

---

### CASE-LI-06 — Contractor self-registration edge case (Kofi Acheampong)

**Story:**
Contractor registration requires selecting a project — but no projects exist yet.
Test the empty state first, then complete registration after the project is created.

**Step A — Before any project exists:**
Open the registration form, select User type: `Contractor / Subcontractor`, observe.

**Verify (Step A):**
- [ ] A project dropdown appears when the Contractor role is selected
- [ ] The dropdown is empty with a message explaining a project must be created first
- [ ] The submit button is disabled or the form cannot be completed
- [ ] No 500 error — this is a handled empty state

**Step B — After CASE-LI-10 (first project exists), return here and register:**
- First name: `Kofi`, Last name: `Acheampong`
- Email: `kofi.a@bskcity.test`, Username: `kofi.acheampong`
- Organization: `BSK City`
- User type: `Contractor / Subcontractor`
- Assigned project: `RD-001 — BSK Internal Road Network`
- Password: your chosen test password

**Verify (Step B):**
- [ ] Project dropdown now lists RD-001
- [ ] Registration succeeds
- [ ] Kofi Acheampong can log in
- [ ] He only sees RD-001 — no other projects, no internal sections

---

### CASE-LI-07 — Executive-provisioned investor account (Nana Adjei)

**Story:**
Nana Adjei is an investor. He cannot self-register — investor access is
relationship-scoped, not role-scoped. `kofi.mensah` (Executive Management) registers
his account directly from the frontend inside **Investor Content → Investors & Access**.

**What to do:**
Log in as `kofi.mensah` (created in CASE-LI-05). Open **Investor Content**, switch to the
**Investors & Access** tab, and use **Step 1 · Register investor account**:
- First name: `Nana`, Last name: `Adjei`
- Email: `nana@bskcity.test`, Username: `nana.adjei`
- Temporary password & confirm password: your chosen test password (min 10 characters)
- Do **not** link a relationship yet (that happens in ACT 10)

**Verify:**
- [ ] **Investor Content → Investors & Access** is accessible to `kofi.mensah` (Executive Management)
- [ ] Investor account creation succeeds without using Django `/admin/`
- [ ] The new account is created with zero internal roles and auto-selected in Step 2
- [ ] Internal staff accounts (Ama, Kweku, Efua, Yaw, Kofi Mensah, `platform.admin`) do **not** appear in the Investor account dropdown
- [ ] `nana.adjei` can log in after `kofi.mensah` creates the account
- [ ] On first login with no role and no investor relationship,
  Nana sees a clean appropriate state — not an error, not internal dashboards
- [ ] Nana has no access to any internal sections

---

### CASE-LI-08 — Login page edge cases

**Story:**
Verify the login page handles all error cases cleanly before moving on.

**What to do:**
1. Try a username that does not exist
2. Try the correct username with a wrong password
3. Try submitting with blank fields
4. Log in successfully as `kofi.mensah`
5. Log out, then try to navigate directly to a protected URL

**Verify:**
- [ ] Non-existent username shows a clear, non-revealing error
- [ ] Wrong password shows the same error (no hint about which field is wrong)
- [ ] Blank fields are caught before the API call
- [ ] Successful login redirects to the correct dashboard for Kofi's role
- [ ] Navigating to a protected URL while logged out redirects to login

---

---

# ACT 2 — PLATFORM SETUP
## Kofi Mensah sets up the BSK City development structure

**Logged in as:** `kofi.mensah` (Executive Management — holds `projects-manage`)

---

### CASE-LI-09 — Creating the development structure

**Story:**
BSK City has one active development with two phases. Kofi creates the structure
so projects can be assigned to it.

**What to do:**
1. Create a Development:
   - Name: `BSK City Development`, Code: `bsk-city-dev`
   - Location: `Kpeve, Volta Region, Ghana`
   - Description: `The BSK City master development — residential, commercial, and infrastructure`
   - Active: Yes

2. Create two Development Phases under it:
   - Phase 1: Name `Infrastructure Phase`, Code `phase-1-infra`, Sequence `1`, Status `Active`
   - Phase 2: Name `Building Works Phase`, Code `phase-2-buildings`, Sequence `2`, Status `Planned`

**Verify:**
- [ ] Development is created and visible
- [ ] Development can be edited and deleted (when unreferenced) from the **Developments** tab
- [ ] Both phases are created under the correct development
- [ ] Phase sequence is respected in display order
- [ ] Phases can be edited and deleted (when unreferenced) from the **Development phases** tab
- [ ] Navigating back to the development shows both phases listed

---

### CASE-LI-10 — Creating the first project

**Story:**
Phase 1 needs its first project. Kofi creates the Internal Road Network project
and assigns Ama as the Project Manager.

**What to do:**
- Name: `BSK Internal Road Network`, Code: `RD-001`
- Development Phase: `Infrastructure Phase`
- Category: click **`+ Add category`** next to the Category dropdown (Name: `Road Construction`, Code: `road-construction`) and save — or create it under the **Categories** tab first
- Location: `Kpeve North Construction Zone`
- Description: `Construction of the internal road network connecting all BSK City zones`
- Objectives: `Deliver a durable, well-drained internal road network for BSK City`
- Project Manager: `Ama Boateng`
- Start Date: today, Planned Completion: 6 months from today
- Priority: `High`, Approved Budget: `GHS 480,000`, Status: `Planning`

**Verify:**
- [ ] Project creation form loads with all fields
- [ ] Selecting `BSK City Development` loads `Infrastructure Phase` and `Building Works Phase` with no permission error
- [ ] **`+ Add category`** creates `Road Construction` (`road-construction`) inline and auto-selects it
- [ ] Category can also be created, edited, and deleted (when unreferenced) from the **Categories** tab
- [ ] Deleting a category referenced by a project is blocked with a clear error message
- [ ] Ama Boateng appears in the Project Manager selection list
- [ ] Project is saved and visible in the Projects list
- [ ] Project can be edited and deleted from the register row or Project Detail header
- [ ] Duplicate project code is rejected
- [ ] Project appears under the correct Development Phase
- [ ] Budget field accepts GHS values correctly

> **Note:** Once this project exists, return to CASE-LI-06 Step B and complete
> Kofi Acheampong's contractor registration.

---

### CASE-LI-11 — Creating project sites

**Story:**
The road project has two distinct work areas. Kofi adds them as Sites
so field operations can be properly scoped.

**What to do:**
Inside the RD-001 project workspace, create two sites:

Site 1: Name `North Yard`, Code `north-yard`, Location `Northern construction approach, Kpeve`,
Description `Primary work area covering the northern road alignment`, Status `Active`

Site 2: Name `South Yard`, Code `south-yard`, Location `Southern construction approach, Kpeve`,
Description `Secondary work area covering the southern road alignment`, Status `Active`

**Verify:**
- [ ] Site creation is accessible from the project workspace
- [ ] Both sites are created and listed under RD-001
- [ ] Sites can be edited, deactivated/reactivated, and deleted (when unreferenced)
- [ ] Duplicate code within the same project is rejected
- [ ] The same code on a different project would be allowed (project-scoped uniqueness)
- [ ] An inactive site cannot be selected for new operational records

---

---

# ACT 3 — PROJECT PLANNING
## Ama Boateng sets up the work breakdown for the road project

**Switch account to:** `ama.boateng` (Project Manager)

---

### CASE-LI-12 — PM first login and project access

**Story:**
Ama logs in for the first time. She should see only her assigned project.

**What to do:**
Log out of `kofi.mensah`, log in as `ama.boateng`.

**Verify:**
- [ ] Login succeeds and redirects to the PM dashboard
- [ ] Only RD-001 is visible in her project list
- [ ] She cannot see or navigate to organization administration
- [ ] She cannot access Finance approval or user management sections
- [ ] The project workspace for RD-001 is fully accessible to her

---

### CASE-LI-13 — Creating the work breakdown structure

**Story:**
Ama sets up the three main work packages for the road project.

**What to do:**
Inside RD-001, create three work packages:

WP-01: Name `Site Preparation`, Code `RD-001-WP-01`, Sequence `1`, Status `In Progress`
Start: today, Completion: 3 weeks from today, Budget: `GHS 80,000`
Description: `Site clearing, levelling, and access road preparation`

WP-02: Name `Drainage and Foundation Works`, Code `RD-001-WP-02`, Sequence `2`, Status `Planned`
Start: 3 weeks from today, Completion: 10 weeks from today, Budget: `GHS 220,000`
Description: `Installation of drainage channels and road foundation layer`

WP-03: Name `Road Surface and Finishing`, Code `RD-001-WP-03`, Sequence `3`, Status `Planned`
Start: 10 weeks from today, Completion: 24 weeks from today, Budget: `GHS 180,000`
Description: `Compaction, surfacing, kerbing, and final road finishing`

**Verify:**
- [ ] Work packages are created under RD-001
- [ ] They appear in correct sequence order
- [ ] Budgets are accepted in GHS
- [ ] Status values are selectable and display correctly

---

### CASE-LI-14 — Creating tasks under the first work package

**Story:**
Ama breaks down Site Preparation into specific activities for Kweku to execute.

**What to do:**
Under WP-01 (Site Preparation), create two tasks:

Task 1: Name `Vegetation clearing and site access`, Code `RD-001-WP-01-T01`, Sequence `1`
Assigned to: `Kweku Asante`, Priority `High`, Status `In Progress`
Start: today, Completion: 1 week from today
Description: `Clear vegetation and establish site access tracks`

Task 2: Name `Levelling and earthworks`, Code `RD-001-WP-01-T02`, Sequence `2`
Assigned to: `Kweku Asante`, Priority `High`, Status `Not Started`
Start: 1 week from today, Completion: 3 weeks from today
Description: `Level the road corridor and complete preliminary earthworks`

**Verify:**
- [ ] Tasks are created under the correct work package
- [ ] Kweku Asante is selectable as the assignee
- [ ] Tasks appear in correct sequence
- [ ] Progress percent starts at 0 for new tasks

---

### CASE-LI-15 — Setting a project milestone

**Story:**
Ama defines the first control milestone — completion of site preparation.

**What to do:**
Create a milestone under RD-001:
- Name: `Site Preparation Complete`, Code: `RD-001-MS-01`
- Work Package: `WP-01 (Site Preparation)`
- Target Date: 3 weeks from today, Status: `Planned`
- Description: `All site clearing, levelling, and access preparation completed and verified`

**Verify:**
- [ ] Milestone is created and visible in the Planning section
- [ ] It is associated with WP-01
- [ ] Target date is saved correctly, status shows as Planned
- [ ] Milestone appears in the project overview/schedule view

---

### CASE-LI-16 — Assigning the contractor

**Story:**
Kofi Acheampong's company has been engaged for site preparation works.
Ama registers the contractor, assigns them to the project, and creates a contract.

**What to do:**
In **Contractors** (follow the tabs left-to-right: **Contractors → Assignments → Contracts**):

1. **Contractors** tab — Create a Contractor record:
   - Name: `Acheampong Civil Works`, Code: `ACW-001`
   - Contact Name: `Kofi Acheampong`, Status: `Active`
   - Description: `Civil and earthworks contractor assigned to RD-001 site preparation`

2. **Assignments** tab — Assign to `RD-001`:
   - Project: `RD-001`, Contractor: `ACW-001 · Acheampong Civil Works`
   - Role title: `Civil Works Contractor`
   - Scope of work: `Site preparation, vegetation clearing, and earthworks for the road corridor`
   - Start: today, End: 3 weeks from today, Status: `Active`

3. **Contracts** tab — Create a contract:
   - Project assignment: `RD-001 · Acheampong Civil Works · Civil Works Contractor`
   - Number: `CTR-RD-001-01`, Type: `Lump Sum`, Value: `GHS 65,000`
   - Start/End: same as assignment, Status: `Active`
   - Description: `Lump sum contract for site preparation works on the BSK Internal Road Network`

*(Note: `kofi.acheampong`'s user account is already scoped to `RD-001` by his `RoleAssignment` from CASE-LI-06 — there is no separate user field on the contractor assignment.)*

**Verify:**
- [ ] Contractor record is created and visible in **Contractors** (with View/Edit/Delete)
- [ ] Contractor is assigned to `RD-001` in **Assignments** with correct scope and dates
- [ ] Contract is created under the assignment in **Contracts** with correct value and `Active` status
- [ ] When `kofi.acheampong` logs in later (ACT 9), he sees `CTR-RD-001-01` and only `RD-001`

---

---

# ACT 4 — PROCUREMENT AND MATERIALS
## Efua Quaye sets up the supply chain for site preparation

**Switch account to:** `efua.quaye` (Procurement Officer)

---

### CASE-LI-17 — Efua logs in and reviews the project

**Story:**
Efua logs in and checks what she can access.

**What to do:**
Log out and log in as `efua.quaye`.

**Verify:**
- [ ] Login succeeds
- [ ] Efua can see the road project (RD-001) in her accessible projects
- [ ] She can navigate to Procurement section
- [ ] No supplier records yet — empty state is clean
- [ ] No material requests yet — empty state is clean

---

### CASE-LI-18 — Setting up the supplier

**Story:**
Efua registers the main building materials supplier for BSK City.

**What to do:**
Open **Procurement → Suppliers** and click **Add supplier**:
- Name: `Volta Construction Supplies Ltd`, Code: `SUP-001`
- Contact Person: `Emmanuel Doe`, Email: `sales@voltaconstruction.test`
- Phone: `+233 302 000 001`, Status: `Active`

**Verify:**
- [ ] Supplier is created and listed in **Suppliers** (with View/Edit/Delete)
- [ ] All fields are saved correctly
- [ ] Duplicate supplier code is rejected

---

### CASE-LI-19 — Setting up the material catalogue

**Story:**
Efua adds the core construction materials to the system.

**What to do:**
Open **Inventory → Materials** and create three materials:

1. Name `Portland Cement (50kg bag)`, Code `MAT-CEM-001`, Category `Concrete`
   Unit `bag`, Unit Cost `GHS 98.00`, Reorder Threshold `50`
   Supplier: `Volta Construction Supplies Ltd`, Status: `Active`

2. Name `Coarse Aggregate (crushed stone)`, Code `MAT-AGG-001`, Category `Aggregates`
   Unit `tonne`, Unit Cost `GHS 320.00`, Reorder Threshold `10`
   Supplier: `Volta Construction Supplies Ltd`, Status: `Active`

3. Name `Reinforcement Bar (Y12)`, Code `MAT-REB-001`, Category `Steel`
   Unit `length`, Unit Cost `GHS 185.00`, Reorder Threshold `20`
   Supplier: `Volta Construction Supplies Ltd`, Status: `Active`

**Verify:**
- [ ] All three materials are created and listed (with View/Edit/Delete)
- [ ] Supplier and Active status are saved and visible in the table and detail modal
- [ ] Units of measure are saved correctly (bag, tonne, length)
- [ ] Unit costs are accepted as GHS values
- [ ] Reorder thresholds are saved

---

### CASE-LI-20 — Creating stock locations

**Story:**
Efua sets up the central warehouse and the North Yard site store.

**What to do:**
Open **Inventory → Locations** and create two stock locations:

1. Name `BSK Central Warehouse`, Code `WH-001`, Type `Warehouse`
   Address `BSK City compound, Kpeve`, Status: `Active`

2. Name `Road Project North Yard Store`, Code `WH-RD-001-N`, Type `Project site`
   Project `RD-001`, Site `North Yard`
   Address `North Yard, BSK Internal Road, Kpeve`, Status: `Active`

**Verify:**
- [ ] Both locations are created and listed (with View/Edit/Delete)
- [ ] Location types are saved correctly
- [ ] Site store is associated with the correct project (`RD-001`) and site (`North Yard`)
- [ ] The project/site association displays in the locations table and detail modal

---

### CASE-LI-21 — Recording initial stock in the warehouse

**Story:**
Initial opening stock of cement and aggregate is on hand at the central warehouse.
Efua records the opening stock via positive stock adjustments (formal `Goods receipt`
movements are generated later when confirming Purchase Order deliveries).

**What to do:**
Open **Inventory → Movements**, click **Record movement**, and record two **Positive adjustment** entries:
- Entry 1: Material `MAT-CEM-001 · Portland Cement (50kg bag)`, To location `BSK Central Warehouse`, Quantity `200`, Reference `OPENING-STOCK-001`, Reason `Initial warehouse cement stock`
- Entry 2: Material `MAT-AGG-001 · Coarse Aggregate (crushed stone)`, To location `BSK Central Warehouse`, Quantity `30`, Reference `OPENING-STOCK-002`, Reason `Initial warehouse aggregate stock`

**Verify:**
- [ ] Stock balances update correctly in **Inventory → Balances**
- [ ] Cement shows `200` bags available in `BSK Central Warehouse`
- [ ] Aggregate shows `30` tonnes available in `BSK Central Warehouse`
- [ ] **Inventory → Movements** records each adjustment with Efua's name (Actor) and timestamp
- [ ] Submitting an adjustment without a reason or reference is rejected

---

---

# ACT 5 — SITE OPERATIONS
## Kweku Asante runs the first day on North Yard

**Switch account to:** `kweku.asante` (Site Engineer / Supervisor)

---

### CASE-LI-22 — Kweku logs in and orients himself

**Story:**
Kweku logs in on his first working morning on a mobile browser.

**What to do:**
Log out and log in as `kweku.asante`.

**Verify:**
- [ ] Login succeeds
- [ ] Kweku can see RD-001 in his project list
- [ ] He can navigate to Site Operations
- [ ] North Yard is selectable as his active site
- [ ] No reports exist yet — empty state is clear and actionable
- [ ] At 390px viewport width — layout does not overflow horizontally

---

### CASE-LI-23 — Creating the first daily site report

**Story:**
Kweku opens today's daily report for North Yard.

**What to do:**
Create a new daily site report:
- Project: `RD-001`, Site: `North Yard`, Date: today, Type: `Daily`
- Weather: `Clear skies, approximately 32°C`
- Work Summary: `First day of site preparation. Vegetation clearing commenced on the northern section of the road corridor.`
- Work in Progress: `Vegetation clearing and access track establishment`
- Challenges: `None reported on day one`
- Safety Observations: `All crew members wearing PPE. Site access route marked and clear.`
- Quality Observations: `Initial ground survey completed by supervisor.`

**Verify:**
- [ ] Report creation form loads correctly
- [ ] Site and project fields are linked correctly
- [ ] All text fields accept input
- [ ] Report is saved in Draft status
- [ ] The report appears in the Site Operations list for North Yard

---

### CASE-LI-24 — Recording a worker and attendance

**Story:**
Kweku registers Worker 1 and marks them present for today.

**What to do:**
1. Create a Worker: First Name `Abena`, Last Name `Mensah`, ID `WKR-001`
   Job Title `General Labourer`, Employment Type `Contract`, Status `Active`

2. Create a workforce deployment:
   Project `RD-001`, Site `North Yard`, Worker `Abena Mensah`
   Date: today, Role `General Labourer`, Shift `Day`
   Link to today's daily report

3. Record attendance:
   Status `Present`, Check-in `07:00`, Check-out `16:00`, Hours Worked `8.5`

**Verify:**
- [ ] Worker record is created
- [ ] Deployment is linked to the correct project, site, date, and report
- [ ] Attendance is recorded with check-in/check-out times
- [ ] Hours worked is saved correctly
- [ ] Duplicate attendance for the same deployment/date is rejected
- [ ] Checkout before check-in is rejected

---

### CASE-LI-25 — Recording a work activity

**Story:**
Kweku records what the crew actually did today.

**What to do:**
Add a work activity to today's report:
- Work Package: `WP-01 (Site Preparation)`
- Task: `Vegetation clearing and site access`
- Description: `Cleared vegetation on the northern 50 metres of the road corridor`
- Work Completed: `Vegetation cleared and removed from 50m section`
- Work in Progress: `Access track establishment continuing`
- Quantity: `50`, Unit: `metres`

**Verify:**
- [ ] Activity is linked to the correct work package and task
- [ ] Quantity and unit are saved correctly
- [ ] Activity appears in the report's field records summary
- [ ] Task is selected from planning records, not entered as free text

---

### CASE-LI-26 — Requesting materials from procurement

**Story:**
Kweku identifies that cement and aggregate will be needed next week.

**What to do:**
Create a material request:
- Project `RD-001`, Site `North Yard`
- Purpose: `Foundation preparation materials for road corridor — first section`
- Priority `High`, Need By: 1 week from today
- Line 1: Portland Cement — 80 bags
- Line 2: Coarse Aggregate — 10 tonnes

Submit the request.

**Verify:**
- [ ] Material request form loads correctly
- [ ] Both lines are added to the request
- [ ] Site is linked (North Yard)
- [ ] Submitting changes status from Draft to Submitted
- [ ] Request appears in Efua's procurement review queue
- [ ] Kweku cannot approve his own request

---

### CASE-LI-27 — Logging a site observation

**Story:**
Kweku notices a drainage risk area and logs it as a quality observation.

**What to do:**
Add an observation to today's report:
- Category `Quality`, Severity `Medium`
- Title: `Potential drainage risk on northern approach`
- Description: `Low-lying ground near the northern 50m section shows signs of water pooling after rain. Drainage planning should account for this area.`
- Location: `North Yard — northern approach`, Status `Open`

**Verify:**
- [ ] Observation is created and linked to today's report
- [ ] Category, severity, and status are saved correctly
- [ ] Observation appears in the report's field records

---

### CASE-LI-28 — Attaching a site photo and submitting the report

**Story:**
Kweku attaches a photo of the cleared section and submits the report.

**What to do:**
1. Attach a photo: upload any image file, Kind `Photo`
   Description: `North Yard — 50m vegetation cleared, day 1`
2. Submit the report.

**Verify:**
- [ ] File upload works and the attachment appears on the report
- [ ] File name and description are saved
- [ ] Submitting changes status from Draft to Submitted
- [ ] Submitted by and submitted at are recorded
- [ ] Once submitted, core report fields are locked for editing
- [ ] Report appears as "Submitted" in Ama's review queue

---

---

# ACT 6 — PROJECT MANAGER REVIEW
## Ama Boateng reviews the first field report

**Switch account to:** `ama.boateng` (Project Manager)

---

### CASE-LI-29 — Reviewing and accepting the site report

**Story:**
Ama reviews Kweku's first daily report from North Yard and accepts it.

**What to do:**
1. Log in as `ama.boateng`
2. Navigate to Site Operations for RD-001
3. Open the submitted North Yard report
4. Review all sections: activities, attendance, observations, attachments
5. Accept the report

**Verify:**
- [ ] Report is visible in submitted state
- [ ] All field records are visible (activity, attendance, observation, attachment)
- [ ] Accept action is available to Ama as PM
- [ ] Accepting changes status to Approved
- [ ] Reviewed by and reviewed at are recorded with Ama's details
- [ ] Kweku's report is now locked — he cannot re-edit it

---

### CASE-LI-30 — Approving the material request

**Story:**
Kweku's cement and aggregate request is waiting. Ama reviews and approves it.

**What to do:**
1. Navigate to the pending material requests queue
2. Open Kweku's submitted material request
3. Review the lines (80 bags cement, 10 tonnes aggregate)
4. Approve the request

**Verify:**
- [ ] Request is visible in submitted state
- [ ] Approval action is available to Ama (PM has procurement permissions)
- [ ] Approving changes status to Approved
- [ ] Reviewer and reviewed_at are recorded
- [ ] Request now appears as approved in Efua's procurement queue

---

### CASE-LI-31 — Updating task progress

**Story:**
Based on today's field report, Ama updates Task T01 progress to 40%.

**Required account and access:**
- Log in as `ama.boateng` (Project Manager).
- Ama must have `planning-view` and `planning-manage` for the RD-001 project or an organization-wide grant.
- The test must be performed against RD-001 and Task `Vegetation clearing and site access`.
- The task update must be made by Ama or another authorized planning manager; a site supervisor with view-only planning access must not be able to update it.

**What to do:**
1. Navigate to Planning for RD-001
2. Open Task `Vegetation clearing and site access`
3. Update claimed progress to `40%`
4. Enter and save progress note: `First section cleared per site report. Continuing tomorrow.`

**Verify:**
- [ ] Ama can open and edit the task under RD-001.
- [ ] Ama cannot update tasks outside RD-001 unless separately authorized.
- [ ] The task shows claimed progress of 40%.
- [ ] The progress note is stored on the task and visible after closing/reopening the task and after page refresh.
- [ ] The 40% value is clearly labeled as claimed/manual progress, not independently verified or investor-approved progress.
- [ ] The work-package rollup exposed by the project progress API reflects the task average for the containing work package.
- [ ] The project progress endpoint reflects the updated task rollup and any configured work-package weighting rules.
- [ ] The UI does not claim work-package/project progress as independently verified unless reviewed evidence supports that metric.

**Implementation status:**
- [x] Task progress-note storage is implemented: the Task model/migration, API serializer, Planning edit form, and task detail fields persist and expose the note.
- [x] Task/project context is implemented: Planning includes a project selector and the Planning tabs are scoped to the selected project.
- [ ] **Remaining gap:** work-package/project rollup figures are available from project progress APIs, but the Planning Schedule UI does not yet present both rollups clearly alongside task progress.

**Case pass rule:** The progress-note and project-context portions are resolved. The case should not be marked fully passed until the relevant work-package/project rollup values are visible in the Planning UI and clearly labeled as claimed/manual rather than independently verified.

---

---

# ACT 7 — FINANCE AND BUDGET
## Yaw Darko sets up the project budget and processes a payment request

**Switch account to:** `yaw.darko` (Finance Officer)

---

### CASE-LI-32 — Yaw logs in and sets up the project budget

**Story:**
Yaw logs in and creates the formal approved budget record for RD-001.

**What to do:**
1. Log in as `yaw.darko`
2. Navigate to Finance for RD-001
3. Create a Draft project budget:
   - Original Amount: `GHS 480,000`
   - Notes: `Approved project budget for BSK Internal Road Network — Phase 1`
4. Submit the budget for approval.

**Verify:**
- [ ] Finance section is accessible to Yaw
- [ ] Budget creation form loads and accepts GHS values
- [ ] Currency is displayed/controlled as GHS and is not a free-text required field
- [ ] Budget is saved as Draft
- [ ] Yaw cannot approve his own budget
- [ ] Authorized executive/approver can approve it
- [ ] Approved budget becomes visible in the project finance summary
- [ ] Budget utilization shows 0% after approval and before expenses
- [ ] Submitting succeeds because BSK City has active default approval routes

---

### CASE-LI-33 — Recording a project expense

**Story:**
The site mobilization cost of GHS 12,000 has been incurred. Yaw records it.

**What to do:**
Create a Draft expense:
- Project: `RD-001`, Reference: `EXP-RD-001-001`
- Category: `Site Mobilization` (create new)
- Description: `Initial site mobilization and access preparation costs`
- Amount: `GHS 12,000`, Date: today

Submit the expense for approval.

**Verify:**
- [ ] Expense is created as Draft and linked to the project
- [ ] Amount is saved correctly
- [ ] Yaw cannot approve his own expense
- [ ] Authorized approver approval updates it to Approved
- [ ] Budget utilization updates (12,000 / 480,000 = 2.5%)
- [ ] Remaining budget reflects the deduction
- [ ] Expense appears in the project finance audit trail

---

### CASE-LI-34 — Submitting a payment request

**Story:**
A payment of GHS 20,000 is due to Volta Construction Supplies Ltd.
Yaw creates the payment request.

**What to do:**
Create a payment request:
- Project: `RD-001`, Invoice Reference: `INV-VCS-001`
- Payee: `Volta Construction Supplies Ltd`
- Description: `First materials supply — cement and aggregate for road foundation works`
- Amount: `GHS 20,000`, Requested On: today, Due Date: 2 weeks from today
- Submit it

**Verify:**
- [ ] Payment request is created and submitted
- [ ] Request appears in the approval queue
- [ ] Yaw cannot approve his own request
- [ ] The request shows correct payee, amount, and project association
- [ ] An approval workflow is triggered and the request shows as Pending approval

---

---

# ACT 8 — EXECUTIVE APPROVAL
## Kofi Mensah reviews and approves the payment request

**Switch account to:** `kofi.mensah` (Executive Management)

---

### CASE-LI-35 — Reviewing and approving the payment

**Story:**
Kofi sees the pending payment request for GHS 20,000 and approves it.

**What to do:**
1. Log in as `kofi.mensah`
2. Navigate to Finance or Approvals
3. Open payment request INV-VCS-001
4. Review: payee, amount, project, description
5. Approve with note: `Approved — first materials delivery confirmed by PM`

**Verify:**
- [ ] Payment request is visible in Kofi's approval queue
- [ ] Approval action is available (Kofi has payments-approve permission)
- [ ] Approving records decision, actor, timestamp, and note
- [ ] Status changes to Approved
- [ ] Yaw can see the approval decision on his end
- [ ] The approved amount is reflected in budget commitments or expenditure

---

---

# ACT 9 — CONTRACTOR EXPERIENCE
## Kofi Acheampong submits a progress claim

**Switch account to:** `kofi.acheampong` (Contractor)

---

### CASE-LI-36 — Contractor scoped login

**Story:**
Kofi Acheampong logs in. He should only see RD-001 and nothing internal.

**What to do:**
Log in as `kofi.acheampong`.

**Verify:**
- [ ] Login succeeds
- [ ] Only RD-001 is visible
- [ ] Finance, Procurement, Workforce, and other internal sections are not accessible
- [ ] No internal staff records or budget figures are visible

---

### CASE-LI-37 — Viewing assigned contract and scope

**Story:**
Kofi Acheampong reviews his contract and scope of work.

**What to do:**
Navigate to Contracts or the project workspace and open CTR-RD-001-01.

**Verify:**
- [ ] Contract is visible with correct details (value GHS 65,000, scope, dates, status)
- [ ] Contract value is visible to the contractor
- [ ] Assigned work packages or scope description is accessible
- [ ] Contracts from other projects are not visible

---

### CASE-LI-38 — Creating and submitting a progress claim

**Story:**
One week in, Kofi Acheampong submits a progress claim for 30% completion.

**What to do:**
Create a contractor progress submission:
- Contract: `CTR-RD-001-01`
- Period Start: 1 week ago, Period End: today
- Completion Percent: `30`
- Description: `Vegetation clearing completed on the northern 100 metres of the road corridor. Access track established. Site preparation approximately 30% complete.`

Submit the claim.

**Verify:**
- [ ] Progress submission form is accessible to the contractor
- [ ] Submission is created as Draft initially
- [ ] Submitting changes status to Submitted
- [ ] Contractor cannot approve their own claim
- [ ] The claim appears in Ama's review queue

---

---

# ACT 10 — INVESTOR ONBOARDING AND PORTAL
## Kofi Mensah onboards Nana Adjei as a project investor

**Switch account to:** `kofi.mensah` (Executive Management)

**Note:** Nana's user account was already created in CASE-LI-07.
This act covers creating his investor relationship and granting content access.

---

### CASE-LI-39 — Creating the investor relationship

**Story:**
Kofi creates Nana's formal investment relationship, scoped to RD-001.

**What to do:**
Open **Investor Content → Investors & Access**, and use **Step 2 · Link account to a relationship**:
- Investor account: `nana.adjei`
- Relationship name: `Nana Adjei — Road Project Investment`
- Relationship type: `Project financier`
- Access scope: `Project`
- Project: `RD-001 · BSK Internal Road Network`
- Status: `Active`, Effective from: today
- Notes: `Capital investor in the BSK Internal Road Network project`

**Verify:**
- [ ] Investor relationship form is accessible to `kofi.mensah` (Executive Management)
- [ ] All fields accept input correctly
- [ ] Relationship is saved and appears in **Investor access directory** with investor name, username, and project code
- [ ] Scope validation works — project scope requires a project, development scope requires a development
- [ ] Nana's account appears in the Investor account dropdown (internal staff do not)

---

### CASE-LI-40 — Granting content access to the investor

**Story:**
Kofi grants Nana access to approved updates, milestones, announcements, and
documents. Financial summaries remain disabled for this release.

**What to do:**
On Nana's relationship card in **Investor access directory**, toggle the **Content access** chips:
- **Approved updates:** active (check)
- **Milestones:** active (check)
- **Announcements:** active (check)
- **Documents:** active (check)
- **Financial summaries (off):** disabled by policy

**Verify:**
- [ ] Content access chips are available directly on the relationship card
- [ ] Individual grant categories can be toggled on/off independently
- [ ] **Financial summaries (off)** cannot be enabled
- [ ] Active grants persist after page refresh

---

### CASE-LI-41 — Drafting and publishing an investor update

**Story:**
Ama drafts a progress update for Nana, submits it to Kofi for approval,
and Kofi publishes it. A two-account handoff.

**Step 1 — Ama drafts the update** (switch to `ama.boateng`):

Create a draft investor update:
- Scope: `Project — RD-001`, Content Type: `Update`
- Title: `BSK Internal Road Network — First Week Progress`
- Body: `Construction on the BSK Internal Road Network has commenced. The site preparation
  phase is underway, with vegetation clearing completed on the northern section of the
  road corridor. The team is on schedule for the first milestone. A further update
  will follow at the next milestone review.`
- Audience: Select `Nana Adjei — Road Project Investment`

Submit for review.

**Step 2 — Kofi approves and publishes** (switch to `kofi.mensah`):

1. Open the submitted update in the investor content queue
2. Review content and audience selection
3. Approve it, then publish it

**Verify:**
- [ ] Draft update can be created by the PM (Ama)
- [ ] Audience selection shows Nana's relationship
- [ ] Submit changes status to Submitted
- [ ] Kofi sees the update in his approval queue
- [ ] Ama cannot approve her own update — only the designated approver can
- [ ] Publishing sets status to Published with published_by and published_at recorded
- [ ] Only Nana's relationship is in the published recipients

---

---

# ACT 11 — INVESTOR PORTAL EXPERIENCE
## Nana Adjei logs in and reviews his investment

**Switch account to:** `nana.adjei` (Investor)

---

### CASE-LI-42 — Investor login and portal landing

**Story:**
Nana logs in to check on his road project investment.

**What to do:**
Log in as `nana.adjei`.

**Verify:**
- [ ] Login succeeds
- [ ] Nana lands on the investor portal — NOT the internal operations dashboard
- [ ] Internal navigation (Projects, Site Operations, Procurement, Finance, Workforce) is NOT visible
- [ ] The portal shows his relationship: `Nana Adjei — Road Project Investment`
- [ ] No internal data (attendance, procurement, raw reports) is visible anywhere

---

### CASE-LI-43 — Viewing the published project update

**Story:**
Nana opens the published progress update that Ama drafted and Kofi approved.

**What to do:**
Navigate to Updates in the investor portal and open the published update.

**Verify:**
- [ ] The published update is visible to Nana
- [ ] Title, body content, and publication date display correctly
- [ ] No draft, submitted, or rejected updates are visible
- [ ] No internal operational detail appears anywhere in the update view

---

### CASE-LI-44 — Access isolation check

**Story:**
Nana must not be able to reach any internal data or any other investor's records.

**What to do:**
1. Note the URL structure of the investor portal
2. Try navigating directly to internal sections — Projects, Site Operations, Finance
3. Try accessing an unrelated relationship ID directly in the URL if determinable

**Verify:**
- [ ] Direct navigation to internal sections is blocked or cleanly redirected
- [ ] Internal API endpoints return 403 from Nana's session
- [ ] Attempting to access an unrelated relationship ID returns 403
- [ ] No internal data leaks through any list or export endpoint

---

---

# ACT 12 — EXECUTIVE & ADMIN REVIEW
## Kofi Mensah reviews the audit trail; Platform Admin verifies system state

**Switch account to:** `kofi.mensah` (Executive Management) for CASE-LI-45, then `platform.admin` (Super Administrator) for Django admin/log checks in CASE-LI-46

---

### CASE-LI-45 — Audit log review

**Story:**
Kofi (as Executive Management, with `audit-view` — not superuser) confirms every
important action from this walkthrough is in the audit log.

**What to do:**
Navigate to Audit or Activity Log and look for entries covering:
- Project creation
- Site report submission and approval
- Material request approval
- Payment request submission and approval
- Investor relationship creation
- Investor update publication

**Verify:**
- [ ] Audit log is accessible
- [ ] Entries show: actor, action type, record type, record ID, timestamp
- [ ] Site report submission is logged
- [ ] Payment approval is logged
- [ ] Investor update publication is logged
- [ ] No sensitive internal data is logged in a way that could leak to investor views

---

### CASE-LI-46 — Full system state check

**Story:**
Final verification — all data is consistent, nothing is broken, platform is clean.

**What to do:**
1. As `kofi.mensah`, review the executive dashboard for RD-001
2. Check that budget figures are consistent (expenses deducted, payment approved)
3. Check that task progress rolls up to work package and project level
4. Switch to `platform.admin`, navigate to Django admin (`/admin/`), and verify no model errors
5. Run: `docker compose logs backend --tail 50` and check for unhandled exceptions

**Verify:**
- [ ] Executive dashboard shows correct project status, budget, and activity
- [ ] No broken relationships or orphaned records visible
- [ ] Budget utilization is calculated correctly from actual expense records
- [ ] Task progress rolls up correctly through work package to project level
- [ ] Django admin loads all models without 500 errors
- [ ] No unhandled exceptions in the backend logs

---

---

*Document created: pre-walkthrough baseline*
*Last updated: updated ACT 2 (CASE-LI-09–11) with inline `+ Add category`, hierarchy/project/site CRUD checks, and phase-loading verification*
*Total cases: 46 across 12 acts, 1 super admin, and 7 role characters*
