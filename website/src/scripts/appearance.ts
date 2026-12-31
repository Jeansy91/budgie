// Brightness: applies, persists and marks the chosen menu item (any element with data-set-mode).
const MODE_KEY = 'starlight-theme' // Starlight's key: '' means "follow the system"
const root = document.documentElement
const system = matchMedia('(prefers-color-scheme: dark)')

function read(): string {
  try {
    return localStorage.getItem(MODE_KEY) ?? ''
  } catch {
    return ''
  }
}

const stored = read()
let mode = stored === 'light' || stored === 'dark' ? stored : 'auto'

function apply() {
  root.dataset.mode = mode
  root.dataset.theme = mode === 'auto' ? (system.matches ? 'dark' : 'light') : mode
  document.querySelectorAll<HTMLElement>('[data-set-mode]').forEach((b) => b.setAttribute('aria-checked', String(b.dataset.setMode === mode)))
}

document.addEventListener('click', (e) => {
  const b = (e.target as Element | null)?.closest<HTMLElement>('[data-set-mode]')
  if (!b?.dataset.setMode) return
  mode = b.dataset.setMode
  try {
    localStorage.setItem(MODE_KEY, mode === 'auto' ? '' : mode)
  } catch {}
  apply()
})
system.addEventListener('change', apply)
window.addEventListener('storage', (e) => {
  if (e.key !== MODE_KEY) return
  mode = e.newValue || 'auto'
  apply()
})
apply()
