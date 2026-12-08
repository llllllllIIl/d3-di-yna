import { useCallback, useEffect, useRef, useState, type PointerEvent } from 'react'
import { IoChevronBack, IoChevronDown, IoChevronForward, IoChevronUp, IoLockOpenOutline, IoStop } from 'react-icons/io5'
import { BASE_PATH } from '../../http'
import { CleaningMode } from '../../types/neato/gen3/state'
import { getGen3CleaningMode } from '../../utils/modes'
import CleaningProfile from '../d3/cleaningProfile'
import { post, robotPath } from '../d3/d3Api'
import ui from '../d3/d3.module.scss'
import styles from './control.module.scss'

type Combo = 'forward' | 'back' | 'arc-left' | 'arc-right' | 'pivot-left' | 'pivot-right' | 'stop'
type Session = { session: string; sequence: number }

const arrow: Record<string, Combo> = {
    ArrowUp: 'forward', ArrowDown: 'back', ArrowLeft: 'pivot-left', ArrowRight: 'pivot-right',
}

export default function Control({ serial, canDrive, connected, docked, fault }: {
    serial: string; canDrive: boolean; connected: boolean; docked: boolean; fault?: string
}) {
    const base = robotPath(serial)
    const session = useRef<Session | null>(null)
    const timer = useRef<ReturnType<typeof setInterval> | undefined>(undefined)
    const currentCombo = useRef<Combo>('stop')
    const pointer = useRef<number | null>(null)
    const key = useRef<string | null>(null)
    const lifetime = useRef(0)
    const knob = useRef<HTMLSpanElement>(null)
    const [ready, setReady] = useState(false)
    const [opening, setOpening] = useState(false)
    const [message, setMessage] = useState('')

    const clearHold = useCallback(() => {
        clearInterval(timer.current)
        timer.current = undefined
        currentCombo.current = 'stop'
        pointer.current = null
        key.current = null
        if (knob.current) {
            delete knob.current.dataset.held
            knob.current.style.removeProperty('transform')
        }
    }, [])

    const close = useCallback((notify = true) => {
        const current = session.current
        lifetime.current += 1
        clearHold()
        session.current = null
        setReady(false)
        setOpening(false)
        setMessage(current && notify ? 'Guida arrestata.' : '')
        if (!current) return
        const payload = JSON.stringify({ session: current.session })
        const url = `${BASE_PATH}/api${base}/drive/stop`
        const body = new Blob([payload], { type: 'application/json' })
        if (!navigator.sendBeacon(url, body)) {
            void fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: payload, keepalive: true }).catch(() => {})
        }
    }, [base, clearHold])

    const transmit = useCallback(async (combo: Combo) => {
        const current = session.current
        if (!current) return
        const sequence = ++current.sequence
        try {
            await post(`${base}/drive/command`, { session: current.session, combo, sequence })
        } catch (error) {
            if (session.current !== current) return
            close(false)
            setMessage(error instanceof Error ? error.message : 'Connessione interrotta.')
        }
    }, [base, close])

    const release = useCallback(() => {
        const moving = currentCombo.current !== 'stop'
        clearHold()
        if (moving) void transmit('stop')
    }, [clearHold, transmit])

    useEffect(() => {
        const leave = () => close()
        const hidden = () => { if (document.hidden) leave() }
        window.addEventListener('blur', leave)
        window.addEventListener('pagehide', leave)
        document.addEventListener('visibilitychange', hidden)
        return () => {
            close(false)
            window.removeEventListener('blur', leave)
            window.removeEventListener('pagehide', leave)
            document.removeEventListener('visibilitychange', hidden)
        }
    }, [close])

    useEffect(() => {
        if (!connected || fault) close(false)
    }, [close, connected, fault])

    async function open() {
        setOpening(true)
        setMessage('')
        const generation = ++lifetime.current
        try {
            const result = await post<{ session: string; cleaning_mode?: number | null }>(
                `${base}/drive/session`, { cleaning_mode: getGen3CleaningMode() },
            )
            if (lifetime.current !== generation) {
                void post(`${base}/drive/stop`, { session: result.session }).catch(() => {})
                return
            }
            session.current = { session: result.session, sequence: 0 }
            setReady(true)
            const profile = result.cleaning_mode === CleaningMode.ECO ? 'Eco'
                : result.cleaning_mode === CleaningMode.NORMAL ? 'Turbo' : undefined
            setMessage(profile ? `Guida in ${profile}. Trascina e rilascia per fermarti.`
                : 'Profilo da verificare. Trascina e rilascia per fermarti.')
        } catch (error) {
            if (lifetime.current === generation) setMessage(error instanceof Error ? error.message : 'Connessione non riuscita.')
        } finally {
            if (lifetime.current === generation) setOpening(false)
        }
    }

    function aim(combo: Combo, x: number, y: number) {
        if (knob.current) {
            knob.current.dataset.held = 'true'
            knob.current.style.transform = `translate3d(${x}px, ${y}px, 0)`
        }
        if (combo === currentCombo.current) return
        currentCombo.current = combo
        clearInterval(timer.current)
        void transmit(combo)
        if (combo !== 'stop') {
            timer.current = setInterval(() => {
                if (currentCombo.current !== 'stop') void transmit(currentCombo.current)
            }, 200)
        }
    }

    function move(event: PointerEvent<HTMLButtonElement>) {
        if (pointer.current !== event.pointerId || !session.current) return
        const bounds = event.currentTarget.getBoundingClientRect()
        const x = event.clientX - bounds.left - bounds.width / 2
        const y = event.clientY - bounds.top - bounds.height / 2
        const radius = bounds.width * .32
        const distance = Math.hypot(x, y)
        if (distance < radius * .24) {
            aim('stop', 0, 0)
            return
        }
        const horizontal = Math.abs(x)
        const vertical = Math.abs(y)
        const right = x > 0
        let combo: Combo
        if (horizontal > vertical * 1.25) combo = right ? 'pivot-right' : 'pivot-left'
        else if (y > 0) combo = 'back'
        else if (horizontal > vertical * .42) combo = right ? 'arc-right' : 'arc-left'
        else combo = 'forward'
        const scale = Math.min(1, radius / distance)
        aim(combo, x * scale, y * scale)
    }

    function endPointer(event: PointerEvent<HTMLButtonElement>) {
        if (pointer.current === event.pointerId) release()
    }

    const status = fault || message || (ready ? 'Trascina e rilascia per fermarti.' : !connected ? 'Il D3 è offline.'
        : docked ? 'Sposta il D3 dalla base.' : canDrive ? 'Apri la guida per usare il joystick.' : 'Attendi che il D3 sia fermo.')

    return <main className={ui.page}>
        <h1>Guida manuale</h1>
        <section className={`${ui.card} ${styles.console}`} aria-label="Joystick">
            <p className={fault ? ui.fault : styles.status} role="status" data-active={ready && !fault}>{status}</p>
            <CleaningProfile disabled={opening || ready} />
            <button type="button" disabled={!ready || !!fault} className={styles.pad}
                aria-label="Joystick. Tieni premuto e trascina, oppure usa i tasti freccia."
                onPointerDown={event => {
                    if (!session.current || pointer.current !== null || key.current !== null || event.button !== 0) return
                    event.preventDefault()
                    event.currentTarget.setPointerCapture(event.pointerId)
                    pointer.current = event.pointerId
                    move(event)
                }} onPointerMove={move}
                onPointerUp={endPointer} onPointerCancel={endPointer} onLostPointerCapture={endPointer}
                onKeyDown={event => {
                    const combo = arrow[event.key]
                    if (!combo || !session.current || pointer.current !== null) return
                    event.preventDefault()
                    if (key.current !== null) return
                    key.current = event.key
                    aim(combo, combo === 'pivot-left' ? -42 : combo === 'pivot-right' ? 42 : 0,
                        combo === 'forward' ? -42 : combo === 'back' ? 42 : 0)
                }} onKeyUp={event => { if (key.current === event.key) release() }} onBlur={release}>
                <span className={styles.up} aria-hidden="true"><IoChevronUp /></span>
                <span className={styles.left} aria-hidden="true"><IoChevronBack /></span>
                <span className={styles.right} aria-hidden="true"><IoChevronForward /></span>
                <span className={styles.down} aria-hidden="true"><IoChevronDown /></span>
                <span className={styles.knob} ref={knob} aria-hidden="true" />
            </button>
            {ready
                ? <button className={`${ui.button} ${ui.danger}`} onClick={() => close()}><IoStop aria-hidden="true" /> Arresta guida</button>
                : <button className={`${ui.button} ${ui.primary}`} disabled={!canDrive || opening} onClick={() => void open()}><IoLockOpenOutline aria-hidden="true" /> {opening ? 'Connessione…' : 'Apri guida'}</button>}
        </section>
        <p className={ui.muted}>Eco riduce la potenza di pulizia. La velocità delle ruote è gestita dal D3.</p>
    </main>
}
