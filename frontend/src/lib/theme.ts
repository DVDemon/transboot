export type Theme = 'dark' | 'light'

const STORAGE_KEY = 'transbot-theme'

export function getInitialTheme(): Theme {
  // ?theme=dark|light — удобно для закладок и проверки оформления
  try {
    const param = new URLSearchParams(window.location.search).get('theme')
    if (param === 'light' || param === 'dark') return param
  } catch {
    /* нет URLSearchParams — не критично */
  }
  try {
    const saved = localStorage.getItem(STORAGE_KEY)
    if (saved === 'light' || saved === 'dark') return saved
  } catch {
    /* приватный режим */
  }
  return window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark'
}

export function applyTheme(theme: Theme) {
  document.documentElement.dataset.theme = theme
  try {
    localStorage.setItem(STORAGE_KEY, theme)
  } catch {
    /* игнорируем */
  }
}
