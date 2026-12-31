import { Icon, type IconName } from '../Icon'
import { StatusBadge, type StatusTone } from './StatusBadge'

type TimelineItemProps = {
  icon: IconName
  title: string
  description: string
  timestamp: string
  badgeLabel?: string
  badgeTone?: StatusTone
  onOpen?: () => void
}

export function TimelineItem({
  icon,
  title,
  description,
  timestamp,
  badgeLabel,
  badgeTone = 'neutral',
  onOpen,
}: TimelineItemProps) {
  return (
    <article className="bsk-timeline-item">
      <div className="bsk-timeline-dot">
        <Icon name={icon} size={17} />
      </div>
      <div className="bsk-timeline-body">
        <div className="bsk-timeline-head">
          <strong>{title}</strong>
          {badgeLabel && <StatusBadge label={badgeLabel} tone={badgeTone} />}
        </div>
        <p>{description}</p>
        <div className="bsk-timeline-foot">
          <span>{timestamp}</span>
          {onOpen && (
            <button className="text-button" onClick={onOpen} type="button">
              View record
            </button>
          )}
        </div>
      </div>
    </article>
  )
}
