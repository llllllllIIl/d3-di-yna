import { useState } from 'react'
import { IoCheckmark, IoChevronBack } from 'react-icons/io5'
import { Link } from 'react-router'
import { ACCENTS, THEME_MODES, useTheme } from '../../theme'
import { DEFAULT_D3_NAME } from './preferences'
import styles from './d3.module.scss'

const themeLabels = { dark: 'Scuro', soft: 'Morbido', light: 'Chiaro' }

export default function Customize({ name, onSave }: { name: string; onSave: (name: string) => string }) {
    const { theme, setTheme, accent, setAccent } = useTheme()
    const [draft, setDraft] = useState(name)
    const [notice, setNotice] = useState('')

    return <main className={styles.page}>
        <Link className={styles.backLink} to="/more"><IoChevronBack aria-hidden="true" /> Altro</Link>
        <h1>Personalizza</h1>
        <form className={styles.card} onSubmit={event => {
            event.preventDefault()
            setDraft(onSave(draft))
            setNotice('Nome salvato.')
        }}>
            <label className={styles.field}>Nome nell’app
                <input value={draft} maxLength={28} autoComplete="off" placeholder={DEFAULT_D3_NAME}
                    onChange={event => { setDraft(event.currentTarget.value); setNotice('') }} />
            </label>
            <button type="submit" className={`${styles.button} ${styles.primary}`} disabled={draft === name}>
                <IoCheckmark aria-hidden="true" /> Salva nome
            </button>
            {notice && <p className={styles.muted} role="status">{notice}</p>}
        </form>
        <section className={styles.card}>
            <h2>Colore</h2>
            <div className={styles.swatches} role="group" aria-label="Colore">
                {ACCENTS.map(option => <button key={option.id} type="button" aria-pressed={accent === option.id}
                    onClick={() => setAccent(option.id)}>
                    <span className={styles.swatch} style={{ backgroundColor: option.preview }} aria-hidden="true" />{option.label}
                </button>)}
            </div>
        </section>
        <section className={styles.card}>
            <h2>Aspetto</h2>
            <div className={styles.segments} role="group" aria-label="Aspetto">
                {THEME_MODES.map(mode => <button key={mode} type="button" aria-pressed={theme === mode}
                    onClick={() => setTheme(mode)}>{themeLabels[mode]}</button>)}
            </div>
        </section>
    </main>
}
