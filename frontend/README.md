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

The current overview and project register use clearly labeled illustrative preview data. They are not live BSK City records. The navigation permission set is local preview data until frontend authentication is connected to `/api/auth/me/`; the backend remains the authorization boundary.
