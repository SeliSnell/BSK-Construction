import { useEffect, useMemo, useState } from 'react'
import { EmptyState, LoadingState } from '../Feedback'
import { SearchAndFilter, type FilterOption } from '../ui/SearchAndFilter'
import { TimelineItem } from '../ui/TimelineItem'
import { loadAggregatedWorkspaceData, type ActivityEntry } from './workAggregator'

type ActivityPageProps = {
  organizationId: string
  activeProjectId: string
  activeProjectName: string
  permissions: Set<string>
  onNavigate: (page: string) => void
}

const CATEGORY_FILTERS: FilterOption[] = [
  { value: 'all', label: 'All updates' },
  { value: 'reports', label: 'Site reports' },
  { value: 'approvals', label: 'Approvals' },
  { value: 'procurement', label: 'Procurement' },
  { value: 'issues', label: 'Issues' },
]

export function ActivityPage({
  organizationId,
  activeProjectId,
  activeProjectName,
  permissions,
  onNavigate,
}: ActivityPageProps) {
  const [entries, setEntries] = useState<ActivityEntry[]>([])
  const [loading, setLoading] = useState(true)
  const [category, setCategory] = useState('all')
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
      .then((data) => setEntries(data.activities))
      .catch(() => { /* Handled per-source inside aggregator */ })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false)
      })
    return () => controller.abort()
  }, [organizationId, activeProjectId, activeProjectName, permissions])

  const visibleEntries = useMemo(() => {
    const q = search.trim().toLowerCase()
    return entries.filter((entry) => {
      if (category !== 'all' && entry.category !== category) return false
      if (!q) return true
      return entry.title.toLowerCase().includes(q) || entry.description.toLowerCase().includes(q)
    })
  }, [entries, category, search])

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
      <section className="bsk-home-hero">
        <div className="bsk-home-hero-copy">
          <span className="bsk-home-eyebrow">CHRONOLOGICAL UPDATES</span>
          <h1>Activity</h1>
          <p>Recent submissions, approvals, material requests, and site issues for {activeProjectName}.</p>
        </div>
      </section>

      <section className="bsk-section-card">
        <SearchAndFilter
          activeFilter={category}
          filters={CATEGORY_FILTERS}
          onFilterChange={setCategory}
          onSearchChange={setSearch}
          searchLabel="Search activity"
          searchPlaceholder="Filter activity updates…"
          searchValue={search}
        />

        {loading ? (
          <LoadingState label="Loading activity feed" />
        ) : visibleEntries.length > 0 ? (
          <div className="bsk-timeline">
            {visibleEntries.map((entry) => (
              <TimelineItem
                badgeLabel={entry.badgeLabel}
                badgeTone={entry.badgeTone}
                description={entry.description}
                icon={entry.icon}
                key={entry.id}
                onOpen={() => onNavigate(entry.targetPage)}
                timestamp={entry.timestamp}
                title={entry.title}
              />
            ))}
          </div>
        ) : (
          <EmptyState
            icon="activity"
            title="No recent activity"
            description="Operational updates will appear here as site reports, approvals, and issues are recorded."
          />
        )}
      </section>
    </div>
  )
}
