<p align="center">
  <img src="./app/public/icons/icon-d3-192.png" width="88" height="88" alt="">
</p>
<h1 align="center">D3 di YNA</h1>
<p align="center">Controllo locale per Neato D3 · Local controls for Neato D3</p>
<p align="center">
  <a href="./README-D3.md">Guida tecnica in italiano</a> · <a href="./README-D3.en.md">English technical guide</a>
</p>

<p align="center">
  <a href="./docs/screenshots/casa.webp"><img src="./docs/screenshots/casa.webp" width="230" alt="Casa, con lo stato del D3 e il tasto Avvia pulizia"></a>
  <a href="./docs/screenshots/guida.webp"><img src="./docs/screenshots/guida.webp" width="230" alt="Guida manuale, con il joystick touch e il profilo Eco"></a>
  <a href="./docs/screenshots/rave.webp"><img src="./docs/screenshots/rave.webp" width="230" alt="Audio, con i controlli del volume e la modalità Rave"></a>
</p>

<p align="center"><sub>Schermate con D3 simulato · Screenshots with a simulated D3</sub></p>

## Italiano

App web per pulizia, mappe, guida con joystick, programmazione e audio sull’altoparlante originale del D3. La modalità **Rave** può riprodurre un brano intero oppure abbinarlo a voce e movimento.

L'icona della tavolozza apre **Personalizza**, con temi, colori, densità, animazioni e scorciatoia in Casa. [Preferenze e altre funzioni](./README-D3.md#altro)

Su Windows apri `D3-di-YNA.cmd` e premi **Avvia server**. Il primo avvio prepara tutto il necessario per mostrare il pannello. Puoi attivare **Avvia all'accesso a Windows** e usare dal telefono l'indirizzo che compare nella finestra. [Avvio su Windows](./README-D3.md#avvio-su-windows)

L’app Android può ospitare il server. Se mostra la porta `8335`, puoi usare un **Raspberry Pi Pico 2 W** come ponte sulla rete di casa e tenere spento il PC dopo l'associazione. [Requisiti Android](./README-D3.md#anteprima-android) · [Guida al ponte Pico](./bridge/pico2w/README.md#italiano)

Il pannello usa HTTP senza login nella configurazione standard. Tienilo su una rete fidata e proteggi le chiavi e le mappe salvate sul PC. [Sicurezza e privacy](./README-D3.md#sicurezza-e-privacy)

## English

A web app for cleaning, maps, joystick driving, schedules and playback through the D3’s original speaker. **Rave** can play a full track on its own or combine it with speech and movement.

The palette icon opens **Personalizza** for themes, colours, density, motion and the Home shortcut. [Preferences and more options](./README-D3.en.md#more-options)

On Windows, open `D3-di-YNA.cmd` and select **Avvia server**. It sets up everything needed for the dashboard on the first launch. You can enable **Avvia all'accesso a Windows** and use the address shown in the launcher from your phone. [Windows setup](./README-D3.en.md#windows-setup)

The Android app can host the server. If it shows port `8335`, a **Raspberry Pi Pico 2 W** can relay the robot's connection on your home network while the PC is off after pairing. [Android requirements](./README-D3.en.md#android-preview) · [Pico relay guide](./bridge/pico2w/README.md#english)

The default dashboard uses HTTP without a login. Keep it on a trusted network and protect the keys and maps stored on the PC. [Security and privacy](./README-D3.en.md#security-and-privacy)

## Crediti · Credits

Basato su Vacuula e distribuito con licenza AGPL-3.0. Based on Vacuula and distributed under the AGPL-3.0. [Vacuula](https://github.com/vacuula/vacuula) · [AGPL-3.0](./LICENSE)

Tipografia · Typeface [Geist](https://github.com/vercel/geist-font) · [SIL Open Font License](./app/public/fonts/OFL-Geist.txt)
