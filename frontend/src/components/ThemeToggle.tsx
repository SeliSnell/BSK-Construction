import { Icon } from './Icon'
import { useTheme } from '../theme'

interface ThemeToggleProps {
  className?: string
}

export function ThemeToggle({ className = '' }: ThemeToggleProps) {
  const { theme, toggleTheme } = useTheme()
  const isDark = theme === 'dark'
  const label = isDark ? 'Switch to light mode' : 'Switch to dark mode'

  return (
    <button
      aria-label={label}
      className={`theme-toggle ${className}`.trim()}
      onClick={toggleTheme}
      title={label}
      type="button"
    >
      <Icon name={isDark ? 'sun' : 'moon'} size={15} />
      <span>{isDark ? 'Light' : 'Dark'}</span>
    </button>
  )
}
