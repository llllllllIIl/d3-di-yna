import { useEffect, useRef, useState } from 'react'
import { drawMap } from '../../components/map/drawingFunctions'
import type { VacuulaMapData } from '../../components/map/types'
import { calcFitZoomAndOffset, decodeRLE } from '../../components/map/utils'
import { Http } from '../../http'
import type { CleaningRun } from '../../types/neato/gen3/runs'
import styles from './savedGen3Map.module.scss'

export default function SavedGen3Map({ serial, version, scanning }: { serial: string; version: number; scanning: boolean }) {
    const [savedMap, setSavedMap] = useState<{ layout: VacuulaMapData; date?: string; archived: boolean }>()
    const [message, setMessage] = useState('Caricamento della mappa…')
    const canvasRef = useRef<HTMLCanvasElement>(null)
    const map = savedMap?.layout

    useEffect(() => {
        let current = true
        setMessage('Caricamento della mappa…')
        async function load() {
            try {
                const { data: maps } = await Http.getPersistentMaps(serial)
                if (!current) return
                const saved = maps.find(item => 'enabled' in item && item.enabled) ?? maps[0]
                let id = saved?.id
                let dateValue = saved && 'created_at' in saved && typeof saved.created_at === 'string' ? saved.created_at : id
                if (!saved) {
                    const { data: runs }: { data: CleaningRun[] } = await Http.getCleanings(serial)
                    const latest = runs.filter(item => item.persistent_map && item.run?.valid_as_persistent_map)
                        .sort((a, b) => Date.parse(b.run.start_at) - Date.parse(a.run.start_at))[0]
                    id = latest?.persistent_map
                    dateValue = latest?.run.end_at ?? id
                }
                if (!current) return
                if (!id) {
                    setSavedMap(undefined)
                    setMessage('Nessuna mappa è ancora salvata.')
                    return
                }
                const { data: layout } = await Http.getPersistentMap(serial, id)
                const timestamp = new Date(dateValue ?? id)
                const date = Number.isFinite(timestamp.getTime())
                    ? timestamp.toLocaleString('it-IT', { dateStyle: 'short', timeStyle: 'short' })
                    : undefined
                if (current) setSavedMap({ layout, date, archived: !saved })
            } catch {
                if (current) setMessage('La mappa non si è caricata. Aggiorna la pagina.')
            }
        }
        void load()
        return () => { current = false }
    }, [serial, version, scanning])

    useEffect(() => {
        const canvas = canvasRef.current
        const context = canvas?.getContext('2d')
        if (!canvas || !context || !map) return
        const cells = decodeRLE(map.rle)
        const fit = calcFitZoomAndOffset(cells, map, canvas.width, canvas.height, 0.1, 24)
        const zoom = Math.min(canvas.width / map.width, canvas.height / map.height)
        const offset = { x: (canvas.width - map.width * zoom) / 2, y: (canvas.height - map.height * zoom) / 2 }
        drawMap(context, canvas, cells, fit?.zoom ?? zoom, fit?.offset ?? offset, map)
    }, [map])

    return <section className={styles.card} aria-label="Pianta salvata">
        <header className={styles.meta}>
            <strong>{savedMap?.archived ? 'Pianta in cronologia' : 'Pianta salvata'}</strong>
            {savedMap?.date && <span>{savedMap.date}</span>}
        </header>
        {map
            ? <canvas ref={canvasRef} width={640} height={480} role="img" aria-label="Pianta salvata dal D3" />
            : <p role="status">{message}</p>}
    </section>
}
