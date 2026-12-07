export const DEFAULT_D3_NAME = 'D3 di YNA'
const PREVIOUS_DEFAULT_D3_NAME = 'D3 di Luca'
const NAME_KEY = 'vacuula.d3.name'
const VOLUME_KEY = 'vacuula.d3.volume'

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
