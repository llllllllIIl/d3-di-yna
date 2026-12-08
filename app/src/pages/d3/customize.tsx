import { useState } from 'react'
import { IoCheckmark, IoChevronBack } from 'react-icons/io5'
import { Link } from 'react-router'
import { ACCENTS, THEME_MODES, useTheme } from '../../theme'
import { DEFAULT_D3_NAME, shortcuts, type D3Appearance } from './preferences'
import styles from './d3.module.scss'

const themeLabels = { dark: 'Scuro', soft: 'Morbido', light: 'Chiaro' }

export default function Customize({ name, onSave, appearance, onChange }: {
    name: string
    onSave: (name: string) => string
    appearance: D3Appearance
    onChange: (appearance: D3Appearance) => void
}) {
    const { theme, setTheme, accent, setAccent } = useTheme()
    const [draft, setDraft] = useState(name)
    const [notice, setNotice] = useState('')

    return <main className={styles.page}>
        <div className={styles.pageHeading}>
            <Link className={styles.backLink} to="/more"><IoChevronBack aria-hidden="true" /> Altro</Link>
            <h1>Personalizza</h1>
        </div>
        <div className={styles.customizeGrid}>
            <section className={styles.card}>
                <h2>Tema</h2>
                <div className={styles.themeChoices} role="group" aria-label="Tema">
                    {THEME_MODES.map(mode => <button key={mode} type="button" aria-pressed={theme === mode}
                        onClick={() => setTheme(mode)}>
                        <span className={styles.themePreview} data-preview={mode} aria-hidden="true"><i /></span>
                        {themeLabels[mode]}
                    </button>)}
                </div>
                <h2>Colore</h2>
                <div className={styles.swatches} role="group" aria-label="Colore">
                    {ACCENTS.map(option => <button key={option.id} type="button" aria-pressed={accent === option.id}
                        onClick={() => setAccent(option.id)}>
                        <span className={styles.swatch} style={{ backgroundColor: option.preview }} aria-hidden="true">
                            {accent === option.id && <IoCheckmark />}
                        </span>
                        {option.label}
                    </button>)}
                </div>
            </section>
            <section className={styles.card}>
                <h2>Interfaccia</h2>
                <label className={styles.field}>Densità
                    <select value={appearance.density} onChange={event => onChange({
                        ...appearance, density: event.currentTarget.value === 'compact' ? 'compact' : 'comfortable',
                    })}>
                        <option value="comfortable">Comoda</option>
                        <option value="compact">Compatta</option>
                    </select>
                </label>
                <label className={styles.field}>Animazioni
                    <select value={appearance.motion} onChange={event => onChange({
                        ...appearance, motion: event.currentTarget.value === 'reduced' ? 'reduced' : 'auto',
                    })}>
                        <option value="auto">Come il dispositivo</option>
                        <option value="reduced">Ridotte</option>
                    </select>
                </label>
                <label className={styles.field}>Scorciatoia in Casa
                    <select value={appearance.shortcut} onChange={event => {
                        const selected = shortcuts.find(option => option.id === event.currentTarget.value)
                        if (selected) onChange({ ...appearance, shortcut: selected.id })
                    }}>
                        {shortcuts.map(option => <option key={option.id} value={option.id}>{option.label}</option>)}
                    </select>
                </label>
            </section>
            <form className={styles.card} onSubmit={event => {
                event.preventDefault()
                setDraft(onSave(draft))
                setNotice('Nome salvato.')
            }}>
                <label className={styles.field}>Nome nell’app
                    <input value={draft} maxLength={28} autoComplete="off" placeholder={DEFAULT_D3_NAME}
                        onChange={event => { setDraft(event.currentTarget.value); setNotice('') }} />
                </label>
                <button type="submit" className={styles.button} disabled={draft === name}>
                    <IoCheckmark aria-hidden="true" /> Salva nome
                </button>
                {notice && <p className={styles.muted} role="status">{notice}</p>}
            </form>
        </div>
    </main>
}
