import { useState } from 'react'
import { Icon } from '../Icon'
import { BottomSheet } from '../ui/BottomSheet'
import { StatusBadge } from '../ui/StatusBadge'

export type ShellProjectOption = {
  id: string
  code: string
  name: string
  development_phase?: string
}

type ProjectSelectorProps = {
  projects: ShellProjectOption[]
  activeProjectId: string
  onSelectProject: (projectId: string) => void
  variant: 'desktop' | 'mobile'
}

export function ProjectSelector({
  projects,
  activeProjectId,
  onSelectProject,
  variant,
}: ProjectSelectorProps) {
  const [sheetOpen, setSheetOpen] = useState(false)

  if (projects.length === 0) return null

  const activeProject = projects.find((p) => p.id === activeProjectId) ?? projects[0]

  if (variant === 'desktop') {
    return (
      <label className="bsk-project-pill">
        <span>Active project</span>
        <select
          aria-label="Active project"
          onChange={(event) => onSelectProject(event.target.value)}
          value={activeProjectId}
        >
          {projects.map((project) => (
            <option key={project.id} value={project.id}>
              {project.code} · {project.name}
            </option>
          ))}
        </select>
      </label>
    )
  }

  return (
    <>
      <button
        aria-label="Switch active project"
        className="bsk-mobile-project-btn"
        onClick={() => setSheetOpen(true)}
        type="button"
      >
        <div style={{ minWidth: 0 }}>
          <small>Active site / project</small>
          <strong>{activeProject.code} · {activeProject.name}</strong>
        </div>
        <Icon name="chevron-down" size={18} />
      </button>

      <BottomSheet
        onClose={() => setSheetOpen(false)}
        open={sheetOpen}
        subtitle="Select the project context for your field actions"
        title="Switch Project"
      >
        {projects.map((project) => {
          const isCurrent = project.id === activeProjectId
          return (
            <button
              className={`bsk-action-card${isCurrent ? ' bsk-action-card--primary' : ''}`}
              key={project.id}
              onClick={() => {
                onSelectProject(project.id)
                setSheetOpen(false)
              }}
              type="button"
            >
              <span className="bsk-action-card-icon">
                <Icon name="projects" size={18} />
              </span>
              <span className="bsk-action-card-copy">
                <strong>{project.name}</strong>
                <span>{project.code}{project.development_phase ? ` · ${project.development_phase}` : ''}</span>
              </span>
              {isCurrent && <StatusBadge label="Active" tone="warning" />}
            </button>
          )
        })}
      </BottomSheet>
    </>
  )
}
