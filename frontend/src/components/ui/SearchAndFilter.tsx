import { Icon } from '../Icon'

export type FilterOption = {
  value: string
  label: string
}

type SearchAndFilterProps = {
  searchValue: string
  onSearchChange: (value: string) => void
  searchPlaceholder?: string
  searchLabel?: string
  filters?: FilterOption[]
  activeFilter?: string
  onFilterChange?: (value: string) => void
}

export function SearchAndFilter({
  searchValue,
  onSearchChange,
  searchPlaceholder = 'Search…',
  searchLabel = 'Search',
  filters,
  activeFilter,
  onFilterChange,
}: SearchAndFilterProps) {
  return (
    <div className="bsk-search-filter">
      <div className="bsk-search-box">
        <Icon name="search" size={16} />
        <input
          aria-label={searchLabel}
          onChange={(event) => onSearchChange(event.target.value)}
          placeholder={searchPlaceholder}
          type="search"
          value={searchValue}
        />
      </div>
      {filters && filters.length > 0 && onFilterChange && (
        <div className="bsk-filter-pills" role="group" aria-label="Filter options">
          {filters.map((option) => (
            <button
              aria-pressed={activeFilter === option.value}
              className={`bsk-filter-pill${activeFilter === option.value ? ' is-active' : ''}`}
              key={option.value}
              onClick={() => onFilterChange(option.value)}
              type="button"
            >
              {option.label}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
