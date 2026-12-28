export function slugifyCode(value: string, maxLength = 50): string {
  return value
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, maxLength)
}

export function suggestCodeFromName(
  form: HTMLFormElement | null,
  nameValue: string,
  isEditing: boolean,
  maxLength = 50,
) {
  if (isEditing || !form) return
  const codeInput = form.elements.namedItem('code')
  if (!(codeInput instanceof HTMLInputElement)) return
  if (codeInput.dataset.manual === 'true') return
  codeInput.value = slugifyCode(nameValue, maxLength)
}

export function markCodeManual(input: HTMLInputElement) {
  input.dataset.manual = input.value ? 'true' : ''
}

export function todayLocalIso(): string {
  const value = new Date()
  return `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, '0')}-${String(value.getDate()).padStart(2, '0')}`
}

export function suggestUsername(firstName: string, lastName: string): string {
  const clean = (part: string) => part.toLowerCase().trim().replace(/[^a-z0-9]+/g, '')
  const first = clean(firstName)
  const last = clean(lastName)
  if (!first && !last) return ''
  return first && last ? `${first}.${last}` : first || last
}

export const CONTRACTOR_ROLES = [
  'Civil Works Contractor',
  'Building & Structural Contractor',
  'Earthworks Contractor',
  'Road & Drainage Contractor',
  'Electrical Contractor',
  'Plumbing & Mechanical Contractor',
  'Roofing & Steel Contractor',
  'Finishing Contractor',
] as const

export const MATERIAL_CATEGORIES = [
  'Concrete',
  'Aggregates',
  'Steel',
  'Masonry & Blocks',
  'Timber & Formwork',
  'Plumbing & Drainage',
  'Electrical',
  'Finishing',
  'Fuel & Lubricants',
  'PPE & Safety',
] as const

export const MATERIAL_UNITS = [
  { value: 'bag', label: 'bag (e.g. 50kg cement)' },
  { value: 'tonne', label: 'tonne' },
  { value: 'm3', label: 'm3 (cubic metre)' },
  { value: 'm2', label: 'm2 (square metre)' },
  { value: 'm', label: 'm (linear metre)' },
  { value: 'length', label: 'length (e.g. rebar)' },
  { value: 'piece', label: 'piece / each' },
  { value: 'litre', label: 'litre' },
  { value: 'kg', label: 'kg' },
  { value: 'roll', label: 'roll' },
  { value: 'set', label: 'set' },
] as const
