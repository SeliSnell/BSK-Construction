# BSK City Frontend

The frontend is a single React application with role-based workspaces. Users share the same application and design system; navigation and available actions will be driven by backend-provided permissions. Frontend visibility is not an authorization boundary.

## Stack

- React
- TypeScript
- Vite
- Tailwind CSS

## Local development

```powershell
npm ci
npm run dev
```

## Validation

```powershell
npm run lint
npm run build
```

The app supports local sign-up through `/api/auth/signup-options/` and `/api/auth/register/` when `ALLOW_PUBLIC_SIGNUP=true`; new accounts get the selected role in the selected active organization. Contractor/subcontractor sign-ups must choose an active project and receive project-scoped access. Registration must only be enabled in trusted test/development environments because role choice grants permissions immediately. The super-administrator role is excluded. The app signs in through `/api/auth/token/`, loads the current user's roles and permissions from `/api/auth/me/`, and scopes navigation and project views to the selected organization. The overview and project register use live project records; project creation and progress/schedule views use project APIs. Planning can create and view work packages, tasks, and milestones. Site reports can be saved, submitted, reviewed, and returned. Workforce attendance/deployment, contractor claims, procurement and inventory operations, and finance records use their live APIs. These screens are being integrated incrementally; issues, documents, administration, and reporting are still placeholders. Backend authorization remains authoritative.

Vite proxies `/api` to `http://localhost:8000` for local npm development. Docker Compose sets the proxy target to the backend service name.
