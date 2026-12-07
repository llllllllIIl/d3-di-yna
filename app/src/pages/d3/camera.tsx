import { useState, type FormEvent } from 'react'
import { IoVideocamOutline } from 'react-icons/io5'
import styles from './d3.module.scss'

function localCameraUrl(value: string) {
    try {
        const url = new URL(value)
        const octets = url.hostname.split('.').map(Number)
        const [first, second] = octets
        const privateAddress = octets.length === 4 && octets.every(n => Number.isInteger(n) && n >= 0 && n <= 255)
            && (first === 10 || (first === 172 && second >= 16 && second <= 31) || (first === 192 && second === 168))
        if (privateAddress && ['http:', 'https:'].includes(url.protocol) && !url.username && !url.password) return url.href
    } catch { /* The form will show the expected address format. */ }
    return undefined
}

export default function Camera() {
    const [address, setAddress] = useState('')
    const [stream, setStream] = useState<string>()
    const [notice, setNotice] = useState('')

    function open(event: FormEvent<HTMLFormElement>) {
        event.preventDefault()
        const url = localCameraUrl(address.trim())
        setStream(url)
        setNotice(url ? '' : 'Inserisci l’indirizzo HTTP o HTTPS con l’IP locale della tua videocamera.')
    }

    return <main className={styles.page}>
        <h1>Videocamera</h1>
        <p className={styles.muted}>Il D3 usa un laser per la mappa. Qui puoi aprire il video MJPEG di una videocamera separata sulla Wi-Fi di casa.</p>
        <form className={styles.card} onSubmit={open}>
            <label className={styles.field}>Indirizzo del flusso MJPEG
                <input type="url" required autoComplete="off" placeholder="http://192.168.1.20/video"
                    value={address} onChange={event => setAddress(event.currentTarget.value)} />
            </label>
            <button type="submit" className={`${styles.button} ${styles.primary}`}><IoVideocamOutline aria-hidden="true" /> Apri video</button>
            {stream && <>
                <img className={styles.video} src={stream} alt="Flusso della videocamera" referrerPolicy="no-referrer"
                    onError={() => setNotice('Non riesco ad aprire il flusso. Verifica l’indirizzo e la connessione alla Wi-Fi di casa.')} />
                <button type="button" className={styles.button} onClick={() => { setStream(undefined); setNotice('') }}>Chiudi video</button>
            </>}
            {notice && <p className={styles.muted} role="status">{notice}</p>}
        </form>
    </main>
}
