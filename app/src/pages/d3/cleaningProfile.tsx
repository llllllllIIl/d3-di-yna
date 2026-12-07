import { useState } from 'react'
import { CleaningMode } from '../../types/neato/gen3/state'
import { getGen3CleaningMode, setGen3CleaningMode } from '../../utils/modes'
import styles from './d3.module.scss'

export default function CleaningProfile({ disabled, compact = false }: { disabled?: boolean; compact?: boolean }) {
    const [mode, setMode] = useState(getGen3CleaningMode)
    return <label className={compact ? `${styles.field} ${styles.inlineField}` : styles.field}>
        Profilo di aspirazione
        <select value={mode} disabled={disabled} onChange={event => {
            const selected = event.currentTarget.value === String(CleaningMode.NORMAL)
                ? CleaningMode.NORMAL : CleaningMode.ECO
            setGen3CleaningMode(selected)
            setMode(selected)
        }}>
            <option value={CleaningMode.ECO}>{compact ? 'Eco' : 'Eco · meno potenza'}</option>
            <option value={CleaningMode.NORMAL}>{compact ? 'Turbo' : 'Turbo · più potenza'}</option>
        </select>
    </label>
}
