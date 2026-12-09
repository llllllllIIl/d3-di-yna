# D3 di YNA · Technical guide

[Project home](./README.md) · [Guida tecnica in italiano](./README-D3.md)

## Choose where the server runs

| Setup | What runs where | What needs to stay on |
| --- | --- | --- |
| **Windows + browser** | Server and data on the PC. Open the dashboard in a desktop or phone browser. | PC. Tracks, speech and Rave also need the speaker receiver configured on the D3. |
| **Windows + Android app** | **Usa il server del PC** opens the same dashboard in an Android WebView. | PC and phone on the LAN. |
| **Android as the server** | The APK hosts the server, certificate, data and dashboard. The D3 connects to the phone directly or through a Pico 2 W. | Phone and the Pico when relaying. Cleaning, maps, driving, history and schedules run here. |

This guide covers the **Neato Botvac D3 Connected**. The controls you see depend on the robot’s state and the capabilities its firmware reports.

## Windows setup

1. Clone the repository or extract the ZIP to a writable folder. Open **D3-di-YNA.cmd**, pick your home-network IPv4 address if prompted, then click **Avvia server** (Start server).
2. The first launch needs Internet access. The setup checks the uv and Node.js archive hashes, prepares Python 3.14 and pnpm, and installs from the lockfiles. It creates the local certificate and database when needed, runs migrations and builds the dashboard with Vite.
3. **Server attivo** (Server running) opens the dashboard on the PC. Use the address in the launcher on your phone. Give that same address to the Vacuula installer when you first pair the robot. [Vacuula installer](https://github.com/vacuula/installer/releases)

**Avvia all’accesso a Windows** (Start at Windows sign-in) adds a shortcut for your user and starts the server in the background when you sign in. The shortcut remembers the selected IPv4 address. If it changes, select the new one and uncheck and recheck the option. A DHCP reservation keeps the robot’s endpoint stable. **Apri i log** (Open logs) opens `.tools/windows`. [Windows launcher](./scripts/Launcher-Windows.ps1)

Use `Avvia-Vacuula.cmd -ServerIP <IPv4>` to choose the bind address from a terminal. `Avvia-Vacuula.cmd -LocalOnly` binds to `127.0.0.1` and disables mDNS advertising. Run `Prepara-Vacuula.cmd` to rebuild the dashboard after pulling a source update. [Start script](./scripts/Start-Vacuula.ps1) · [Setup script](./scripts/Prepare-Windows.ps1)

## Android preview

The APK is built for **ARM64 and Android 9 or later**, with package ID `app.yna.d3`. Version 0.1.4 includes the dashboard with themes and shortcuts. An existing installation can be updated with an APK signed by the same key. [Android configuration](./android/build.gradle)

### Use the PC server

The app accepts a private IPv4 address over HTTP and uses port `8050` if you omit the port. It checks `/api/server`, remembers an address after a successful connection and tries it again when you reopen the app. **Chiudi** takes you back to the APK’s start screen. The WebView keeps navigation on the selected server. [Server address check](./android/src/main/java/app/yna/d3/DesktopServer.java) · [Android activity](./android/src/main/java/app/yna/d3/MainActivity.java)

### Run the server on the phone

- **Avvia server** finds a private Wi-Fi IPv4 address, unpacks the dashboard from the APK and starts Python through Chaquopy in a separate service process. On first launch it prepares a database and certificate in the app’s private storage. The dashboard listens on `8050`. [Service](./android/src/main/java/app/yna/d3/ServerService.java) · [Embedded server](./android/src/main/python/yna_host.py)
- For the D3 it tries `335` and `443` and falls back to `8335` when needed. It tries the last successful port first. On `8335` it advertises `335` to the installer and shows the LAN relay target. Keep the Pico powered while using the relay. To move from PC hosting to phone hosting, pair again with the phone or relay address. [Android ports](./android/src/main/python/yna_host.py) · [Pico 2 W](./bridge/pico2w/README.md#english)
- The foreground service holds a CPU wake lock. **Ferma server** (Stop server) is available in the app and from the notification when visible. The service checks Wi-Fi every two seconds and stops if the address changes. Stopping closes the joystick session and shuts the service down. [Service lifecycle](./android/src/main/java/app/yna/d3/ServerService.java)

To build the APK, use JDK 17, Gradle 8.13, Android SDK 36 and Python 3.13. Run `pnpm exec vite build` in `app`, then `gradle -p android -PandroidPython=<path-to-python3.13> assembleDebug` from the repository root. The APK goes to `android/build/outputs/apk/debug`. For a dedicated build, `-PdesktopServer=http://192.168.1.20:8050/` can supply the address on your own LAN. [Android project](./android)

## Architecture and ports

React and TypeScript run in the browser. The Python server serves the bundle from `server/web`, keeps data in SQLite and sends commands to the paired robot’s firmware. The browser talks to the server during driving too. Windows speaker playback uses a separate connection to the D3. [Frontend](./app/src/pages/d3/d3.tsx) · [Gen3 transport](./server/src/vacuula_server/robot_commands.py)

| LAN traffic | TCP port | Purpose |
| --- | --- | --- |
| Browser or app → server host | `8050` | HTTP for the dashboard and API. |
| D3 → host | `335` on Windows and Pico, `335` or `443` on direct Android | TLS for Gen3 commands, state and uploads. |
| Pico → Android | `8335` | TCP forwarding for Gen3 TLS. The bridge can also forward `8050` during pairing. |
| Host → D3 | `8081` | Authenticated Wi-Fi WebSocket for driving. |
| Windows → D3 | `2222` in the audio setup | SSH for the configured speaker receiver. |

## Home and cleaning

| Control | What the firmware does |
| --- | --- |
| **Status and battery** | `getRobotState` provides activity, errors, charge, docking and charging state. `availableCommands` determines which Home controls can be used. |
| **Avvia pulizia** (Start cleaning) | `startCleaning` requests house cleaning with normal navigation and the chosen profile. |
| **Metti in pausa / Riprendi pulizia** (Pause / Resume) | `pauseCleaning` suspends the current run. `resumeCleaning` continues a paused run. |
| **Ferma** (Stop) | `stopCleaning` ends the current run. |
| **Torna alla base** (Return to dock) | `sendToBase` requests a return. The D3 navigates and docks itself. |
| **Eco / Turbo** | Eco uses profile `1`. Turbo uses standard profile `2`, called Normal in the Gen3 commands. The dashboard saves the choice for cleaning, driving and Rave. The firmware controls wheel speed. |

Home shows scanning, saving, driving and docking as separate states. For a missing bin, check that the bin is seated. For brush overload, power off the D3 and check the roller and its ends. [Home controls](./app/src/pages/d3/d3.tsx) · [Profiles](./app/src/utils/modes.ts)

### Advanced cleaning

- **House** cleans the areas the D3 can reach. **Spot** requests a rectangle with width and height adjustable from 100 to 400 cm. The firmware receives centimetres even if the screen shows feet.
- **Map** can be selected while the D3 is docked. With an enabled floor plan you can select one available cleaning zone. The command carries both the zone and map IDs. If there are no enabled maps, the start command falls back to house cleaning.
- **Navigation** cycles through **Normal**, **Extra Care** and **Deep**. This changes the requested navigation profile independently of the suction profile.
- **Locate** sends `findMe` and uses the robot’s system sound. The advanced view can also acknowledge and dismiss firmware alerts. [Advanced cleaning](./app/src/pages/home/home.tsx) · [Gen3 commands](./app/src/http/gen3.ts)

## Maps and scanning

1. **Scansiona stanza** (Scan room) is available when the D3 is connected, idle and docked with a clear error state. It sends `startPersistentMapExploration`. The D3 explores with its laser and determines the route and duration.
2. Wait for the return to base and the upload. The plan appears once the file reaches the server. **Ferma scansione** sends `stopCleaning` when the robot allows it. **Aggiorna** fetches the latest map data.
3. **Mappa** shows the enabled plan or the first in the list. If the list is empty, the dashboard looks for a recent valid plan in the run history. The browser decodes RLE map data and paints it on canvas. [Map preview](./app/src/pages/map/savedGen3Map.tsx) · [Neato D3/D6 guide](https://help.neatorobotics.com/docs/Quick%20Start%20Guide%20D3%20D6_EnZh.pdf#page=6)

In **Gestisci** (Manage), open a plan to rename it, enable it or remove it from the list. The D3 works with one active floor plan at a time. Draw an open line for a **No-Go Line** or close the outline to make a cleaning zone. You can rename, recolour or redraw a boundary, toggle a No-Go Line and request a zone clean when available. Gen3 changes use `setMapBoundaries`. Start a map clean from the dock to use the D3’s No-Go Lines. [Map editor](./app/src/pages/map/map.tsx) · [Gen3 map handling](./server/src/vacuula_server/handlers/app.py) · [Neato D3/D6 guide](https://help.neatorobotics.com/docs/Quick%20Start%20Guide%20D3%20D6_EnZh.pdf#page=6)

## Manual driving

**Apri guida** (Open driving) requires the D3 to be connected, idle, off the dock and out of charge mode, with a clear error state. The host asks the D3 for the Wi-Fi endpoint, checks that it’s local and opens a WebSocket authenticated with the pairing key. One session can drive each robot at a time. Eco and Turbo request a firmware mode change, which can remain unconfirmed. [Opening a driving session](./server/src/vacuula_server/gen3/manual_drive.py)

Drag to move forward or back, steer through an arc or pivot. The arrow keys steer forward, back and into pivots. The browser renews movement every **200 ms**. Release to stop. **Arresta guida**, leaving the page, losing focus and hiding the page close the session. [Touch and release handlers](./app/src/pages/control/control.tsx)

Commands carry a session token and an increasing sequence number. After **800 ms** without renewal, the watchdog attempts to stop the D3 and closes the socket. An idle session expires after **20 seconds**. Drive in a clear area. Use the physical button if the D3 keeps moving after the connection drops. [Watchdog](./server/src/vacuula_server/gen3/manual_drive.py)

## Tracks and original speaker

1. In **Audio → Brani**, choose a clip or open **Carica audio** (Upload audio). WAV input is 16-bit PCM, mono or stereo, from 8 to 48 kHz. MP3 decoding uses FFmpeg from the Windows `PATH`. The limits are **6 MiB and 30 seconds per upload**, with up to **50 clips per robot**. [Audio library](./server/src/vacuula_server/audio_library.py)
2. Choose a volume from **0 to 100%** and press **Riproduci audio**. The browser stores the volume. The server converts the clip to 44.1 kHz mono PCM and transfers it over SSH to the receiver, which uses the D3’s built-in speaker. One job plays per robot. The app reports connection, incomplete transfer and player failures separately. [Playback](./server/src/vacuula_server/gen3/speaker.py)
3. **Ferma audio** remains available when you switch tabs. The PC needs the OpenSSH client, receiver configuration, a dedicated identity key and the D3’s host key. The receiver accepts status, play and stop. [Receiver](./scripts/d3_audio_receive.sh) · [Key protection](./scripts/Protect-D3AudioKey.ps1)

## Text to speech

In **Audio → Voce**, enter 1 to **140 characters** and press **Pronuncia** (Speak). `System.Speech` picks the first enabled Italian desktop voice and makes a WAV in memory on the PC. The WAV takes the same route as a clip. The app shows whether an Italian voice is ready. Text and audio are processed locally. [Speech synthesis](./server/src/vacuula_server/gen3/speech.py)

## Rave

**Solo brano** (Track only) reads the track index and plays each part through the speaker in order. **Avvia rave** (Start Rave) also needs the Italian voice and an idle D3 off the dock that’s ready for manual driving.

1. The D3 plays the Italian intro, “porca troia mo analizzo e poi si balla forza 67 RAK RAK”. During speech, the server renews a left-pivot command. The intro sets the movement window. The firmware controls wheel speed and indicator lights.
2. The server closes driving and checks that the robot returns to idle. As the first music segment starts playing, it requests a clean with the selected profile.
3. The activity bar shows the current segment and keeps **Ferma rave** or **Ferma brano** available across tabs. On completion, stop or error, the server ends audio and requests a cleaning stop if it started a run. The app shows when the stop still needs confirmation from the robot. [Rave sequence](./server/src/vacuula_server/gen3/rave.py) · [Commands during a Rave](./server/src/vacuula_server/handlers/app.py)

To prepare a track, put FFmpeg on the `PATH` and run the command from the repo root. It creates WAV files of up to 25 seconds each and writes the index under `server/data/rave`. A 4:30 track makes 11 parts. Use your own audio file. [Track preparation](./scripts/prepare_rave.py)

```powershell
& 'server/.venv/Scripts/python.exe' 'scripts/prepare_rave.py' 'C:/Music/track.mp3'
```

## More options

The bottom of **Altro** lists other connected robots registered on the server. Select one to switch to its controls. [Robot switcher](./app/src/pages/d3/d3.tsx)

### History

Open a run to see its date, duration, area and status. If the D3 uploaded a map, you can also view the cleaning trace. A recoverable floor plan can be put back in the map list from here while its boundaries are still available from the robot. Removing a plan in **Gestisci** disables it and hides it from the map list, while the run stays in history. [History and restore](./app/src/pages/runs/runs.tsx) · [Gen3 archive](./server/src/vacuula_server/handlers/app.py)

### Schedules

The main switch enables or suspends the D3’s weekly schedule. A new event has a day, start time and Eco or Normal profile. Pick a zone when one is listed from an active map. The bin icon removes an event. The panel rereads `getSchedule` after updates. Enter times in the server time zone displayed next to the field. [Weekly schedule](./app/src/pages/schedule/schedule.tsx) · [Scheduling commands](./app/src/http/gen3.ts)

### Settings

- **Robot identity.** Rename the robot as it appears on the server. The details show its model, serial, manufacturing date when it can be decoded from the serial and battery charge cycles. [Robot details and name](./app/src/pages/settings/settings.tsx)
- **Firmware preferences.** Toggle the D3’s system sounds. Set reminders for the bin from 30 to 150 minutes, the filter from one to three months and the brush from four to eight months. The app reads `getPreferences` and writes changes with `setPreferences`. [Gen3 preferences](./app/src/pages/settings/settings.tsx)
- **Vacuula views.** The inherited screens have settings for language, theme, metric or imperial units, map cell shape and mascot. You can see the server version and download its certificate and logs here. [Interface settings](./app/src/pages/settings/settings.tsx)

### Customise

Open the palette. **Scuro, Morbido and Chiaro** control the surfaces. **Oro, Menta, Giada, Ghiaccio, Iris and Rame** set the accent. **Compatta** tightens the spacing and the D3 card. **Ridotte** reduces interface motion and **Come il dispositivo** follows the system preference. [Customise screen](./app/src/pages/d3/customize.tsx)

The Home shortcut can go to **Rave**, **Mappa** or **Brani**, or be hidden. The display name in the header accepts up to 28 characters. Navigation is at the bottom on phones and at the side on wide screens. The manifest supplies an icon for browser home-screen shortcuts. The display name, appearance, volume and shortcut belong to the browser or Android WebView that saved them. [Local preferences](./app/src/pages/d3/preferences.ts) · [Manifest](./app/public/manifest-d3.webmanifest)

### Camera

**Apri video** opens the MJPEG stream from a separate camera the phone can reach. The field accepts HTTP or HTTPS, a private IPv4 address and URLs without embedded credentials. The browser requests the stream directly from the camera. **Chiudi video** removes the stream. The D3 makes its floor plan with the laser. [Camera view](./app/src/pages/d3/camera.tsx)

## Main API routes

Robot operations use the prefix `/api/robot/{serial}`. The following paths are relative to that prefix. [HTTP routes](./server/src/vacuula_server/handlers/route_matcher.py)

| Operation | Method and path |
| --- | --- |
| State, cleaning, find-me, boundaries, schedules and firmware preferences | `POST /command`, with the Gen3 command in the JSON body |
| Robot events | `GET /connect` |
| Plans and runs | `GET /maps`, `GET /maps/{id}`, `GET /runs`, `GET /run/{id}` |
| Gen3 plan management | `POST /maps/{id}` updates name and status. `DELETE /maps/{id}` removes it from the list. `PUT /maps/{id}` restores it. |
| Driving session, direction and stop | `POST /drive/session`, `POST /drive/command`, `POST /drive/stop` |
| Library and individual clip | `GET /audio`, `POST /audio`, `GET /audio/{id}`, `DELETE /audio/{id}` |
| Playback, speech and stop | `POST /audio/{id}/play`, `POST /audio/speak`, `POST /audio/stop` |
| Rave | `POST /rave/start`, `POST /rave/stop` |

For setup and diagnostics, the server provides `/api/server`, `/api/robots`, `/api/events`, `/api/cert`, `/api/log` and `/api/log/full`. Robot renaming uses `POST /api/robot/{serial}`. [Server routes](./server/src/vacuula_server/handlers/route_matcher.py)

## Security and privacy

- **LAN.** Anyone who can reach the HTTP port can use the dashboard and APIs without logging in. Restrict firewall access to trusted devices or networks. Keep WAN forwarding closed for the dashboard, Gen3, the Pico relay and SSH. [Network startup](./scripts/Start-Vacuula.ps1)
- **Browser.** The router sends permissive CORS headers. Gen3 commands and the driving, audio and Rave handlers compare the host in `Origin`, when present, with `Host`. Dedicated control handlers enforce a 1 KiB JSON body limit and validate types. [HTTP router](./server/src/vacuula_server/handlers/router.py) · [Control handlers](./server/src/vacuula_server/handlers/control.py)
- **Robot.** Gen3 uses TLS with settings for older firmware. The driving WebSocket verifies a local IPv4 endpoint on the expected port and authenticates the session with HMAC. In Pico mode, the relay forwards the TLS bytes between the D3 and phone. [Gen3 TLS](./server/src/vacuula_server/tls.py) · [Wi-Fi driving](./server/src/vacuula_server/gen3/manual_drive.py) · [LAN relay](./bridge/pico2w/README.md)
- **Keys and archives.** The audio receiver uses a dedicated key. The client strictly checks the SSH host key and disables SSH forwarding. Audio uploads have duration and size limits. The server extracts map archives into a dedicated path with Python’s data filter. [Speaker SSH](./server/src/vacuula_server/gen3/speaker.py) · [Map uploads](./server/src/vacuula_server/gen3/handlers/s3_upload.py)
- **Local data.** On Windows, `server/data` holds SQLite, certificates and keys, floor plans, audio, SSH setup and logs. The Android server uses the package’s private storage. Keep backups private and redact serials, addresses and floor plans before sharing diagnostics. [Data paths](./server/src/vacuula_server/constants.py) · [Ignored files](./.gitignore)

## Verification

The suite covers robot commands, map uploads, the watchdog, audio, Rave and dashboard caching. Set up the project first and run the command below. For a simulated D3, run `server/tests/ui_fixture.py` and open `http://127.0.0.1:8061/`. The README screenshots came from this kind of session with a demo floor plan. The TCP relay was checked on a PC. Testing with a physical Pico board is pending. [Tests](./server/tests) · [Pico relay](./bridge/pico2w/README.md#english)

```powershell
& 'server/.venv/Scripts/python.exe' -m unittest discover -s server/tests
```

The production build uses Vite. The project-wide TypeScript check reports existing errors in the inherited screens.

Based on Vacuula and distributed under the AGPL-3.0. [Vacuula](https://github.com/vacuula/vacuula) · [Licence](./LICENSE)
