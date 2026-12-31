import { useEffect, useMemo, useState } from 'react'
import { EmptyState, LoadingState } from '../Feedback'
import { SearchAndFilter, type FilterOption } from '../ui/SearchAndFilter'
import { StatusBadge } from '../ui/StatusBadge'
import { WorkItemCard } from '../ui/WorkItemCard'
import { loadAggregatedWorkspaceData, type WorkBucket, type WorkItem } from './workAggregator'

type MyWorkPageProps = {
  organizationId: string
  activeProjectId: string
  activeProjectName: string
  permissions: Set<string>
  onNavigate: (page: string) => void
}

const BUCKET_FILTERS: FilterOption[] = [
  { value: 'all', label: 'All' },
  { value: 'attention', label: 'Needs attention' },
  { value: 'todo', label: 'To do' },
  { value: 'in_progress', label: 'In progress' },
  { value: 'completed', label: 'Completed' },
]

export function MyWorkPage({
  organizationId,
  activeProjectId,
  activeProjectName,
  permissions,
  onNavigate,
}: MyWorkPageProps) {
  const [items, setItems] = useState<WorkItem[]>([])
  const [loading, setLoading] = useState(true)
  const [bucket, setBucket] = useState<string>('all')
  const [search, setSearch] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    loadAggregatedWorkspaceData({
      organizationId,
      activeProjectId,
      projectName: activeProjectName,
      permissions,
      signal: controller.signal,
    })
      .then((data) => setItems(data.workItems))
      .catch(() => { /* Handled per-source inside aggregator */ })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false)
      })
    return () => controller.abort()
  }, [organizationId, activeProjectId, activeProjectName, permissions])

  const counts = useMemo(() => {
    const map: Record<WorkBucket, number> = { attention: 0, todo: 0, in_progress: 0, completed: 0 }
    for (const item of items) map[item.bucket] += 1
    return map
  }, [items])

  const visibleItems = useMemo(() => {
    const q = search.trim().toLowerCase()
    return items.filter((item) => {
      if (bucket !== 'all' && item.bucket !== bucket) return false
      if (!q) return true
      return (
        item.title.toLowerCase().includes(q)
        || item.subtitle.toLowerCase().includes(q)
        || item.module.toLowerCase().includes(q)
      )
    })
  }, [items, bucket, search])

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
      <section className="bsk-home-hero">
        <div className="bsk-home-hero-copy">
          <span className="bsk-home-eyebrow">PERSONAL WORK QUEUE</span>
          <h1>My Work</h1>
          <p>Actionable tasks, reports, inspections, requests, and approvals for {activeProjectName}.</p>
        </div>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px' }}>
          <StatusBadge label={`${counts.attention} Needs attention`} tone="warning" />
          <StatusBadge label={`${counts.todo} To do`} tone="neutral" />
          <StatusBadge label={`${counts.in_progress} In progress`} tone="info" />
          <StatusBadge label={`${counts.completed} Completed`} tone="success" />
        </div>
      </section>

      <section className="bsk-section-card">
        <SearchAndFilter
          activeFilter={bucket}
          filters={BUCKET_FILTERS}
          onFilterChange={setBucket}
          onSearchChange={setSearch}
          searchLabel="Search my work"
          searchPlaceholder="Search tasks, reports, requests, or issues…"
          searchValue={search}
        />

        {loading ? (
          <LoadingState label="Loading your work queue" />
        ) : visibleItems.length > 0 ? (
          <div className="bsk-action-grid">
            {visibleItems.map((item) => (
              <WorkItemCard
                actionLabel={`Open ${item.module}`}
                key={item.id}
                metaLeft={`${item.module} · ${item.updatedAt}`}
                onAction={() => onNavigate(item.targetPage)}
                statusLabel={item.statusLabel}
                statusTone={item.statusTone}
                subtitle={item.subtitle}
                title={item.title}
              />
            ))}
          </div>
        ) : (
          <EmptyState
            icon="check"
            title="No matching work items"
            description="Adjust your filter or switch projects to view other responsibilities."
          />
        )}
      </section>
    </div>
  )
}
