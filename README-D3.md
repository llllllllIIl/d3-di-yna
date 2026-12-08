# D3 di YNA · Guida tecnica

[Pagina del progetto](./README.md) · [English technical guide](./README-D3.en.md)

## Avvio su Windows

1. Clona il repository o estrai lo ZIP in una cartella scrivibile. Apri **D3-di-YNA.cmd** e premi **Avvia server**. Se Windows mostra più indirizzi, scegli quello Ethernet o Wi-Fi della rete del robot.
2. Al primo avvio serve Internet. Il launcher scarica uv e Node.js e verifica i loro archivi con SHA-256. Prepara Python 3.14 e pnpm, installa le dipendenze dai lockfile, crea il certificato locale e il database e compila il pannello. Gli strumenti sono locali al repository e il riavvio riusa la configurazione esistente.
3. Quando compare **Server attivo**, il pannello si apre sul PC. Sul telefono sulla stessa rete apri l'indirizzo mostrato nella finestra, oppure inseriscilo nell'app Android con **Usa il server del PC**.
4. Per la prima associazione, inserisci l'indirizzo del pannello Windows nell'installer Vacuula. L'audio sull'altoparlante originale richiede un ricevitore e una chiave già configurati sul D3. Per MP3 e sintesi vocale valgono i requisiti nelle relative sezioni. [Installer Vacuula](https://github.com/vacuula/installer/releases)

Spunta **Avvia all'accesso a Windows** per avviare il server in background all'accesso del tuo utente, anche se il primo setup è ancora da fare. Il collegamento sta nella cartella Esecuzione automatica del tuo utente e salva l'IPv4 scelto. Togli la spunta per rimuoverlo. Il PC deve essere acceso e l'utente deve aver effettuato l'accesso. Una prenotazione DHCP mantiene stabile l'indirizzo. Se lo cambi, aggiorna il collegamento togliendo la spunta e rimettendola con il nuovo IPv4. [Launcher Windows](./scripts/Launcher-Windows.ps1)

**Apri i log** mostra `.tools/windows`, con i log di avvio manuale e automatico. Se il pannello si apre sul PC e il telefono non lo raggiunge, verifica l'accesso TCP alla `8050` dal telefono e alla `335` dal D3 sul profilo Rete privata del firewall di Windows. `Avvia-Vacuula.cmd -ServerIP <IPv4>` offre l'avvio da terminale. `Avvia-Vacuula.cmd -LocalOnly` usa solo `127.0.0.1`. Usa `Prepara-Vacuula.cmd` per ricompilare il pannello dopo un aggiornamento del codice. [Script di avvio](./scripts/Start-Vacuula.ps1)

## Anteprima Android

L'APK di **D3 di YNA** si installa su telefoni ARM64 con Android 9 o successivo. Con **Usa il server del PC** accedi nella stessa app a pulizia, mappa, guida, audio e Rave tramite il server Windows sulla rete di casa. Se richiesto, inserisci l'indirizzo IPv4 mostrato dal launcher. L'app verifica il server e memorizza l'indirizzo dopo il collegamento. Alle aperture successive carica direttamente il pannello se il server è raggiungibile. Una build con `-PdesktopServer` prova il collegamento già al primo avvio. Il PC deve essere acceso durante l'uso.

Per ospitare il server sul telefono premi **Avvia server**. L'app prova le porte TCP `335` e `443`, la cui disponibilità dipende dal modello, dal kernel e dagli aggiornamenti di sistema. Se entrambe sono indisponibili, avvia il server sulla porta `8335` e mostra l'indirizzo e la porta di destinazione per l'inoltro LAN. Alle accensioni successive riprova per prima la porta usata l'ultima volta. [Compatibilità con le porte riservate](https://github.com/termux/termux-packages/issues/30246)

Al primo avvio l'app crea il database e il certificato nel proprio spazio privato. Per spostare un D3 già associato al PC, esegui una volta l'associazione con l'installer. In modalità diretta usa l'indirizzo e la porta web del telefono. Se l'app indica `8335`, il ponte **Raspberry Pi Pico 2 W** fornisce al robot la porta `335` sulla LAN e inoltra anche la porta web durante l'associazione. In seguito il telefono e il Pico devono restare accesi durante l'uso. [Guida al ponte Pico](./bridge/pico2w/README.md#italiano)

Il pannello Android copre pulizia, mappe, guida, cronologia e programmazione. Audio sull'altoparlante, voce e Rave sono disponibili con la configurazione Windows del progetto.

**Ferma server** chiude il servizio e la sessione del joystick. Se cambia l'indirizzo Wi-Fi, il servizio si arresta e la nuova associazione del robot può richiedere l'indirizzo aggiornato. Usa Android solo su una rete fidata. Il server ascolta sull'IPv4 privata della Wi-Fi.

Per compilare l'APK, usa JDK 17, Gradle 8.13, Android SDK 36 e Python 3.13. Compila prima la web app con `pnpm exec vite build` in `app`, poi esegui dalla radice `gradle -p android -PandroidPython=<percorso-python3.13> assembleDebug`. L'opzione `-PdesktopServer=http://192.168.1.20:8050/` precompila l'indirizzo locale per una build dedicata. Il file viene scritto in `android/build/outputs/apk/debug`. [Progetto Android](./android)

## Architettura e porte

Il browser esegue un frontend React e TypeScript compilato con Vite. Il server Python serve i file da `server/web`, gestisce le API e inoltra al firmware i comandi Neato firmati per il robot associato. Il launcher Windows abilita il servizio Gen3. [Frontend](./app/src/pages/d3/d3.tsx) · [Gestione dei comandi](./server/src/vacuula_server/robot_commands.py)

| Direzione | Porta TCP | Funzione |
| --- | --- | --- |
| Telefono → PC | `8050` | HTTP per interfaccia e API |
| D3 → PC | `335` | TLS per la connessione Gen3 |
| PC → D3 | `8081` | WebSocket Wi-Fi autenticato per la guida |
| PC → D3 | `2222` | SSH per il ricevitore audio configurato |

## Casa e pulizia

La pagina chiede periodicamente `getRobotState` e mostra connessione, batteria, ricarica, stato ed errori del firmware. `availableCommands` stabilisce quali pulsanti siano utilizzabili. **Avvia pulizia** richiede la pulizia della casa con navigazione normale. **Pausa**, **Riprendi**, **Ferma** e **Torna alla base** inviano i corrispondenti comandi Gen3. Gli avvisi aiutano a riconoscere un contenitore assente o una spazzola bloccata. [Controlli Casa](./app/src/pages/d3/d3.tsx)

**Eco** e **Turbo** selezionano la modalità di aspirazione usata dalla prossima pulizia, dalla guida o dal Rave. La selezione è salvata nel browser. Il firmware gestisce la velocità delle ruote. [Profili](./app/src/utils/modes.ts)

## Mappa e scansione

**Scansiona stanza** invia `startPersistentMapExploration` quando il D3 è connesso, inattivo, sulla base e senza errori. Il laser del robot produce la pianta. Il salvataggio dipende dal completamento dell'esplorazione, dal ritorno alla base e dal caricamento del file sul PC. La durata dipende dalla stanza e dal percorso. [Comandi e stato scansione](./app/src/pages/d3/d3.tsx)

**Mappa** preferisce la pianta attiva. Se l'elenco delle piante è vuoto, cerca la più recente contrassegnata come valida nella cronologia. Il browser decodifica i dati compressi RLE e disegna la pianta su canvas. **Aggiorna** ricarica i dati e **Gestisci** apre gli strumenti per le piante salvate, le zone di pulizia e le linee di esclusione disponibili per il robot. [Anteprima mappa](./app/src/pages/map/savedGen3Map.tsx) · [Gestione mappe](./app/src/pages/map/map.tsx)

## Guida manuale

**Apri guida** richiede un D3 connesso, inattivo, senza errori, fuori base e fuori carica. Il PC chiede al robot i dati della guida e apre il WebSocket con la chiave di associazione. Una sola sessione per robot può comandare il joystick. Il touch seleziona avanti, indietro, rotazioni e curve. I tasti freccia coprono avanti, indietro e rotazioni. [Joystick](./app/src/pages/control/control.tsx) · [Sessione di guida](./server/src/vacuula_server/gen3/manual_drive.py)

Durante la pressione, il browser rinnova il comando ogni 200 ms. Il server verifica il token di sessione e l'ordine dei comandi. Al rilascio, il browser invia lo stop. Perdita di focus, pagina nascosta o cambio di schermata chiudono la sessione. Se il rinnovo manca per 800 ms, il watchdog del server tenta lo stop e chiude il socket. Una sessione ferma scade dopo 20 secondi senza attività. Usa la guida in uno spazio libero e, se il D3 rimane in movimento dopo la perdita di connessione, arrestalo dal pulsante fisico. [Watchdog e chiusura](./server/src/vacuula_server/gen3/manual_drive.py)

## Brani e altoparlante originale

**Brani** accetta WAV PCM a 16 bit, mono o stereo, da 8 a 48 kHz. Gli MP3 vengono decodificati da FFmpeg sul PC. Ogni caricamento è limitato a 6 MiB e 30 secondi, con un massimo di 50 clip per robot. I file oltre la durata consentita vengono rifiutati. [Libreria audio](./server/src/vacuula_server/audio_library.py)

Per la riproduzione, il PC converte il WAV in PCM mono a 44,1 kHz e lo trasferisce al ricevitore via SSH. Il robot lo riproduce dal suo altoparlante. La riproduzione è serializzata per robot e il server controlla il conteggio dei byte ricevuti e l'esito del lettore. Il volume da 0 a 100 si salva nel browser. Durante la riproduzione, **Ferma audio** è disponibile da ogni scheda. Sul PC servono il client OpenSSH, la configurazione verificata del ricevitore, la chiave dedicata e la chiave host del D3. [Riproduzione](./server/src/vacuula_server/gen3/speaker.py) · [Ricevitore](./scripts/d3_audio_receive.sh)

## Voce

**Voce** accetta fino a 140 caratteri. Windows `System.Speech` usa la prima voce desktop italiana abilitata per generare il WAV sul PC e inviarlo allo stesso altoparlante. La disponibilità è visibile nell'app. I testi vengono elaborati in locale. [Sintesi vocale](./server/src/vacuula_server/gen3/speech.py)

## Rave

**Solo brano** riproduce tutta la traccia predisposta. Con **Avvia rave**, il server chiede al D3 fermo e fuori base di ruotare durante l'introduzione vocale. Poi chiude la guida, aspetta che il robot sia inattivo e richiede la pulizia all'inizio della prima porzione della traccia. Durante un Rave con movimento, il server blocca i comandi che cambierebbero il programma. La centralina del D3 gestisce il movimento effettivo, la velocità e le spie. [Sequenza Rave](./server/src/vacuula_server/gen3/rave.py) · [Coordinamento dei comandi](./server/src/vacuula_server/handlers/app.py)

La barra mostra la parte in corso e offre **Ferma rave** o **Ferma brano**. Tornare a Casa lascia visibile il comando. Allo stop, a fine brano o in caso di errore, il server chiude la riproduzione residua e, se aveva chiesto la pulizia, invia anche `stopCleaning`. L'app segnala quando l'arresto della pulizia resta da confermare. [Arresto e pulizia delle risorse](./server/src/vacuula_server/gen3/rave.py)

Per preparare una traccia intera, installa FFmpeg nel `PATH` ed esegui il comando dalla cartella del repository. Lo script divide il file in WAV di massimo 25 secondi e genera l'indice in `server/data/rave`. Un brano da 4:30 genera 11 parti. [Preparazione della traccia](./scripts/prepare_rave.py)

```powershell
& 'server/.venv/Scripts/python.exe' 'scripts/prepare_rave.py' 'C:/Musica/brano.mp3'
```

## Altro

| Voce | Funzionamento |
| --- | --- |
| **Personalizza** | Nome nell'app, tre temi, sei colori, densità, animazioni e scorciatoia in Casa. |
| **Cronologia** | Mostra data, durata, area e stato delle pulizie archiviate sul PC. Le mappe recuperabili possono essere ripristinate. |
| **Programmazione** | Legge e aggiorna gli eventi settimanali del robot con giorno, ora, profilo e zona se disponibile. La pagina mostra il fuso orario del server. |
| **Impostazioni** | Informazioni sul robot, nome registrato sul server, suoni di sistema e promemoria per contenitore, filtro e spazzola. |
| **Pulizia avanzata** | Seleziona casa, area rettangolare o mappa e zona quando disponibili. Espone i profili di navigazione del firmware e il suono di localizzazione. |
| **Videocamera** | Mostra un flusso MJPEG di una videocamera separata. Il browser accetta URL HTTP o HTTPS con IPv4 privata e senza credenziali nell'URL, poi apre il flusso direttamente. |

La vista mappa legge il laser del D3. La vista video richiede una videocamera raggiungibile dal telefono. [Sezioni dell'app](./app/src/pages/d3/d3.tsx) · [Vista video](./app/src/pages/d3/camera.tsx)

Apri **Personalizza** dall'icona della tavolozza o da **Altro**. Il menu è in basso sul cellulare e laterale su schermi larghi. La vista **Compatta** riduce spaziature e altezza della scheda del D3 mantenendo le dimensioni dei comandi touch. **Come il dispositivo** segue la preferenza di movimento del sistema. Con **Ridotte** puoi fermare le animazioni dell'interfaccia anche quando il sistema le consente. Nome, aspetto e scorciatoia restano nel browser o nella WebView Android che li ha salvati. [Impostazioni dell'interfaccia](./app/src/pages/d3/customize.tsx) · [Preferenze locali](./app/src/pages/d3/preferences.ts)

## API principali

Le operazioni sul robot hanno prefisso `/api/robot/{serial}`. I percorsi sotto sono relativi a quel prefisso. [Route HTTP](./server/src/vacuula_server/handlers/route_matcher.py)

| Operazione | Metodo e percorso |
| --- | --- |
| Stato e comandi di pulizia Gen3 | `POST /command` |
| Mappe e cronologia | `GET /maps`, `GET /maps/{id}`, `GET /runs` |
| Apertura, direzione e chiusura joystick | `POST /drive/session`, `POST /drive/command`, `POST /drive/stop` |
| Stato e caricamento audio | `GET /audio`, `POST /audio` |
| Riproduci, pronuncia e ferma | `POST /audio/{id}/play`, `POST /audio/speak`, `POST /audio/stop` |
| Avvio e stop Rave | `POST /rave/start`, `POST /rave/stop` |

## Sicurezza e privacy

- **Accesso dalla LAN.** Nella configurazione standard il pannello HTTP e le sue API sono accessibili senza login ai client che raggiungono il PC. Usa un'interfaccia di rete fidata e regole firewall limitate a dispositivi o sottoreti autorizzati. Evita il port forwarding verso Internet, anche per la porta Gen3 e il ricevitore audio.
- **Richieste del browser.** Il router applica intestazioni CORS permissive. Per comandi Gen3, guida, audio e Rave, i singoli handler controllano che l'host di `Origin`, quando presente, coincida con `Host`. Il limite di 1 KiB e la validazione dei tipi sono applicati ai corpi JSON degli handler di controllo. La rete e il firewall stabiliscono chi può raggiungerli. [Router HTTP](./server/src/vacuula_server/handlers/router.py) · [Handler di controllo](./server/src/vacuula_server/handlers/control.py)
- **Collegamento al robot.** La porta Gen3 usa TLS con compatibilità per firmware datati. Il WebSocket della guida verifica un endpoint IPv4 locale su una porta prevista e usa una firma HMAC con la chiave di associazione. Questi collegamenti vanno mantenuti sulla LAN fidata. [TLS Gen3](./server/src/vacuula_server/tls.py) · [Guida Wi-Fi](./server/src/vacuula_server/gen3/manual_drive.py)
- **Chiave audio.** Il client verifica rigorosamente la chiave host del D3 e usa un'identità SSH dedicata senza inoltro. Il ricevitore accetta soltanto i comandi previsti di stato, riproduzione e arresto. Le opzioni di compatibilità con SSH datato sono applicate a questa connessione audio. Conserva la chiave privata con accesso limitato al tuo utente Windows. [Trasporto audio](./server/src/vacuula_server/gen3/speaker.py) · [Protezione della chiave](./scripts/Protect-D3AudioKey.ps1)
- **File e risorse.** Gli upload audio hanno limiti di dimensione e durata. File e cartelle audio usano identificativi generati dal server. Gli archivi di mappa vengono estratti con il filtro dati di Python in un percorso dedicato. [Libreria audio](./server/src/vacuula_server/audio_library.py) · [Upload mappe](./server/src/vacuula_server/gen3/handlers/s3_upload.py)
- **Dati sul PC.** Conserva `server/data` in locale e proteggi anche le copie di backup. Contiene `vacuula.db`, certificati e chiavi in `ssl`, dati di mappa e diagnostica in `uploads`, audio in `audio` e `rave`, configurazione del ricevitore in `robot_audio` e log del server. Git ignora questa cartella. Evita di condividere planimetrie, file di log e chiavi quando chiedi assistenza. [Percorsi dati](./server/src/vacuula_server/constants.py) · [File ignorati](./.gitignore)

## Verifica

Dopo la preparazione, esegui i test dal repository. La suite copre comandi, upload delle mappe, sessioni e watchdog di guida, conversione audio e arresto di Rave. Per verificare l'interfaccia senza comandare un robot, `server/tests/ui_fixture.py` serve il bundle su `127.0.0.1:8061` con un D3 simulato. [Test](./server/tests)

```powershell
& 'server/.venv/Scripts/python.exe' -m unittest discover -s server/tests
```

La build di produzione usa Vite. Il controllo TypeScript completo segnala ancora errori preesistenti fuori dai componenti modificati.

Basato su Vacuula e distribuito con licenza AGPL-3.0. [Vacuula](https://github.com/vacuula/vacuula) · [Licenza](./LICENSE)
