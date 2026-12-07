import { useCallback, useEffect, useRef, useState } from 'react'
import { IoBatteryChargingOutline, IoCalendarOutline, IoChevronForward, IoColorPaletteOutline, IoEllipsisHorizontal, IoFlashOutline, IoGameControllerOutline, IoHomeOutline, IoMapOutline, IoPause, IoPlay, IoScanOutline, IoSettingsOutline, IoStatsChartOutline, IoStop, IoVideocamOutline, IoVolumeHighOutline } from 'react-icons/io5'
import { Link, Navigate, NavLink, Route, Routes, useLocation } from 'react-router'
import { BASE_PATH } from '../../http'
import AppLoadingIndicator from '../../components/appLoadingIndicator/appLoadingIndicator'
import { RequireRobot } from '../../components/require/requireRobot'
import { useApp } from '../../context/useApp'
import { RobotType } from '../../types'
import { RobotApiResult } from '../../types/neato/gen3/api'
import { CleaningCategory, CleaningNavigationMode, RobotAction, RobotError, RobotState, type GetRobotStateResponse } from '../../types/neato/gen3/state'
import { getGen3CleaningMode } from '../../utils/modes'
import { ACCENT_STORAGE_KEY, setAccent } from '../../theme'
import Control from '../control/control'
import Home from '../home/home'
import Map from '../map/map'
import SavedGen3Map from '../map/savedGen3Map'
import Runs from '../runs/runs'
import Schedule from '../schedule/schedule'
import Settings from '../settings/settings'
import Audio from './audio'
import Camera from './camera'
import CleaningProfile from './cleaningProfile'
import Customize from './customize'
import { DEFAULT_D3_NAME, getD3Name, saveD3Name } from './preferences'
import { post, request, robotPath, type AudioLibrary } from './d3Api'
import styles from './d3.module.scss'

const tabs = [
    { to: '/', label: 'Casa', Icon: IoHomeOutline },
    { to: '/map', label: 'Mappa', Icon: IoMapOutline },
    { to: '/control', label: 'Guida', Icon: IoGameControllerOutline },
    { to: '/audio', label: 'Audio', Icon: IoVolumeHighOutline },
    { to: '/more', label: 'Altro', Icon: IoEllipsisHorizontal },
]
const more = [
    { to: '/personalizza', label: 'Personalizza', Icon: IoColorPaletteOutline },
    { to: '/runs', label: 'Cronologia', Icon: IoStatsChartOutline },
    { to: '/schedule', label: 'Programmazione', Icon: IoCalendarOutline },
    { to: '/settings', label: 'Impostazioni', Icon: IoSettingsOutline },
    { to: '/advanced', label: 'Pulizia avanzata', Icon: IoHomeOutline },
    { to: '/camera', label: 'Videocamera', Icon: IoVideocamOutline },
]
const brushHint = 'Spegni il D3 e controlla che il rullo centrale e le sue estremità siano liberi.'

function stateLabel(connected: boolean, state?: GetRobotStateResponse) {
    if (!connected) return 'Non connesso'
    if (!state) return 'Lettura dello stato…'
    if (state.error === RobotError.DUSTBIN_MISSING) return 'Contenitore mancante'
    if (state.error === RobotError.BRUSH_OVERLOAD) return 'Sovraccarico spazzola'
    if (state.error) return 'Controlla il robot'
    if (state.state === RobotState.PAUSED) return 'In pausa'
    if (state.action === RobotAction.EXPLORING_MAP) return 'Sta scansionando la stanza'
    if (state.action === RobotAction.CREATING_UPLOADING_MAP) return 'Salvataggio mappa…'
    if (state.action === RobotAction.DOCKING) return 'Verso la base'
    if (state.action === RobotAction.MANUAL_CLEANING) return 'Guida manuale'
    if (state.state === RobotState.BUSY) return 'In funzione'
    if (state.details.isCharging) return 'In carica'
    if (state.details.isDocked) return 'Sulla base'
    return 'Pronto'
}

export default function D3App({ serial, connected }: { serial: string; connected: boolean }) {
    const { robot, robots, selectRobot } = useApp()
    const { pathname, search } = useLocation()
    const viewport = useRef<HTMLDivElement>(null)
    const version = useRef(0)
    const [state, setState] = useState<GetRobotStateResponse>()
    const [library, setLibrary] = useState<AudioLibrary>()
    const [busy, setBusy] = useState(false)
    const [notice, setNotice] = useState('')
    const [mapVersion, setMapVersion] = useState(0)
    const [playbackStopping, setPlaybackStopping] = useState(false)
    const [playbackNotice, setPlaybackNotice] = useState('')
    const [name, setName] = useState(getD3Name)
    const base = robotPath(serial)
    const refresh = useCallback(async () => {
        const latest = ++version.current
        const status = connected
            ? post<GetRobotStateResponse>(`${base}/command`, { cmd: 'getRobotState' }).catch(() => undefined)
            : Promise.resolve(undefined)
        const audio = request<AudioLibrary>(`${base}/audio`).catch(() => undefined)
        await Promise.all([
            status.then(reply => {
                if (version.current === latest) setState(reply?.result === RobotApiResult.OK ? reply : undefined)
            }),
            audio.then(reply => {
                if (version.current === latest) setLibrary(reply)
            }),
        ])
    }, [base, connected])

    useEffect(() => {
        let mounted = true
        let timer: ReturnType<typeof setTimeout>
        async function poll() {
            await refresh()
            if (mounted) timer = setTimeout(poll, 1800)
        }
        void poll()
        return () => { mounted = false; version.current += 1; clearTimeout(timer) }
    }, [refresh])

    useEffect(() => {
        const root = document.documentElement
        const oldLang = root.lang
        const oldTitle = document.title
        const shortcutTitle = document.querySelector<HTMLMetaElement>('meta[name="apple-mobile-web-app-title"]')
        const oldShortcutTitle = shortcutTitle?.content
        root.lang = 'it'
        if (shortcutTitle) shortcutTitle.content = DEFAULT_D3_NAME
        const links = [
            ['manifest', 'manifest-d3.webmanifest?v=yna'],
            ['icon', 'favicon-d3.svg'],
            ['apple-touch-icon', 'icons/apple-touch-icon-d3.png'],
        ].map(([rel, file]) => {
            const element = document.querySelector<HTMLLinkElement>(`link[rel="${rel}"]`)
            const oldHref = element?.getAttribute('href')
            if (element) element.href = `${BASE_PATH}/${file}`
            return { element, oldHref }
        })
        try {
            if (!localStorage.getItem(ACCENT_STORAGE_KEY)) setAccent('gold')
        } catch { /* The default remains usable when storage is disabled. */ }
        return () => {
            root.lang = oldLang
            document.title = oldTitle
            if (shortcutTitle && oldShortcutTitle !== undefined) shortcutTitle.content = oldShortcutTitle
            for (const { element, oldHref } of links) {
                if (element && oldHref) element.href = oldHref
            }
        }
    }, [])

    useEffect(() => { document.title = name }, [name])
    useEffect(() => { viewport.current?.scrollTo(0, 0) }, [pathname, search])

    const available = connected ? state?.availableCommands : undefined
    const error = connected ? state?.error : undefined
    const driveFault = error ? `${stateLabel(connected, state)}.${error === RobotError.BRUSH_OVERLOAD ? ` ${brushHint}` : ''}` : undefined
    const rave = library?.rave?.job
    const raveActive = rave?.active === true
    const raveMoving = raveActive && rave.move
    const sound = library?.original_speaker.job
    const soundPlaying = sound?.state === 'playing'
    const stopPending = playbackStopping || (raveActive ? rave.message === 'Arresto in corso…' : sound?.phase === 'stopping')
    const canExplore = !!(connected && state?.details.isDocked && state.state === RobotState.IDLE && !state.error)
    const canDrive = !!(connected && state?.state === RobotState.IDLE && !state.error && !state.details.isDocked && !state.details.isCharging)
    const exploring = state?.action === RobotAction.EXPLORING_MAP || state?.action === RobotAction.CREATING_UPLOADING_MAP
    const charge = connected ? state?.details.charge : undefined
    const RobotLabel = state?.meta?.modelName?.match(/BotVac(D[3-7])/i)?.[1] ?? 'D3'

    useEffect(() => {
        if (!raveActive && !soundPlaying && playbackNotice) setPlaybackNotice('')
    }, [raveActive, soundPlaying, playbackNotice])

    async function command(cmd: string) {
        if (busy || !connected || raveMoving) return
        setBusy(true)
        setNotice('')
        try {
            const result = await post<{ result: string }>(`${base}/command`, cmd === 'startCleaning' ? {
                cmd, params: { category: CleaningCategory.HOUSE, mode: getGen3CleaningMode(), navigationMode: CleaningNavigationMode.NORMAL },
            } : { cmd })
            if (result.result !== 'ok') throw new Error('Il D3 non ha accettato il comando.')
            if (cmd === 'startPersistentMapExploration') setNotice('Scansione avviata. La pianta si salva dopo il ritorno alla base.')
        } catch (error) {
            setNotice(error instanceof Error ? error.message : 'Comando non riuscito.')
        } finally {
            await refresh()
            setBusy(false)
        }
    }

    async function stopPlayback() {
        if (stopPending || (!raveActive && !soundPlaying)) return
        setPlaybackStopping(true)
        setPlaybackNotice('')
        try {
            await post(`${base}/${raveActive ? 'rave' : 'audio'}/stop`)
            await refresh()
        } catch (error) {
            setPlaybackNotice(error instanceof Error ? error.message : 'Arresto non confermato.')
        } finally {
            setPlaybackStopping(false)
        }
    }

    const mainAction = available?.pause ? 'pauseCleaning' : available?.resume ? 'resumeCleaning' : 'startCleaning'
    const mapScan = <>
        <button className={`${styles.button} ${styles.primary}`} disabled={busy || raveMoving || !canExplore} onClick={() => void command('startPersistentMapExploration')}>
            <IoScanOutline aria-hidden="true" /> Scansiona stanza
        </button>
        {exploring
            ? <p className={styles.muted}>La pianta viene salvata al termine della scansione.</p>
            : !canExplore && connected && <p className={styles.muted}>Per iniziare la scansione, metti il D3 sulla base e attendi che sia fermo.</p>}
    </>

    return <div className={styles.app} lang="it">
        <div className={styles.loading}><AppLoadingIndicator label="Caricamento…" /></div>
        <header className={styles.top}>
            <div className={styles.identity}>
                <img src={`${BASE_PATH}/favicon-d3.svg`} alt="" />
                <div><strong>{name}</strong><span><i className={connected ? styles.online : ''} />{connected ? 'Connesso' : 'Offline'} · Neato {RobotLabel}</span></div>
            </div>
            <span className={styles.battery} aria-label={charge === undefined ? 'Batteria non disponibile' : `Batteria ${charge}%`}>
                {state?.details.isCharging ? <IoBatteryChargingOutline aria-hidden="true" /> : <span className={styles.batteryGauge} aria-hidden="true">
                    <i style={{ width: `${charge ?? 0}%` }} />
                </span>}{charge === undefined ? '—' : `${charge}%`}
            </span>
        </header>
        <div className={styles.viewport} ref={viewport}>
            <Routes>
                <Route index element={<main className={styles.page}>
                    <section className={styles.hero} aria-label="Stato del robot">
                        <div className={styles.heroCopy}><h1>Pulizia</h1><p role="status" className={styles.robotState}
                            data-tone={error ? 'error' : connected ? 'online' : 'offline'}>{stateLabel(connected, state)}</p></div>
                        <div className={styles.heroArt} aria-hidden="true"><img src={`${BASE_PATH}/d3-robot.webp`} alt=""
                            onError={event => { if (!event.currentTarget.src.endsWith('/icons/icon-robot-512.png')) event.currentTarget.src = `${BASE_PATH}/icons/icon-robot-512.png` }} /></div>
                    </section>
                    {error === RobotError.DUSTBIN_MISSING && <p className={styles.fault}>Rimetti il contenitore della polvere per avviare la pulizia.</p>}
                    {error === RobotError.BRUSH_OVERLOAD && <p className={styles.fault}>{brushHint}</p>}
                    <div className={styles.actions}>
                        <button className={`${styles.button} ${styles.primary} ${styles.mainAction}`} disabled={raveMoving || busy || !(available?.start || available?.pause || available?.resume)} onClick={() => void command(mainAction)}>
                            {available?.pause ? <IoPause aria-hidden="true" /> : <IoPlay aria-hidden="true" />}{available?.pause ? 'Metti in pausa' : available?.resume ? 'Riprendi pulizia' : 'Avvia pulizia'}
                        </button>
                        {(available?.stop || available?.goToBase) && <div className={styles.secondaryActions}>
                            {available.stop && <button className={`${styles.button} ${styles.quiet} ${styles.danger}`} disabled={raveMoving || busy}
                                onClick={() => void command('stopCleaning')}><IoStop aria-hidden="true" /> Ferma</button>}
                            {available.goToBase && <button className={`${styles.button} ${styles.quiet}`} disabled={raveMoving || busy}
                                onClick={() => void command('sendToBase')}><IoHomeOutline aria-hidden="true" /> Torna alla base</button>}
                        </div>}
                        <CleaningProfile compact disabled={busy || raveMoving || !!(available && !available.start)} />
                    </div>
                    <Link to="/audio?tab=rave" className={styles.shortcut}>
                        <span className={styles.shortcutIcon}><IoFlashOutline aria-hidden="true" /></span>
                        <span><strong>Rave</strong><small>{raveActive ? 'In corso' : 'Musica e movimento'}</small></span>
                        <IoChevronForward aria-hidden="true" />
                    </Link>
                </main>} />
                <Route path="map" element={<main className={styles.page}>
                    <h1>Mappa</h1>
                    <SavedGen3Map serial={serial} version={mapVersion} scanning={exploring} />
                    <div className={styles.stack}>{mapScan}{exploring && available?.stop && <button className={`${styles.button} ${styles.danger}`} disabled={busy} onClick={() => void command('stopCleaning')}>Ferma scansione</button>}</div>
                    <div className={styles.split}>
                        <button className={styles.button} onClick={() => setMapVersion(v => v + 1)}>Aggiorna</button>
                        {connected && <Link className={styles.button} to="/map/manage">Gestisci</Link>}
                    </div>
                </main>} />
                <Route path="map/manage" element={connected ? <RequireRobot><Map /></RequireRobot> : <Navigate to="/map" replace />} />
                <Route path="control" element={<Control serial={serial} canDrive={canDrive && !raveMoving} connected={connected}
                    docked={!!state?.details.isDocked || !!state?.details.isCharging} fault={driveFault} />} />
                <Route path="audio" element={<Audio serial={serial} connected={connected} canRave={canDrive} library={library} refresh={refresh} />} />
                <Route path="more" element={<main className={styles.page}>
                    <h1>Altro</h1>
                    <div className={styles.links}>
                        {more.map(({ to, label, Icon }) =>
                            <Link to={to} key={to}><Icon aria-hidden="true" /><span>{label}</span><IoChevronForward aria-hidden="true" /></Link>)}
                    </div>
                    {Object.entries(robots ?? {}).filter(([id, info]) => id !== serial && info.connected).map(([id, info]) =>
                        <button key={id} className={styles.button} onClick={() => selectRobot(id)}>{info.name}</button>)}
                </main>} />
                <Route path="runs" element={robot?.type === RobotType.NeatoGen3 && connected ? <Runs /> : <OfflineMore />} />
                <Route path="schedule" element={robot?.type === RobotType.NeatoGen3 && connected ? <Schedule /> : <OfflineMore />} />
                <Route path="settings" element={robot?.type === RobotType.NeatoGen3 && connected ? <Settings /> : <OfflineMore />} />
                <Route path="personalizza" element={<Customize name={name} onSave={value => {
                    const saved = saveD3Name(value)
                    setName(saved)
                    return saved
                }} />} />
                <Route path="advanced" element={robot?.type === RobotType.NeatoGen3 && connected ? <Home /> : <OfflineMore />} />
                <Route path="camera" element={<Camera />} />
                <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
            {notice && <p className={styles.notice} role="status">{notice}</p>}
        </div>
        {(raveActive || soundPlaying) && <div className={styles.activity}>
            <IoVolumeHighOutline className={styles.activityIcon} aria-hidden="true" />
            <div className={styles.activityText}>
                <strong>{raveActive ? rave.move ? 'Rave' : 'Solo brano' : 'Audio sul D3'}</strong>
                <span role="status">{playbackNotice || (raveActive ? rave.message : sound?.message)}</span>
                {raveActive && rave.part > 0 && <progress aria-label="Parte del brano" value={rave.part} max={rave.total} />}
            </div>
            <button type="button" className={`${styles.button} ${styles.danger}`} disabled={stopPending} onClick={() => void stopPlayback()}>
                <IoStop aria-hidden="true" /> {raveActive ? rave.move ? 'Ferma rave' : 'Ferma brano' : 'Ferma audio'}
            </button>
        </div>}
        <nav className={styles.nav} aria-label="Navigazione">
            {tabs.map(({ to, label, Icon }) => <NavLink key={to} to={to} end={to === '/'}
                className={({ isActive }) => isActive || (to === '/more' && more.some(item => item.to === pathname)) ? styles.active : ''}>
                <span className={styles.tabIcon}><Icon aria-hidden="true" /></span><span>{label}</span>
            </NavLink>)}
        </nav>
    </div>
}

function OfflineMore() {
    return <main className={styles.page}><p role="status">Collega il D3 per aprire questa sezione.</p><Link className={styles.button} to="/more">Torna ad Altro</Link></main>
}
