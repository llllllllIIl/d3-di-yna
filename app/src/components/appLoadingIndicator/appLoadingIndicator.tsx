import { useApp } from '../../context/useApp'
import styles from './appLoadingIndicator.module.scss'

export default function AppLoadingIndicator({ label }: { label?: string } = {}) {
    const { loadingState } = useApp()

    if (!loadingState?.isLoading) return null
    const message = label ?? loadingState.message

    return (
        <div className={styles.toast} role="status">
            <div className={styles.ring} />
            {message && <span className={styles.message}>{message}</span>}
        </div>
    )
}
