import { BASE_PATH } from '../../http'

export type AudioJob = {
    state: 'playing' | 'finished' | 'stopped' | 'error'
    phase: 'sending' | 'playback' | 'stopping' | null
    message: string
}

export type Rave = {
    available: boolean
    title?: string
    duration?: number
    job: { active: boolean; move: boolean; message: string; part: number; total: number } | null
}

export type AudioLibrary = {
    items: { id: string; name: string; duration: number }[]
    original_speaker: { available: boolean; reason: string; job: AudioJob | null }
    speech?: { available: boolean; reason: string }
    rave?: Rave
}

export function robotPath(serial: string) {
    return `/robot/${encodeURIComponent(serial)}`
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
    const response = await fetch(`${BASE_PATH}/api${path}`, {
        cache: 'no-store', signal: AbortSignal.timeout(10000), ...init,
    })
    const data = await response.json()
    if (!response.ok) throw new Error(typeof data.error === 'string' ? data.error : 'Il comando non è riuscito.')
    return data as T
}

export function post<T = unknown>(path: string, body: object = {}) {
    return request<T>(path, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    })
}
