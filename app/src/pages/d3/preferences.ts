export const DEFAULT_D3_NAME = 'D3 di YNA'
const PREVIOUS_DEFAULT_D3_NAME = 'D3 di Luca'
const NAME_KEY = 'vacuula.d3.name'
const VOLUME_KEY = 'vacuula.d3.volume'
const APPEARANCE_KEY = 'vacuula.d3.appearance'

export const shortcuts = [
    { id: 'rave', label: 'Rave' },
    { id: 'map', label: 'Mappa' },
    { id: 'audio', label: 'Brani' },
    { id: 'none', label: 'Nessuna' },
] as const

export type D3Appearance = {
    density: 'comfortable' | 'compact'
    motion: 'auto' | 'reduced'
    shortcut: (typeof shortcuts)[number]['id']
}

const defaultAppearance: D3Appearance = { density: 'comfortable', motion: 'auto', shortcut: 'rave' }

function read(key: string) {
    try { return localStorage.getItem(key) } catch { return null }
}

function write(key: string, value: string) {
    try { localStorage.setItem(key, value) } catch { /* The active page still keeps the preference. */ }
}

export function getD3Name() {
    const saved = read(NAME_KEY)?.trim().slice(0, 28)
    return saved && saved !== PREVIOUS_DEFAULT_D3_NAME ? saved : DEFAULT_D3_NAME
}

export function saveD3Name(name: string) {
    const value = name.trim().slice(0, 28) || DEFAULT_D3_NAME
    write(NAME_KEY, value)
    return value
}

export function getD3Volume() {
    const saved = read(VOLUME_KEY)
    const volume = Number(saved)
    return saved !== null && Number.isInteger(volume) && volume >= 0 && volume <= 100 ? volume : 90
}

export function saveD3Volume(volume: number) {
    write(VOLUME_KEY, String(volume))
}

export function getD3Appearance(): D3Appearance {
    const stored = read(APPEARANCE_KEY)
    if (!stored) return defaultAppearance
    try {
        const saved: Partial<D3Appearance> | null = JSON.parse(stored)
        const shortcut = shortcuts.find(option => option.id === saved?.shortcut)
        return {
            density: saved?.density === 'compact' ? 'compact' : defaultAppearance.density,
            motion: saved?.motion === 'reduced' ? 'reduced' : defaultAppearance.motion,
            shortcut: shortcut?.id ?? defaultAppearance.shortcut,
        }
    } catch { return defaultAppearance }
}

export function saveD3Appearance(appearance: D3Appearance) {
    write(APPEARANCE_KEY, JSON.stringify(appearance))
}
