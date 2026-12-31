import { useState } from 'react'
import { Icon } from '../Icon'
import { EmptyState } from '../Feedback'
import { StatusBadge } from '../ui/StatusBadge'

type NotificationPanelProps = {
  activeProjectName?: string
  onNavigate: (page: string) => void
}

export function NotificationPanel({ activeProjectName, onNavigate }: NotificationPanelProps) {
  const [open, setOpen] = useState(false)

  return (
    <div className="bsk-popover-anchor">
      <button
        aria-expanded={open}
        aria-label="Notifications and activity"
        className="bsk-icon-btn"
        onClick={() => setOpen((prev) => !prev)}
        type="button"
      >
        <Icon name="bell" size={18} />
      </button>

      {open && (
        <div className="bsk-popover" role="dialog" aria-label="Notifications">
          <div className="bsk-popover-head">
            <strong>Notifications</strong>
            <StatusBadge label="Live" tone="info" />
          </div>
          <EmptyState
            icon="bell"
            title="Workspace connected"
            description={
              activeProjectName
                ? `Contextual alerts for ${activeProjectName} will surface here as My Work & Activity roll out.`
                : 'Contextual operational alerts will surface here.'
            }
          />
          <div style={{ marginTop: '10px', display: 'flex', justifyContent: 'flex-end' }}>
            <button
              className="button-secondary"
              onClick={() => {
                setOpen(false)
                onNavigate('Activity')
              }}
              type="button"
            >
              View activity feed
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
