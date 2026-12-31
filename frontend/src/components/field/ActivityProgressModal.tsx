import { BottomSheet } from '../ui/BottomSheet'
import { EvidenceGallery, type EvidenceItem } from '../ui/EvidenceGallery'
import { ProgressIndicator } from '../ui/ProgressIndicator'
import { StatusBadge } from '../ui/StatusBadge'

type ActivityProgressModalProps = {
  open: boolean
  title: string
  projectName: string
  status: string
  reportedPercent: number
  verifiedPercent?: number | null
  evidence?: EvidenceItem[]
  onDownloadEvidence?: (item: EvidenceItem) => void
  onClose: () => void
  onReportProgress?: () => void
  onReportIssue?: () => void
}

export function ActivityProgressModal({
  open,
  title,
  projectName,
  status,
  reportedPercent,
  verifiedPercent = null,
  evidence = [],
  onDownloadEvidence,
  onClose,
  onReportProgress,
  onReportIssue,
}: ActivityProgressModalProps) {
  return (
    <BottomSheet
      onClose={onClose}
      open={open}
      subtitle={projectName}
      title={title}
    >
      <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
        <StatusBadge label={status.replaceAll('_', ' ')} tone={status === 'completed' ? 'success' : 'info'} />
        <StatusBadge label="Reported vs. Verified tracked separately" tone="neutral" />
      </div>

      <ProgressIndicator
        label="Field reported progress"
        percent={reportedPercent}
        sublabel="Submitted by site"
        variant="default"
      />

      <ProgressIndicator
        label="Verified / approved progress"
        percent={verifiedPercent ?? (status === 'completed' ? 100 : 0)}
        sublabel={verifiedPercent === null && status !== 'completed' ? 'Pending engineering verification' : 'Verified'}
        variant="verified"
      />

      <div>
        <h3 style={{ fontSize: '14px', margin: '8px 0' }}>Supporting evidence</h3>
        <EvidenceGallery items={evidence} onDownload={onDownloadEvidence} />
      </div>

      {(onReportProgress || onReportIssue) && (
        <div className="bsk-guided-actions">
          {onReportIssue && (
            <button className="button-secondary" onClick={onReportIssue} type="button">
              Report issue
            </button>
          )}
          {onReportProgress && (
            <button className="button-primary" onClick={onReportProgress} type="button">
              Update progress
            </button>
          )}
        </div>
      )}
    </BottomSheet>
  )
}
