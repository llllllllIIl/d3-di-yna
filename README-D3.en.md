# D3 di YNA · Technical guide

[Project home](./README.md) · [Guida tecnica in italiano](./README-D3.md)

## Windows setup

1. Clone the repository or extract the ZIP to a writable folder. Open **D3-di-YNA.cmd** and select **Avvia server** (Start server). If Windows shows several addresses, choose the Ethernet or Wi-Fi address on the robot's network.
2. The first launch needs Internet access. The launcher downloads uv and Node.js and verifies their archives with SHA-256. It sets up Python 3.14 and pnpm, installs locked dependencies, creates the local certificate and database, and builds the dashboard. The tools live in the repository folder and later launches reuse the existing setup.
3. When **Server attivo** (Server running) appears, the dashboard opens on the PC. On a phone on the same network, open the address shown in the window or enter it in the Android app under **Usa il server del PC**.
4. For first-time pairing, give the Vacuula installer the Windows dashboard address. Playback through the original speaker needs an audio receiver and key already configured on the D3. MP3 playback and text to speech have the additional requirements in their respective sections. [Vacuula installer](https://github.com/vacuula/installer/releases)

Check **Avvia all'accesso a Windows** (Start at Windows sign-in) to start the server in the background when your user signs in, including first-time setup if needed. The shortcut lives in your user's Startup folder and stores the selected IPv4 address. Uncheck the option to remove it. The PC must be on and your user must have signed in. A DHCP reservation keeps the address stable. If it changes, uncheck the option and check it again with the new IPv4 address selected. [Windows launcher](./scripts/Launcher-Windows.ps1)

**Apri i log** (Open logs) opens `.tools/windows` with the manual and sign-in startup logs. If the panel opens on the PC and the phone cannot reach it, check permission for TCP `8050` from the phone and `335` from the D3 on the Windows firewall's private network profile. Run `Avvia-Vacuula.cmd -ServerIP <IPv4>` for a terminal launch. `Avvia-Vacuula.cmd -LocalOnly` binds to `127.0.0.1`. Use `Prepara-Vacuula.cmd` to rebuild the dashboard after a source update. [Start script](./scripts/Start-Vacuula.ps1)

## Android preview

The **D3 di YNA** APK installs on ARM64 phones running Android 9 or later. Tap **Usa il server del PC** to access cleaning, maps, driving, audio and Rave in the same app through the Windows server on your home network. If prompted, enter the IPv4 address shown by the Windows launcher. The app checks the server and remembers the address after connecting. On later launches, it opens the dashboard directly when the server is reachable. A build with `-PdesktopServer` tries the connection on first launch. The PC must stay on during use.

To host the server on the phone, tap **Avvia server**. The app tests TCP ports `335` and `443`, whose availability depends on the device, kernel and system updates. If both are unavailable, it starts the server on port `8335` and shows the destination address and port for the LAN relay. On subsequent starts it tries the last successful port first. [Privileged port compatibility](https://github.com/termux/termux-packages/issues/30246)

The app creates the database and certificate in its private storage on first launch. To move a D3 that is already paired with the PC, run pairing once with the installer. In direct mode, use the phone's address and web port. If the app shows `8335`, the **Raspberry Pi Pico 2 W** relay gives the robot port `335` on the LAN and forwards the web port during pairing. The phone and Pico then need to stay on while in use. [Pico relay guide](./bridge/pico2w/README.md#english)

The Android dashboard covers cleaning, maps, driving, history and schedules. Original speaker playback, speech and Rave are available in the project's Windows setup.

**Ferma server** shuts down the service and driving session. When the Wi-Fi address changes, the service stops and robot pairing may need the updated address. Use Android on a trusted network. The server listens on the private Wi-Fi IPv4 address.

To build the APK, use JDK 17, Gradle 8.13, Android SDK 36 and Python 3.13. Build the web app with `pnpm exec vite build` in `app`, then run `gradle -p android -PandroidPython=<path-to-python3.13> assembleDebug` from the repository root. The `-PdesktopServer=http://192.168.1.20:8050/` option sets the local address for a dedicated build. The APK goes to `android/build/outputs/apk/debug`. [Android project](./android)

## Architecture and ports

The browser runs a React and TypeScript frontend built with Vite. The Python server serves files from `server/web`, handles the APIs and forwards signed Neato commands for the paired robot to its firmware. The Windows launcher enables the Gen3 service. [Frontend](./app/src/pages/d3/d3.tsx) · [Command handling](./server/src/vacuula_server/robot_commands.py)

| Direction | TCP port | Purpose |
| --- | --- | --- |
| Phone → PC | `8050` | HTTP for the dashboard and API |
| D3 → PC | `335` | TLS for the Gen3 connection |
| PC → D3 | `8081` | Authenticated Wi-Fi WebSocket for driving |
| PC → D3 | `2222` | SSH for the configured audio receiver |

## Home and cleaning

The **Casa** tab polls `getRobotState` and displays connectivity, battery level, charging, activity and firmware errors. The `availableCommands` response determines which buttons are usable. The start button requests a house cleaning run with normal navigation. Pause, resume, stop and return to base issue the corresponding Gen3 commands. The app displays hints for a missing dustbin or a jammed brush. [Home controls](./app/src/pages/d3/d3.tsx)

**Eco** and **Turbo** select the suction profile for the next cleaning run, driving session or Rave. The browser stores the selection. The robot's firmware controls wheel speed. [Cleaning profiles](./app/src/utils/modes.ts)

## Maps and scanning

**Scansiona stanza** sends `startPersistentMapExploration` when the D3 is connected, idle, docked and clear of errors. The robot's laser produces the floor plan. Saving depends on the scan completing, the robot returning to the dock and the file reaching the PC. The duration depends on the room and the route. [Scan command and state](./app/src/pages/d3/d3.tsx)

The **Mappa** tab prefers the active floor plan. If the floor plan list is empty, the app looks for the most recent valid floor plan in the run history. The browser decodes the RLE data and draws it on a canvas. **Aggiorna** reloads the data. **Gestisci** opens the tools for saved floor plans, cleaning zones and no-go lines available on the robot. [Map preview](./app/src/pages/map/savedGen3Map.tsx) · [Map management](./app/src/pages/map/map.tsx)

## Manual driving

**Apri guida** requires a connected, idle D3 with no errors, off the dock and out of charge mode. The PC requests driving information from the robot and opens a WebSocket using the pairing key. One session per robot can control the joystick. Touch input selects forward, reverse, turns and arcs. The arrow keys cover forward, reverse and turns. [Joystick](./app/src/pages/control/control.tsx) · [Driving session](./server/src/vacuula_server/gen3/manual_drive.py)

While a direction is held, the browser renews the command every 200 ms. The server verifies the session token and command sequence. Release sends a stop. Losing focus, hiding the page or switching screens closes the session. If a moving session goes 800 ms without renewal, the server watchdog attempts to stop the robot and closes the socket. An idle session expires after 20 seconds without activity. Drive in a clear space and use the physical button if the D3 keeps moving after the connection drops. [Watchdog and shutdown](./server/src/vacuula_server/gen3/manual_drive.py)

## Tracks and original speaker

The **Brani** tab accepts 16-bit PCM WAV files, mono or stereo, from 8 to 48 kHz. FFmpeg decodes MP3 files on the PC. Uploads are limited to 6 MiB and 30 seconds each, with up to 50 clips per robot. Files over the duration limit are rejected. [Audio library](./server/src/vacuula_server/audio_library.py)

For playback, the PC converts WAV to 44.1 kHz mono PCM and transfers it to the receiver over SSH. The robot plays it through its original speaker. Playback is serialized per robot, and the server checks the transferred byte count and player result. The volume ranges from 0 to 100 and is stored in the browser. During playback, **Ferma audio** is available from every tab. The PC needs the OpenSSH client, a verified receiver configuration, a dedicated identity key and the D3's host key. [Playback](./server/src/vacuula_server/gen3/speaker.py) · [Receiver](./scripts/d3_audio_receive.sh)

## Text to speech

The **Voce** tab accepts up to 140 characters. Windows `System.Speech` uses the first enabled Italian desktop voice to generate a WAV file on the PC and send it to the same speaker. The app reports voice availability. Text is processed locally. [Speech synthesis](./server/src/vacuula_server/gen3/speech.py)

## Rave

**Solo brano** plays the entire prepared track. With **Avvia rave**, the server asks an idle D3 off the dock to rotate during the spoken introduction. It then closes manual driving, waits for the robot to become idle and requests a cleaning run as the first part of the track begins to play. While a Rave with movement is active, the server blocks commands that would change the program. The D3 firmware controls actual movement, wheel speed and indicator lights. [Rave sequence](./server/src/vacuula_server/gen3/rave.py) · [Command coordination](./server/src/vacuula_server/handlers/app.py)

The activity bar shows the current part and offers **Ferma rave** or **Ferma brano**. The stop button remains visible when you return to Home. On stop, completion or error, the server ends any remaining playback and sends `stopCleaning` if it had requested a cleaning run. The app reports when the robot has yet to confirm that cleaning stopped. [Stopping and cleanup](./server/src/vacuula_server/gen3/rave.py)

To prepare a full track, put FFmpeg on your `PATH` and run the command from the repository root. The script splits the file into WAV segments of up to 25 seconds and writes an index to `server/data/rave`. A 4:30 track produces 11 parts. [Track preparation](./scripts/prepare_rave.py)

```powershell
& 'server/.venv/Scripts/python.exe' 'scripts/prepare_rave.py' 'C:/Music/track.mp3'
```

## More options

| Screen | How it works |
| --- | --- |
| **Personalizza** | Sets the display name, one of three themes and six colours, density, motion and the Home shortcut. |
| **Cronologia** | Shows dates, durations, areas and statuses for cleaning runs archived on the PC. Recoverable floor plans can be restored. |
| **Programmazione** | Reads and updates the robot's weekly schedule with day, time, profile and zone where available. The screen shows the server's time zone. |
| **Impostazioni** | Robot details, the name registered on the server, system sounds and dustbin, filter and brush reminders. |
| **Pulizia avanzata** | Selects house, a rectangular spot, or a floor plan and zone where available. Provides firmware navigation profiles and the find-me sound. |
| **Videocamera** | Displays an MJPEG feed from a separate camera. The browser accepts an HTTP or HTTPS URL with a private IPv4 address and no embedded credentials, then loads the stream directly. |

The map uses the D3's laser data. The video view requires a camera that the phone can reach. [App sections](./app/src/pages/d3/d3.tsx) · [Video view](./app/src/pages/d3/camera.tsx)

Open **Personalizza** from the palette icon or **Altro**. Navigation sits at the bottom on phones and at the side on wide screens. **Compatta** tightens spacing and reduces the height of the D3 card while keeping the touch targets the same size. **Come il dispositivo** follows the system motion preference. **Ridotte** lets you reduce interface motion even when the system allows it. The display name, appearance and shortcut are stored in the browser or Android WebView that saved them. [Interface settings](./app/src/pages/d3/customize.tsx) · [Local preferences](./app/src/pages/d3/preferences.ts)

## Main API routes

Robot operations use the `/api/robot/{serial}` prefix. The paths below are relative to that prefix. [HTTP routes](./server/src/vacuula_server/handlers/route_matcher.py)

| Operation | Method and path |
| --- | --- |
| Gen3 status and cleaning commands | `POST /command` |
| Maps and run history | `GET /maps`, `GET /maps/{id}`, `GET /runs` |
| Joystick session, direction and stop | `POST /drive/session`, `POST /drive/command`, `POST /drive/stop` |
| Audio status and upload | `GET /audio`, `POST /audio` |
| Play, speak and stop | `POST /audio/{id}/play`, `POST /audio/speak`, `POST /audio/stop` |
| Start and stop Rave | `POST /rave/start`, `POST /rave/stop` |

## Security and privacy

- **LAN access.** In the default setup, clients that can reach the PC have access to the HTTP dashboard and API without a login. Use a trusted network interface and restrict firewall rules to authorised devices or subnets. Keep the web, Gen3 and audio ports off public Internet forwards.
- **Browser requests.** The router sends permissive CORS headers. The handlers for Gen3 commands, driving, audio and Rave check that the host in `Origin`, when present, matches `Host`. The control handlers enforce a 1 KiB size limit and type validation on JSON bodies. Network access and firewall rules determine which clients can reach them. [HTTP router](./server/src/vacuula_server/handlers/router.py) · [Control handlers](./server/src/vacuula_server/handlers/control.py)
- **Robot connection.** The Gen3 port uses TLS with settings for older firmware. The driving WebSocket validates a local IPv4 endpoint on the expected port and signs the connection with an HMAC using the pairing key. Keep these connections on the trusted LAN. [Gen3 TLS](./server/src/vacuula_server/tls.py) · [Wi-Fi driving](./server/src/vacuula_server/gen3/manual_drive.py)
- **Audio credentials.** The client strictly checks the D3's host key and uses a dedicated SSH identity without forwarding. The receiver accepts only the expected status, play and stop commands. Legacy SSH compatibility options apply to this audio connection. Restrict access to the private key to your Windows user account. [Audio transport](./server/src/vacuula_server/gen3/speaker.py) · [Key protection](./scripts/Protect-D3AudioKey.ps1)
- **Files and resources.** Audio uploads have size and duration limits. Audio files and directories use identifiers generated by the server. Map archives are extracted into a dedicated path with Python's data filter. [Audio library](./server/src/vacuula_server/audio_library.py) · [Map uploads](./server/src/vacuula_server/gen3/handlers/s3_upload.py)
- **Data on the PC.** Keep `server/data` local and protect its backups. It holds `vacuula.db`, certificates and keys in `ssl`, map and diagnostic data in `uploads`, audio in `audio` and `rave`, receiver configuration in `robot_audio`, and server logs. Git ignores this directory. Keep maps, logs and keys private when sharing a support request. [Data paths](./server/src/vacuula_server/constants.py) · [Ignored files](./.gitignore)

## Verification

After setup, run the tests from the repository root. The suite covers commands, map uploads, driving sessions and the watchdog, audio conversion and Rave stops. To check the UI without commanding a real robot, `server/tests/ui_fixture.py` serves the production bundle at `127.0.0.1:8061` with a simulated D3. [Tests](./server/tests)

```powershell
& 'server/.venv/Scripts/python.exe' -m unittest discover -s server/tests
```

The production build uses Vite. The project-wide TypeScript check still reports pre-existing errors outside the modified components.

Based on Vacuula and distributed under the AGPL-3.0. [Vacuula](https://github.com/vacuula/vacuula) · [Licence](./LICENSE)
