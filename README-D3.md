# D3 di Luca

App web per comandare un Neato D3 dalla rete di casa. Gira su un PC Windows e si usa dal browser del telefono.

## Avvio su Windows

1. Installa Python 3.14, Node.js e pnpm. La build è stata verificata con Node.js 26 e pnpm 11. I comandi `python` e `pnpm` devono essere disponibili nel terminale.
2. Clona il repository ed esegui `Prepara-Vacuula.cmd`. Il comando prepara l'ambiente Python, il database, il certificato e la web app.
3. Esegui `Avvia-Vacuula.cmd` e apri sul telefono l'indirizzo che compare nel terminale. Il telefono e il robot devono poter raggiungere il PC sulla rete locale. La porta **8050** serve la web app e la **335** gestisce la connessione del D3.
4. Per un D3 da associare, esegui la procedura con l'indirizzo del PC usando l'[installer ufficiale di Vacuula](https://github.com/vacuula/installer/releases).

Se Windows ha più schede di rete attive, passa l'IPv4 della rete di casa a `scripts/Start-Vacuula.ps1` con `-ServerIP`. Dal browser del telefono puoi aggiungere l'app alla schermata Home. Il PC deve restare acceso durante l'uso.

## Controlli

- **Casa** mostra stato e batteria, avvia la pulizia e offre arresto e ritorno alla base quando il robot li accetta.
- **Mappa** avvia la scansione dalla base e mostra anche l'ultima pianta salvata nella cronologia.
- **Guida** apre il joystick touch. Eco e Turbo cambiano la potenza di aspirazione. Il firmware gestisce la velocità delle ruote.
- **Audio** riproduce i brani e la voce sull'altoparlante originale. Include Rave, con una frase, una sequenza di movimenti e il brano configurato.
- **Altro** contiene la personalizzazione del nome, del colore e del tema, oltre alla vista per un flusso MJPEG di una videocamera separata.

## Audio e dati locali

La riproduzione richiede il ricevitore audio configurato sul D3 e la relativa configurazione con chiave e identificazione SSH in `server/data`. Il sorgente del ricevitore è in [`scripts/d3_audio_receive.sh`](./scripts/d3_audio_receive.sh). FFmpeg nel `PATH` serve per la conversione degli MP3. La sintesi usa una voce desktop italiana di Windows.

Per preparare il brano intero di Rave, indica un tuo file al comando seguente. Eseguilo in PowerShell dalla cartella del repository.

```powershell
& 'server/.venv/Scripts/python.exe' 'scripts/prepare_rave.py' 'C:/Musica/brano.mp3'
```

Conserva una copia locale di `server/data` per ripristinare associazione, mappe, libreria audio e chiavi dopo una reinstallazione. Il nome, l'aspetto e il volume si salvano nel browser.

## Verifica

```powershell
& 'server/.venv/Scripts/python.exe' -m unittest discover -s server/tests
```

Lo script di preparazione usa la build di produzione Vite. Il controllo TypeScript completo segnala ancora errori preesistenti nelle altre sezioni dell'app.

Basato su [Vacuula](https://github.com/vacuula/vacuula) e distribuito con la stessa [licenza AGPL-3.0](./LICENSE).
