# D3 di YNA · Guida tecnica

[Pagina del progetto](./README.md) · [English technical guide](./README-D3.en.md)

## Scegli dove gira il server

| Configurazione | Cosa gira dove | Cosa serve durante l’uso |
| --- | --- | --- |
| **Windows + browser** | Server e dati sul PC. Il browser del PC o del telefono apre il pannello. | PC acceso. Per Brani, Voce e Rave serve anche il ricevitore audio sul D3. |
| **Windows + app Android** | **Usa il server del PC** apre lo stesso pannello in una WebView. | PC acceso e telefono sulla LAN. |
| **Android come server** | L’APK ospita server, certificato, dati e pannello. Il D3 si collega al telefono oppure al Pico 2 W. | Telefono acceso e, quando usi l’inoltro, Pico alimentato. Pulizia, mappe, guida, cronologia e programmazione girano qui. |

Il modello di riferimento di questa guida è il **Neato Botvac D3 Connected**. Le azioni che vedi dipendono dallo stato e dalle funzioni esposte dal firmware.

## Avvio su Windows

1. Clona il repository o estrai lo ZIP in una cartella scrivibile. Apri **D3-di-YNA.cmd**, scegli l’IPv4 della rete di casa se ce n’è più di uno e premi **Avvia server**.
2. Al primo avvio, con Internet disponibile, lo script verifica gli archivi di uv e Node.js con SHA-256, prepara Python 3.14 e pnpm e installa dai lockfile. Crea il certificato e il database locali se servono, esegue le migrazioni e compila il pannello con Vite.
3. Quando compare **Server attivo**, il pannello si apre sul PC. Copia l’indirizzo della finestra sul telefono. Alla prima associazione, inserisci lo stesso indirizzo nell’installer Vacuula. [Installer Vacuula](https://github.com/vacuula/installer/releases)

**Avvia all’accesso a Windows** salva un collegamento per il tuo utente e avvia il server in background al login. Il collegamento conserva l’IPv4 scelto. Se l’indirizzo cambia, seleziona quello nuovo e togli e rimetti la spunta. Una prenotazione DHCP mantiene stabile l’indirizzo a cui si collega il D3. **Apri i log** porta alla cartella `.tools/windows`. [Launcher Windows](./scripts/Launcher-Windows.ps1)

Da terminale, `Avvia-Vacuula.cmd -ServerIP <IPv4>` sceglie l’indirizzo di ascolto. `Avvia-Vacuula.cmd -LocalOnly` usa il loopback `127.0.0.1` e disabilita l’annuncio mDNS. Dopo un aggiornamento del sorgente, `Prepara-Vacuula.cmd` ricompila la dashboard. [Avvio](./scripts/Start-Vacuula.ps1) · [Preparazione](./scripts/Prepare-Windows.ps1)

## Anteprima Android

L’APK usa il pacchetto `app.yna.d3` ed è compilato per **ARM64 da Android 9**. La versione 0.1.4 include il pannello con temi e scorciatoie. L’aggiornamento di una build esistente richiede un APK con la stessa firma. [Configurazione Android](./android/build.gradle)

### Usa il server del PC

L’app accetta un IPv4 privato via HTTP. Se scrivi solo l’indirizzo, aggiunge la porta `8050`. Verifica `/api/server`, salva l’indirizzo dopo un collegamento riuscito e lo riapre alle visite successive. **Chiudi** torna alla schermata iniziale dell’APK. La WebView limita la navigazione al server scelto. [Verifica dell’indirizzo](./android/src/main/java/app/yna/d3/DesktopServer.java) · [Schermata Android](./android/src/main/java/app/yna/d3/MainActivity.java)

### Avvia server sul telefono

- **Avvia server** sceglie un IPv4 privato della Wi-Fi, estrae il pannello dall’APK e avvia Python con Chaquopy in un processo di servizio separato. Al primo avvio prepara il database e il certificato nello spazio dell’app. L’interfaccia risponde sulla `8050`. [Servizio](./android/src/main/java/app/yna/d3/ServerService.java) · [Server incorporato](./android/src/main/python/yna_host.py)
- Per il D3 prova le porte `335` e `443` e, se indisponibili, la `8335`. Riprova per prima l’ultima porta usata. In modalità `8335` pubblicizza `335` all’installer e mostra la destinazione dell’inoltro LAN. Il Pico resta acceso durante l’uso. Se passi dal PC al telefono, rifai l’associazione con l’indirizzo del telefono o del ponte. [Porte Android](./android/src/main/python/yna_host.py) · [Pico 2 W](./bridge/pico2w/README.md#italiano)
- Il servizio in primo piano mantiene attiva la CPU e offre **Ferma server** anche dalla notifica, quando visibile. Controlla la Wi-Fi ogni due secondi e si ferma se cambia l’indirizzo. L’arresto chiude la sessione del joystick e poi il servizio. [Ciclo di vita](./android/src/main/java/app/yna/d3/ServerService.java)

Per compilare usa JDK 17, Gradle 8.13, Android SDK 36 e Python 3.13. Compila prima con `pnpm exec vite build` in `app`, poi esegui `gradle -p android -PandroidPython=<percorso-python3.13> assembleDebug` dalla radice. Il file finisce in `android/build/outputs/apk/debug`. Per una build dedicata puoi impostare `-PdesktopServer=http://192.168.1.20:8050/` con l’IPv4 della rete in cui verrà usata. [Progetto Android](./android)

## Architettura e porte

React e TypeScript gestiscono il pannello. Il server Python serve il bundle da `server/web`, mantiene i dati in SQLite e invia i comandi al firmware sulla connessione del robot associato. Il browser comunica con il server anche durante la guida. Le funzioni audio Windows usano un collegamento separato all’altoparlante. [Frontend](./app/src/pages/d3/d3.tsx) · [Trasporto Gen3](./server/src/vacuula_server/robot_commands.py)

| Traffico sulla LAN | Porta TCP | A cosa serve |
| --- | --- | --- |
| Browser o app → host del server | `8050` | HTTP per interfaccia e API. |
| D3 → host | `335` su Windows e Pico, `335` o `443` su Android diretto | TLS per comandi, stato e caricamenti Gen3. |
| Pico → Android | `8335` | Inoltro TCP del TLS Gen3. Il ponte può inoltrare anche la `8050` durante l’associazione. |
| Host → D3 | `8081` | WebSocket Wi-Fi autenticato per la guida. |
| Windows → D3 | `2222` nella configurazione audio del progetto | SSH per il ricevitore dell’altoparlante, quando configurato. |

## Casa e pulizia

| Controllo | Cosa fa il firmware |
| --- | --- |
| **Stato e batteria** | `getRobotState` fornisce azione, errori, percentuale, presenza sulla base e ricarica. `availableCommands` decide quali comandi Casa abilita. |
| **Avvia pulizia** | `startCleaning` avvia la pulizia della casa con navigazione normale e il profilo scelto. |
| **Metti in pausa / Riprendi pulizia** | `pauseCleaning` sospende il lavoro. `resumeCleaning` riprende la pulizia in pausa. |
| **Ferma** | `stopCleaning` chiude il lavoro corrente. |
| **Torna alla base** | `sendToBase` chiede il rientro. Il D3 gestisce percorso e aggancio alla base. |
| **Eco / Turbo** | Eco passa il profilo `1`. Turbo seleziona il profilo standard `2`, chiamato Normal nei comandi Gen3. Il pannello salva la scelta per pulizia, guida e Rave. La velocità delle ruote resta gestita dal firmware. |

Casa segnala gli stati di scansione, salvataggio, guida e rientro. Per **Contenitore mancante** verifica che il cestello sia inserito. Per **Sovraccarico spazzola**, spegni il D3 e controlla rullo ed estremità. [Controlli Casa](./app/src/pages/d3/d3.tsx) · [Profili](./app/src/utils/modes.ts)

### Pulizia avanzata

- **Tutta la casa** usa il percorso del robot per le superfici raggiungibili. **Spot** pulisce un rettangolo con larghezza e altezza regolabili fra 100 e 400 cm. Il firmware riceve sempre le dimensioni in centimetri, anche con la visualizzazione in piedi.
- **Mappa** si seleziona sulla base. Con una pianta attiva puoi scegliere una singola zona disponibile. La zona viene inviata con il suo identificativo e quello della pianta. Se mancano piante abilitate, l’avvio passa alla pulizia di casa.
- **Navigazione** scorre fra **Normal**, **Extra Care** e **Deep**. La scelta riguarda il percorso e si imposta a parte rispetto al profilo di aspirazione.
- **Localizza** invia `findMe` e usa il suono di sistema del robot. Gli avvisi mostrati nella vista avanzata si possono chiudere con il comando di conferma dell’avviso. [Pulizia avanzata](./app/src/pages/home/home.tsx) · [Comandi Gen3](./app/src/http/gen3.ts)

## Mappa e scansione

1. **Scansiona stanza** è disponibile con il D3 connesso, fermo sulla base e senza errori. Invia `startPersistentMapExploration`. Il D3 esplora col laser e decide percorso e durata.
2. Aspetta il rientro e il caricamento. La pianta compare dopo che il file è arrivato al server. **Ferma scansione** usa `stopCleaning` quando il robot lo permette. **Aggiorna** rilegge ciò che il server ha a disposizione.
3. **Mappa** mostra prima la pianta abilitata oppure la prima in elenco. Se l’elenco è vuoto, cerca una pianta valida nella cronologia. Il browser decodifica i dati RLE e li disegna su canvas. [Mappa salvata](./app/src/pages/map/savedGen3Map.tsx) · [Guida Neato D3/D6](https://help.neatorobotics.com/docs/Quick%20Start%20Guide%20D3%20D6_EnZh.pdf#page=6)

In **Gestisci** puoi aprire una pianta, rinominarla, abilitarla o toglierla dall’elenco. Il D3 gestisce una pianta attiva per volta. Traccia una linea aperta per il **No-Go** o chiudi il contorno per una zona di pulizia. Puoi cambiare nome e colore della geometria, modificare i punti, attivare o disattivare una linea e avviare la pulizia della zona quando è disponibile. Il server manda gli aggiornamenti con `setMapBoundaries`. Per usare le linee No-Go del D3 avvia la pulizia con la pianta dalla base. [Editor mappe](./app/src/pages/map/map.tsx) · [Gestione Gen3](./server/src/vacuula_server/handlers/app.py) · [Guida Neato D3/D6](https://help.neatorobotics.com/docs/Quick%20Start%20Guide%20D3%20D6_EnZh.pdf#page=6)

## Guida manuale

**Apri guida** richiede un D3 connesso, fermo, fuori dalla base e dalla ricarica, senza errori. L’host ottiene l’endpoint Wi-Fi dal D3, verifica che sia locale e apre un WebSocket autenticato con la chiave di associazione. Una sessione alla volta per robot. Eco e Turbo chiedono il cambio di modalità al firmware, che può lasciarlo da confermare. [Apertura della sessione](./server/src/vacuula_server/gen3/manual_drive.py)

Trascina per andare avanti, indietro, curvare o ruotare sul posto. Le frecce della tastiera danno avanti, indietro e rotazioni. Il browser rinnova il movimento ogni **200 ms**. Rilascia per fermarti. **Arresta guida**, il cambio di pagina, la perdita di focus e la pagina nascosta chiudono la sessione. [Joystick e rilascio](./app/src/pages/control/control.tsx)

I comandi portano un token di sessione e un contatore in ordine crescente. Dopo **800 ms** senza rinnovo, il watchdog tenta lo stop e chiude il socket. Una sessione immobile scade dopo **20 secondi**. Usa uno spazio libero e, se il robot continua a muoversi dopo la perdita di connessione, fermalo dal pulsante fisico. [Watchdog](./server/src/vacuula_server/gen3/manual_drive.py)

## Brani e altoparlante originale

1. In **Audio → Brani**, scegli una clip o apri **Carica audio**. La libreria accetta WAV PCM a 16 bit, mono o stereo, da 8 a 48 kHz. Per MP3, il PC usa FFmpeg dal `PATH`. I limiti sono **6 MiB e 30 secondi per caricamento**, fino a **50 clip per robot**. [Libreria audio](./server/src/vacuula_server/audio_library.py)
2. Regola il volume da **0 a 100%** e premi **Riproduci audio**. Il volume resta nel browser. Il server converte la clip in PCM mono a 44,1 kHz e la trasferisce via SSH al ricevitore sul D3, che usa l’altoparlante integrato. Una riproduzione alla volta per robot. Connessione, invio incompleto ed errore del lettore hanno messaggi distinti. [Riproduzione](./server/src/vacuula_server/gen3/speaker.py)
3. **Ferma audio** resta disponibile anche se cambi scheda. Sul PC servono il client OpenSSH, la configurazione del ricevitore, la sua chiave dedicata e la chiave host del D3. Il ricevitore espone solo stato, riproduzione e stop. [Ricevitore](./scripts/d3_audio_receive.sh) · [Protezione della chiave](./scripts/Protect-D3AudioKey.ps1)

## Voce

In **Audio → Voce**, scrivi fra 1 e **140 caratteri** e premi **Pronuncia**. `System.Speech` usa la prima voce desktop italiana abilitata e genera un WAV in memoria sul PC. Da lì il WAV segue lo stesso percorso di una clip. L’app indica se la voce italiana è disponibile. Testo e audio vengono elaborati in locale. [Sintesi vocale](./server/src/vacuula_server/gen3/speech.py)

## Rave

**Solo brano** legge l’indice delle parti e le riproduce una dopo l’altra dall’altoparlante. **Avvia rave** richiede anche la voce italiana e un D3 fermo, fuori base, pronto alla guida.

1. Pronuncia «porca troia mo analizzo e poi si balla forza 67 RAK RAK». Durante la voce, il server rinnova il comando di rotazione a sinistra. La durata dell’intro stabilisce la finestra del movimento, il firmware gestisce velocità delle ruote e spie.
2. Chiude la guida e verifica il ritorno allo stato inattivo. Quando inizia la prima parte musicale, chiede al D3 di pulire con il profilo scelto.
3. La barra indica il numero della parte e mostra **Ferma rave** o **Ferma brano** da ogni scheda. A fine traccia, allo stop o in caso di errore, il server chiude l’audio e chiede anche lo stop della pulizia se l’aveva avviata. L’app mostra l’esito e segnala uno stop della pulizia che il robot deve ancora confermare. [Sequenza Rave](./server/src/vacuula_server/gen3/rave.py) · [Comandi durante il Rave](./server/src/vacuula_server/handlers/app.py)

Per preparare la traccia, metti FFmpeg nel `PATH` ed esegui dalla radice. Lo script crea WAV da al massimo 25 secondi con un indice in `server/data/rave`. Una traccia da 4:30 dà 11 parti. Usa un tuo file audio. [Preparazione traccia](./scripts/prepare_rave.py)

```powershell
& 'server/.venv/Scripts/python.exe' 'scripts/prepare_rave.py' 'C:/Musica/brano.mp3'
```

## Altro

In fondo a **Altro** puoi passare a un altro robot connesso e già registrato sul server. L’app usa lo stato e le funzioni del robot selezionato. [Selettore robot](./app/src/pages/d3/d3.tsx)

### Cronologia

Apri una pulizia per leggere data, durata, area e stato. Se il D3 ha caricato una mappa, il pannello mostra anche la traccia della pulizia. Una pianta recuperabile si può rimettere nell’elenco da qui. Il recupero richiede che il robot abbia ancora i confini della pianta. Togliere una pianta da **Gestisci** la disattiva e la nasconde dall’elenco, lasciando la pulizia in cronologia. [Cronologia e ripristino](./app/src/pages/runs/runs.tsx) · [Archivio Gen3](./server/src/vacuula_server/handlers/app.py)

### Programmazione

Usa l’interruttore generale per abilitare o sospendere il calendario del D3. **Nuovo evento** salva giorno, ora e profilo Eco o Normal. Una zona si può selezionare quando compare fra quelle delle piante attive. Il cestino rimuove un evento. Il pannello rilegge `getSchedule` dopo gli aggiornamenti. L’ora si inserisce nel fuso mostrato accanto al campo, quello del server. [Calendario settimanale](./app/src/pages/schedule/schedule.tsx) · [Comandi del calendario](./app/src/http/gen3.ts)

### Impostazioni

- **Identità del robot.** Qui cambi il nome registrato sul server. Modello, seriale, data di fabbricazione ricavabile dal seriale e cicli di carica aiutano nella diagnostica. [Dati e nome del robot](./app/src/pages/settings/settings.tsx)
- **Preferenze del firmware.** I suoni di sistema hanno un interruttore. Puoi regolare il promemoria del contenitore fra 30 e 150 minuti, del filtro fra 1 e 3 mesi e della spazzola fra 4 e 8 mesi. L’app legge `getPreferences` e manda le modifiche con `setPreferences`. [Opzioni Gen3](./app/src/pages/settings/settings.tsx)
- **Vista Vacuula.** Le schermate ereditate hanno il proprio selettore lingua, tema, unità metriche o imperiali, forma delle celle di mappa e mascotte. La pagina mostra anche la versione del server e i pulsanti per scaricare il certificato e i log. [Impostazioni dell’interfaccia](./app/src/pages/settings/settings.tsx)

### Personalizza

Tocca la tavolozza. **Scuro, Morbido e Chiaro** cambiano le superfici. **Oro, Menta, Giada, Ghiaccio, Iris e Rame** cambiano l’accento. **Compatta** accorcia le spaziature e la scheda del D3. **Animazioni ridotte** riduce il movimento grafico e **Come il dispositivo** segue la preferenza del sistema. [Pannello Personalizza](./app/src/pages/d3/customize.tsx)

La scorciatoia di Casa può aprire **Rave**, **Mappa** o **Brani**, oppure si può togliere. Il **Nome nell’app** compare nella testata, fino a 28 caratteri. Sul telefono la navigazione è in basso, su schermi larghi è di lato. Il manifest permette al browser di usare l’icona quando aggiungi il pannello alla schermata Home. Nome del pannello, aspetto, volume e scorciatoia sono preferenze del singolo browser o della sua WebView. [Preferenze locali](./app/src/pages/d3/preferences.ts) · [Manifest](./app/public/manifest-d3.webmanifest)

### Videocamera

**Apri video** mostra un flusso MJPEG di una videocamera separata che il telefono può raggiungere. Il campo accetta HTTP o HTTPS, un IPv4 privato e URL privi di credenziali incorporate. Il browser chiede il flusso direttamente alla videocamera. **Chiudi video** rimuove il flusso dalla pagina. La pianta del D3 viene dal laser. [Vista video](./app/src/pages/d3/camera.tsx)

## API principali

Le operazioni sul D3 hanno prefisso `/api/robot/{serial}`. La tabella usa percorsi relativi a quel prefisso. [Route HTTP](./server/src/vacuula_server/handlers/route_matcher.py)

| Operazione | Metodo e percorso |
| --- | --- |
| Stato, pulizia, find-me, confini, calendario e preferenze firmware | `POST /command`, con il comando Gen3 nel JSON |
| Eventi del robot | `GET /connect` |
| Piante e pulizie | `GET /maps`, `GET /maps/{id}`, `GET /runs`, `GET /run/{id}` |
| Gestione pianta Gen3 | `POST /maps/{id}` aggiorna nome e stato. `DELETE /maps/{id}` rimuove dall’elenco. `PUT /maps/{id}` la ripristina. |
| Sessione guida, direzione e arresto | `POST /drive/session`, `POST /drive/command`, `POST /drive/stop` |
| Libreria e singola clip | `GET /audio`, `POST /audio`, `GET /audio/{id}`, `DELETE /audio/{id}` |
| Riproduzione, voce e stop | `POST /audio/{id}/play`, `POST /audio/speak`, `POST /audio/stop` |
| Rave | `POST /rave/start`, `POST /rave/stop` |

Per diagnosi e configurazione, il server espone `/api/server`, `/api/robots`, `/api/events`, `/api/cert`, `/api/log` e `/api/log/full`. La rinomina del robot usa `POST /api/robot/{serial}`. [Route del server](./server/src/vacuula_server/handlers/route_matcher.py)

## Sicurezza e privacy

- **LAN.** Chi raggiunge la porta HTTP può usare pannello e API senza un login. Limita l’accesso dal firewall ai dispositivi o alle reti fidate. Lascia chiuse le porte WAN del router per la dashboard, Gen3, l’inoltro Pico e SSH. [Server di rete](./scripts/Start-Vacuula.ps1)
- **Browser.** Il router applica intestazioni CORS permissive. Comandi Gen3 e handler di guida, audio e Rave controllano che l’host di `Origin`, quando presente, coincida con `Host`. I corpi JSON dei controlli dedicati hanno un limite di 1 KiB e controlli di tipo. [Router HTTP](./server/src/vacuula_server/handlers/router.py) · [Controlli](./server/src/vacuula_server/handlers/control.py)
- **Robot.** Gen3 usa TLS con compatibilità per firmware datati. Il WebSocket della guida verifica un endpoint IPv4 locale sulla porta prevista e autentica la sessione con HMAC. In modalità Pico, il ponte inoltra i byte del TLS fra D3 e telefono. [TLS Gen3](./server/src/vacuula_server/tls.py) · [Guida Wi-Fi](./server/src/vacuula_server/gen3/manual_drive.py) · [Ponte LAN](./bridge/pico2w/README.md)
- **Chiavi e archivi.** Il ricevitore audio usa una chiave dedicata. Il client verifica rigorosamente la chiave host SSH e disattiva l’inoltro SSH. Gli upload audio hanno limiti di durata e dimensione. Il server estrae gli archivi mappa in un percorso dedicato con il filtro dati di Python. [SSH audio](./server/src/vacuula_server/gen3/speaker.py) · [Upload mappe](./server/src/vacuula_server/gen3/handlers/s3_upload.py)
- **Dati locali.** Su Windows `server/data` contiene SQLite, certificati e chiavi, planimetrie, file audio, configurazione SSH e log. Su Android il server usa l’area privata del pacchetto. Tieni private le copie di backup e ripulisci seriali, indirizzi e planimetrie prima di condividere diagnostica. [Percorsi dati](./server/src/vacuula_server/constants.py) · [File ignorati da Git](./.gitignore)

## Verifica

Dopo la preparazione, la suite copre comandi, upload delle mappe, watchdog, audio, Rave e cache del pannello. Per vedere l’interfaccia con un D3 simulato, esegui `server/tests/ui_fixture.py` e apri `http://127.0.0.1:8061/`. Le schermate del README vengono da una sessione di questo tipo, con una pianta di prova. Il ponte Pico ha superato i test TCP su PC. La verifica con la scheda fisica è ancora da fare. [Test](./server/tests) · [Ponte Pico](./bridge/pico2w/README.md#italiano)

```powershell
& 'server/.venv/Scripts/python.exe' -m unittest discover -s server/tests
```

La build di produzione usa Vite. Il controllo TypeScript completo segnala errori preesistenti nelle schermate ereditate.

Basato su Vacuula e distribuito con licenza AGPL-3.0. [Vacuula](https://github.com/vacuula/vacuula) · [Licenza](./LICENSE)
