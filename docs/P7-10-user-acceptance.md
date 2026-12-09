# P7-10 User Acceptance Walkthrough

## Scope

This walkthrough checks that representative roles can sign in, find their primary workflow, read records within their scope, and see the correct available actions. It uses the clearly labeled synthetic demo workspace and performs no record creation, submission, approval, return, cancellation, or deletion.

The seeded accounts all use `Demo-Access-2026` by default. Refresh the demo records first with `docker compose exec -T backend python manage.py seed_demo` when using the local development stack. Use a dedicated non-production database only.

## Representative scenarios and outcomes

| Role | Account | Workflow reviewed | Expected acceptance result |
|---|---|---|---|
| Executive | `demo.executive` | Portfolio overview and project register | Dashboard and four synthetic projects load; project register is visible |
| Project manager | `demo.manager` | Site report register and status filtering | Scoped reports load; submitted filter returns rows without an error |
| Site engineer | `demo.engineer` | Field reporting | Site operations and scoped reports load; new report action is available |
| Procurement reviewer | `demo.procurement` | Material approval queue | Submitted material requests and review controls are visible |
| Finance reviewer | `demo.finance` | Finance approval queue | A request can be opened for review; decision controls are visible and left untouched |
| Contractor | `demo.contractor` | Assigned contract and progress claim | Assigned contract and draft claim load; claim submission is available; contract creation is not |

## Run the walkthrough

From the repository root, with the development stack running and demo data seeded:

```powershell
Set-Location frontend
npm run test:e2e -- e2e/user-acceptance.spec.ts
```

The default Playwright base URL is `http://localhost:5173`. Set `E2E_BASE_URL` and `DEMO_PASSWORD` when using another local URL or demo password. The suite runs headless in Chrome and records traces on failure.

## Acceptance boundary

This automated walkthrough establishes role access, workflow discoverability, seeded-record visibility, and UI action availability. It does not represent business-owner approval of requirements, amounts, policy wording, or real operational data. A real stakeholder should still review the workflows before controlled production use; record names and any requested changes separately from the synthetic test outcomes.
