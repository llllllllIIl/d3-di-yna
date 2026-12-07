import Navbar from "./components/navbar/navbar"
import Map from "./pages/map/map"
import styles from './app.module.scss'
import { Navigate, Routes, Route } from "react-router"
import Runs from "./pages/runs/runs"
import Topbar from "./components/topbar/topbar"
import Home from "./pages/home/home"
import AppLoadingIndicator from "./components/appLoadingIndicator/appLoadingIndicator"
import Schedule from "./pages/schedule/schedule"
import Settings from "./pages/settings/settings"
import { RequireRobot } from "./components/require/requireRobot"
import { RequireRobots } from "./components/require/requireRobots"
import { useApp } from './context/useApp'
import { RobotType } from './types'
import D3App from './pages/d3/d3'

function App() {
    const { robot, robots } = useApp()
    const gen3 = Object.entries(robots ?? {}).filter(([, info]) => info.type === RobotType.NeatoGen3)
    const selected = gen3.find(([serial]) => serial === robot?.serial)
        ?? gen3.find(([, info]) => info.connected) ?? gen3[0]
    if (selected && robot?.type !== RobotType.NeatoGen4) {
        const [serial, info] = selected
        return <D3App key={serial} serial={serial} connected={info.connected} />
    }
    return (
    <div className={styles.app}>
        <AppLoadingIndicator />
        <RequireRobots>
            <div className={styles.topbar}>
                <Topbar />
            </div>
            <div className={styles.content}>
                <RequireRobot>
                    <Routes>
                        <Route index element={<Home />} />
                        <Route path="runs" element={<Runs />} />
                        <Route path="map" element={<Map />} />
                        <Route path="schedule" element={<Schedule />} />
                        <Route path="settings" element={<Settings />} />
                        <Route path="demo" element={<Navigate to="/" replace />} />
                        <Route path="control" element={<Navigate to="/" replace />} />
                    </Routes>
                </RequireRobot>
            </div>
            <div className={styles.navbar}>
                <Navbar />
            </div>
        </RequireRobots>
    </div>
    )
}

export default App

