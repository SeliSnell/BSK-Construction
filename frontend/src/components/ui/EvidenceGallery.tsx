import { EmptyState } from '../Feedback'
import { StatusBadge } from './StatusBadge'

export type EvidenceItem = {
  id: string
  file_name: string
  kind: string
  description?: string
  created_at?: string
}

type EvidenceGalleryProps = {
  items: EvidenceItem[]
  onDownload?: (item: EvidenceItem) => void
  emptyTitle?: string
  emptyDescription?: string
}

export function EvidenceGallery({
  items,
  onDownload,
  emptyTitle = 'No evidence attached yet',
  emptyDescription = 'Photos or documents uploaded for this record will appear here.',
}: EvidenceGalleryProps) {
  if (items.length === 0) {
    return <EmptyState icon="documents" title={emptyTitle} description={emptyDescription} />
  }

  return (
    <div className="bsk-evidence-grid">
      {items.map((item) => (
        <article className="bsk-evidence-card" key={item.id}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '6px' }}>
            <StatusBadge label={item.kind} tone={item.kind === 'photo' ? 'info' : 'neutral'} />
            {item.created_at && <span>{item.created_at.slice(0, 10)}</span>}
          </div>
          <strong>{item.file_name}</strong>
          {item.description && <span>{item.description}</span>}
          {onDownload && (
            <button
              className="button-secondary"
              onClick={() => onDownload(item)}
              style={{ marginTop: 'auto', minHeight: '36px', fontSize: '12.5px' }}
              type="button"
            >
              View / Download
            </button>
          )}
        </article>
      ))}
    </div>
  )
}
