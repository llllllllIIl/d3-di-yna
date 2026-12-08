import { useState } from 'react'
import { IoChatbubbleEllipsesOutline, IoFlashOutline, IoMusicalNotesOutline, IoPlay, IoVolumeHighOutline } from 'react-icons/io5'
import { useSearchParams } from 'react-router'
import { getGen3CleaningMode } from '../../utils/modes'
import { post, request, robotPath, type AudioLibrary } from './d3Api'
import CleaningProfile from './cleaningProfile'
import { getD3Volume, saveD3Volume } from './preferences'
import styles from './d3.module.scss'

const sections = [
    { id: 'brani', label: 'Brani', Icon: IoMusicalNotesOutline },
    { id: 'voce', label: 'Voce', Icon: IoChatbubbleEllipsesOutline },
    { id: 'rave', label: 'Rave', Icon: IoFlashOutline },
] as const

function durationLabel(seconds: number) {
    const time = Math.round(seconds)
    return `${Math.floor(time / 60)}:${String(time % 60).padStart(2, '0')}`
}

export default function Audio({ serial, connected, canRave, library, refresh }: {
    serial: string; connected: boolean; canRave: boolean; library?: AudioLibrary; refresh: () => Promise<void>
}) {
    const base = robotPath(serial)
    const [params, setParams] = useSearchParams()
    const section = sections.find(item => item.id === params.get('tab'))?.id ?? 'brani'
    const [selection, setSelection] = useState('')
    const [phrase, setPhrase] = useState('')
    const [volume, setVolume] = useState(getD3Volume)
    const [busy, setBusy] = useState(false)
    const [notice, setNotice] = useState('')
    const speaker = library?.original_speaker
    const job = speaker?.job
    const playing = job?.state === 'playing'
    const rave = library?.rave
    const raveActive = rave?.job?.active === true
    const clip = library?.items.find(item => item.id === selection) ?? library?.items[0]
    const canPlay = !playing && speaker?.available && !raveActive && !busy

    async function run(task: () => Promise<unknown>) {
        setBusy(true)
        setNotice('')
        try {
            await task()
        } catch (error) {
            setNotice(error instanceof Error ? error.message : 'Il comando audio non è riuscito.')
        } finally {
            await refresh()
            setBusy(false)
        }
    }

    return <main className={styles.page}>
        <h1>Audio</h1>
        <div className={styles.segments} role="group" aria-label="Sezione audio">
            {sections.map(({ id, label, Icon }) => <button key={id} type="button" aria-pressed={section === id}
                onClick={() => setParams(id === 'brani' ? {} : { tab: id }, { replace: true })}>
                <Icon aria-hidden="true" />{label}
            </button>)}
        </div>
        <label className={styles.volume}>
            <IoVolumeHighOutline aria-hidden="true" /><span>Volume</span>
            <input type="range" min="0" max="100" step="5" value={volume} disabled={busy || playing || raveActive}
                aria-label="Volume del D3" onChange={event => {
                    const value = event.currentTarget.valueAsNumber
                    setVolume(value)
                    saveD3Volume(value)
                }} />
            <output>{volume}%</output>
        </label>
        {section === 'brani' && <section className={styles.card} aria-labelledby="d3-audio">
            <div className={styles.track}>
                <span className={styles.mediaIcon}><IoMusicalNotesOutline aria-hidden="true" /></span>
                <div>
                    <h2 id="d3-audio">{clip ? clip.name.replace(/\.(wav|mp3)$/i, '') : 'Brani sul D3'}</h2>
                    <p className={styles.muted}>{clip ? `${durationLabel(clip.duration)} · Altoparlante del D3` : 'Nessun audio breve caricato.'}</p>
                </div>
            </div>
            {clip && library && library.items.length > 1 && <label className={styles.field}>Traccia
                <select value={clip.id} onChange={event => setSelection(event.currentTarget.value)}>
                    {library.items.map(item => <option key={item.id} value={item.id}>{item.name.replace(/\.(wav|mp3)$/i, '')}</option>)}
                </select>
            </label>}
            <button type="button" className={`${styles.button} ${styles.primary}`} disabled={!canPlay || !clip}
                onClick={() => { if (clip) void run(() => post(`${base}/audio/${clip.id}/play`, { volume })) }}>
                <IoPlay aria-hidden="true" /> Riproduci audio
            </button>
            <details className={styles.upload}>
                <summary>Carica audio</summary>
                <label className={styles.field}>WAV o MP3 · fino a 30 secondi
                    <input type="file" accept=".wav,.mp3,audio/wav,audio/mpeg" disabled={busy} onChange={event => {
                        const file = event.currentTarget.files?.[0]
                        event.currentTarget.value = ''
                        if (file) void run(() => request(`${base}/audio`, {
                            method: 'POST', body: file,
                            headers: { 'Content-Type': file.type || 'application/octet-stream', 'X-Audio-Name': encodeURIComponent(file.name) },
                        }))
                    }} />
                </label>
            </details>
        </section>}
        {section === 'voce' && <section className={styles.card} aria-labelledby="d3-speech">
            <h2 id="d3-speech">Fai parlare il D3</h2>
            <label className={styles.field}>Testo in italiano
                <textarea value={phrase} maxLength={140} rows={2} placeholder="Ciao, sono il Neato D3"
                    onChange={event => setPhrase(event.currentTarget.value)} />
            </label>
            <button type="button" className={`${styles.button} ${styles.primary}`} disabled={!canPlay || !phrase.trim() || !library?.speech?.available}
                onClick={() => void run(() => post(`${base}/audio/speak`, { text: phrase, volume }))}><IoVolumeHighOutline aria-hidden="true" /> Pronuncia</button>
            {library?.speech && !library.speech.available && <p className={styles.muted}>{library.speech.reason}</p>}
        </section>}
        {section === 'rave' && <section className={`${styles.card} ${styles.raveCard}`} aria-labelledby="d3-rave">
            <div className={styles.track}>
                <span className={styles.mediaIcon}><IoFlashOutline aria-hidden="true" /></span>
                <div>
                    <h2 id="d3-rave">{rave?.title || 'Rave'}</h2>
                    <p className={styles.muted}>{rave?.duration ? durationLabel(rave.duration) : 'Brano in preparazione.'}</p>
                </div>
            </div>
            <CleaningProfile disabled={busy || raveActive} />
            <div className={styles.split}>
                <button type="button" className={`${styles.button} ${styles.primary}`} disabled={!canPlay || !canRave || !rave?.available || !library?.speech?.available}
                    onClick={() => void run(() => post(`${base}/rave/start`, { volume, move: true, cleaning_mode: getGen3CleaningMode() }))}><IoFlashOutline aria-hidden="true" /> Avvia rave</button>
                <button type="button" className={styles.button} disabled={!canPlay || !rave?.available}
                    onClick={() => void run(() => post(`${base}/rave/start`, { volume, move: false }))}><IoMusicalNotesOutline aria-hidden="true" /> Solo brano</button>
            </div>
            {!raveActive && rave?.job?.message
                ? <p className={styles.muted} role="status">{rave.job.message}</p>
                : connected && !canRave && !raveActive && <p className={styles.muted}>Per il rave con movimento, sposta il D3 dalla base e attendi che sia fermo.</p>}
        </section>}
        {speaker && !speaker.available && <p className={styles.muted}>{speaker.reason}</p>}
        {!raveActive && !playing && job?.message && section !== 'rave' && <p className={styles.muted} role="status">{job.message}</p>}
        {notice && <p className={styles.muted} role="status">{notice}</p>}
    </main>
}
