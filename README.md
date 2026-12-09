<img align="right" src="./app/public/icons/icon-d3-192.png" width="72" alt="Marchio D3 di YNA">

# D3 di YNA

Ho messo il tasto **Rave** accanto ai comandi di pulizia. Gli fai dire due parole, il D3 prova a girare su sé stesso e poi parte il brano dal suo altoparlante. Nei giorni tranquilli lo mando a pulire dal telefono. Il server gira sulla rete di casa.

Per il **Neato Botvac D3 Connected**. Di **YNA**, a partire da Vacuula.

[Guida tecnica in italiano](./README-D3.md) · [English technical guide](./README-D3.en.md)

<p align="center">
  <a href="./docs/screenshots/casa.webp"><img src="./docs/screenshots/casa.webp" width="214" alt="Casa con batteria, stato del D3 e comandi di pulizia"></a>
  <a href="./docs/screenshots/mappa.webp"><img src="./docs/screenshots/mappa.webp" width="214" alt="Pianta salvata e comandi della mappa"></a>
  <a href="./docs/screenshots/rave.webp"><img src="./docs/screenshots/rave.webp" width="214" alt="Rave in corso, con la parte del brano e il pulsante di arresto"></a>
</p>

Schermate dell’app con un D3 simulato. [Joystick touch](./docs/screenshots/guida.webp) · [Personalizza in tema chiaro](./docs/screenshots/personalizza.webp) · [Pannello su PC](./docs/screenshots/desktop.webp)

## Cosa ci fai

- **Pulizia e base.** Avvio, pausa, ripresa, stop e rientro. Scegli Eco o Turbo. Da Pulizia avanzata puoi indicare un rettangolo o una zona, se il D3 la rende disponibile. [Comandi nativi e aspirazione](./README-D3.md#casa-e-pulizia)
- **Mappa della casa.** Avvii l’esplorazione dalla base. Il laser del D3 produce la pianta, il server la conserva e il browser la disegna. Da Gestisci puoi lavorare su zone e linee di esclusione. [Come si salva e si usa una mappa](./README-D3.md#mappa-e-scansione)
- **Cronologia, orari e manutenzione.** Rivedi le pulizie, imposti i giorni della settimana e regoli i promemoria di contenitore, filtro e spazzola. [Cronologia, programmazione e impostazioni](./README-D3.md#altro)
- **Joystick.** Guida con il pollice, rilascia per fermarti. Su PC puoi usare le frecce. [Guida e arresto di sicurezza](./README-D3.md#guida-manuale)
- **Altoparlante originale.** Carica una clip, scrivi una frase in italiano oppure fai partire un brano intero. Il Rave con movimento abbina intro, rotazione e pulizia. Serve il ricevitore audio configurato sul D3. [Brani](./README-D3.md#brani-e-altoparlante-originale) · [Voce](./README-D3.md#voce) · [Sequenza Rave](./README-D3.md#rave)
- **Pannello tuo.** Cambia nome, tema, colore, densità, animazioni e scorciatoia di Casa. La vista video apre il flusso MJPEG di una videocamera separata sulla LAN. [Personalizza](./README-D3.md#personalizza) · [Videocamera](./README-D3.md#videocamera)

## Da dove parti

| Vuoi usare… | Cosa aprire |
| --- | --- |
| **Windows come server** | `D3-di-YNA.cmd` → **Avvia server**. Il primo avvio prepara l’ambiente. Puoi attivare l’avvio all’accesso a Windows. [Guida Windows](./README-D3.md#avvio-su-windows) |
| **Il telefono come telecomando** | Apri nel browser l’indirizzo del PC, oppure usa **Usa il server del PC** nell’APK. [Modalità client Android](./README-D3.md#anteprima-android) |
| **Android come server, a PC spento** | Premi **Avvia server** nell’APK. Se compare `8335`, il Pico 2 W può fornire al D3 la porta `335` sulla LAN. [Guida al ponte](./bridge/pico2w/README.md#italiano) |

Per la prima associazione si usa l’installer Vacuula. Per l’audio personalizzato, la voce e il Rave si usa il server Windows con l’hardware audio del D3. Chi raggiunge la porta web può usare il pannello e le sue API. Tienilo sulla LAN di casa. [Installer Vacuula](https://github.com/vacuula/installer/releases) · [Sicurezza e dati](./README-D3.md#sicurezza-e-privacy)

## English

I put a **Rave** button next to the cleaning controls. The D3 speaks, attempts a turn and plays the track through its own speaker. For everyday use, it’s a local dashboard for cleaning, laser maps, schedules, maintenance and touch driving.

Start the server with `D3-di-YNA.cmd` on Windows. The Android app can use that server or host Vacuula itself. If Android falls back to port `8335`, a Pico 2 W can relay the robot’s connection on your home LAN. Custom speaker audio, speech and Rave use the Windows setup. [Full English guide](./README-D3.en.md) · [Pico 2 W setup](./bridge/pico2w/README.md#english)

## Crediti · Credits

**D3 di YNA** parte da Vacuula ed è distribuito con licenza AGPL-3.0. Based on Vacuula and distributed under the AGPL-3.0. [Vacuula](https://github.com/vacuula/vacuula) · [AGPL-3.0](./LICENSE)

Tipografia · Typeface [Geist](https://github.com/vercel/geist-font) · [SIL Open Font License](./app/public/fonts/OFL-Geist.txt)
