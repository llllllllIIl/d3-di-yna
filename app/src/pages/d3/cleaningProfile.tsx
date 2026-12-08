import { useId, useState } from 'react'
import { IoFlashOutline, IoLeafOutline } from 'react-icons/io5'
import { CleaningMode } from '../../types/neato/gen3/state'
import { getGen3CleaningMode, setGen3CleaningMode } from '../../utils/modes'
import styles from './d3.module.scss'

const profiles = [
    { mode: CleaningMode.ECO, label: 'Eco', Icon: IoLeafOutline },
    { mode: CleaningMode.NORMAL, label: 'Turbo', Icon: IoFlashOutline },
]

export default function CleaningProfile({ disabled }: { disabled?: boolean }) {
    const group = useId()
    const [mode, setMode] = useState(getGen3CleaningMode)
    return <fieldset className={styles.profile} disabled={disabled}>
        <legend>Profilo di aspirazione</legend>
        <div className={styles.profileOptions}>
            {profiles.map(({ mode: value, label, Icon }) => <label key={value}>
                <input type="radio" name={group} value={value} checked={mode === value} onChange={() => {
                    setGen3CleaningMode(value)
                    setMode(value)
                }} />
                <span><Icon aria-hidden="true" />{label}</span>
            </label>)}
        </div>
    </fieldset>
}
