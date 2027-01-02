export type ThemeMode = "system" | "light" | "dark"

export const THEME_LABELS: Record<ThemeMode, string> = {
  system: "跟随系统",
  light: "浅色",
  dark: "深色",
}

const THEME_KEY = "litloop.themeMode"
const THEME_ORDER: ThemeMode[] = ["system", "light", "dark"]

let currentMode: ThemeMode = "system"
let mediaQuery: MediaQueryList | null = null
let listenerBound = false

function readStoredMode(): ThemeMode {
  try {
    const raw = localStorage.getItem(THEME_KEY)
    if (raw === "system" || raw === "light" || raw === "dark") return raw
  } catch {
    /* storage unavailable */
  }
  return "system"
}

export function getThemeMode(): ThemeMode {
  return currentMode
}

export function applyTheme(mode: ThemeMode): void {
  const prefersDark =
    mediaQuery?.matches ??
    (typeof window !== "undefined" && typeof window.matchMedia === "function"
      ? window.matchMedia("(prefers-color-scheme: dark)").matches
      : false)
  const isDark = mode === "dark" || (mode === "system" && prefersDark)
  document.documentElement.classList.toggle("dark", isDark)
}

export function setThemeMode(mode: ThemeMode): void {
  currentMode = mode
  try {
    localStorage.setItem(THEME_KEY, mode)
  } catch {
    /* storage unavailable */
  }
  applyTheme(mode)
}

export function nextThemeMode(mode: ThemeMode): ThemeMode {
  const idx = THEME_ORDER.indexOf(mode)
  return THEME_ORDER[(idx + 1) % THEME_ORDER.length]
}

export function initTheme(): ThemeMode {
  currentMode = readStoredMode()
  if (typeof window !== "undefined" && typeof window.matchMedia === "function") {
    mediaQuery = window.matchMedia("(prefers-color-scheme: dark)")
    if (!listenerBound) {
      mediaQuery.addEventListener("change", () => {
        if (currentMode === "system") applyTheme("system")
      })
      listenerBound = true
    }
  }
  applyTheme(currentMode)
  return currentMode
}
