import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import './styles/tokens.css'
import './styles/ui.css'
import './styles/shell.css'
import './styles/workspaces.css'
import './styles/field.css'
import App from './App.tsx'
import { applyTheme, getInitialTheme } from './theme.ts'

applyTheme(getInitialTheme())

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
