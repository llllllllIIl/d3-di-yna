import { useCallback, useSyncExternalStore } from 'react'

// Runtime theme: two independent axes persisted in localStorage.
//   mode   -> data-theme  on <html>  ("dark" | "soft" | "light")
//   accent -> data-accent on <html>  (one of ACCENTS)
// The tokens themselves live in ./theme.css; index.html applies the stored
// values before any CSS loads so there is no flash of the wrong background.

export type ThemeMode = 'dark' | 'soft' | 'light'

export const THEME_MODES: ThemeMode[] = ['dark', 'soft', 'light']
export const DEFAULT_THEME: ThemeMode = 'dark'
export const THEME_STORAGE_KEY = 'vacuula.theme'

export interface AccentOption {
    id: string
    label: string
    /** Swatch colour in the appearance picker. */
    preview: string
}

// Add an accent here after adding its blocks in theme.css.
export const ACCENTS: AccentOption[] = [
    { id: 'mint', label: 'Menta', preview: '#3ddc97' },
    { id: 'gold', label: 'Oro', preview: '#e5cc91' },
    { id: 'jade', label: 'Giada', preview: '#92d8c0' },
    { id: 'ice', label: 'Ghiaccio', preview: '#b3c9f0' },
    { id: 'iris', label: 'Iris', preview: '#c4aff5' },
    { id: 'copper', label: 'Rame', preview: '#edaa91' },
]
export const DEFAULT_ACCENT = ACCENTS[0].id
export const ACCENT_STORAGE_KEY = 'vacuula.accent'

// Page background per mode. Must match --bg in theme.css and the script in index.html.
const PAGE_BACKGROUND: Record<ThemeMode, string> = {
    dark: '#0f1113',
    soft: '#25292e',
    light: '#f4f6f5',
}

const isThemeMode = (value: string | null): value is ThemeMode =>
    THEME_MODES.includes(value as ThemeMode)

const readStorage = (key: string): string | null => {
    try {
        return localStorage.getItem(key)
    } catch {
        return null
    }
}

const writeStorage = (key: string, value: string) => {
    try {
        localStorage.setItem(key, value)
    } catch {
        // storage unavailable (private mode, quota) - theme still applies for this session
    }
}

function readTheme(): ThemeMode {
    const stored = readStorage(THEME_STORAGE_KEY)
    return isThemeMode(stored) ? stored : DEFAULT_THEME
}

function readAccent(): string {
    const stored = readStorage(ACCENT_STORAGE_KEY)
    return ACCENTS.some(a => a.id === stored) ? (stored as string) : DEFAULT_ACCENT
}

let activeTheme = readTheme()
let activeAccent = readAccent()
const getTheme = () => activeTheme
const getAccent = () => activeAccent

/** Writes the current mode/accent to <html> (attributes, background, colour-scheme, theme-color). */
export function applyTheme(mode: ThemeMode = getTheme(), accent: string = getAccent()) {
    const html = document.documentElement
    html.setAttribute('data-theme', mode)
    html.setAttribute('data-accent', accent)
    html.style.backgroundColor = PAGE_BACKGROUND[mode]
    // "soft" is a dark scheme too (only "light" flips native controls/scrollbars).
    html.style.colorScheme = mode === 'light' ? 'light' : 'dark'
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', PAGE_BACKGROUND[mode])
}

// --- tiny external store so any component can subscribe ---
const listeners = new Set<() => void>()
const notify = () => listeners.forEach(fn => fn())
const subscribe = (fn: () => void) => {
    listeners.add(fn)
    return () => { listeners.delete(fn) }
}

export function setTheme(mode: ThemeMode) {
    activeTheme = mode
    writeStorage(THEME_STORAGE_KEY, mode)
    applyTheme(mode, getAccent())
    notify()
}

export function setAccent(accent: string) {
    if (!ACCENTS.some(a => a.id === accent)) return
    activeAccent = accent
    writeStorage(ACCENT_STORAGE_KEY, accent)
    applyTheme(getTheme(), accent)
    notify()
}

window.addEventListener('storage', event => {
    if (event.key !== null && event.key !== THEME_STORAGE_KEY && event.key !== ACCENT_STORAGE_KEY) return
    activeTheme = readTheme()
    activeAccent = readAccent()
    applyTheme()
    notify()
})

export function useTheme() {
    const theme = useSyncExternalStore(subscribe, getTheme, () => DEFAULT_THEME)
    const accent = useSyncExternalStore(subscribe, getAccent, () => DEFAULT_ACCENT)
    const set = useCallback((mode: ThemeMode) => setTheme(mode), [])
    const setAccentCb = useCallback((id: string) => setAccent(id), [])
    return { theme, setTheme: set, accent, setAccent: setAccentCb, isDark: theme !== 'light' }
}

// Make sure the attributes are present even if index.html's inline script was
// removed or blocked; harmless when it already ran.
applyTheme()
