# Raspberry Pi Pico 2 W · Ponte LAN / LAN relay

[Italiano](#italiano) · [English](#english) · [D3 di YNA](../../README.md)

## Italiano

Usa un **Raspberry Pi Pico 2 W (SC1633)**, un cavo micro-USB dati per caricarvi il programma e un alimentatore USB da 5 V per lasciarlo acceso. La scheda si collega alla Wi-Fi a 2,4 GHz di casa. Dopo l'associazione, il server gira sul telefono Android e il Pico inoltra il collegamento del D3. Il ponte resta esterno al robot e non richiede saldature. [Scheda Raspberry Pi](https://www.raspberrypi.com/products/raspberry-pi-pico-2/) · [Modello SC1633](https://meloperoelectronics.com/en/products/raspberry-pi-pico-2-w)

### Configurazione

Per l'associazione iniziale, usa un PC che possa accedere alla LAN di casa e alla Wi-Fi temporanea del D3 durante i passaggi dell'installer.

1. Nell'app Android standard di **D3 di YNA**, versione 0.1.2 o successiva, premi **Avvia server**. Usa il ponte se l'app indica l'inoltro da `335` a `8335`. Se l'app avvia direttamente la `335` o la `443` sul telefono, puoi usare l'indirizzo web del telefono nell'installer.
2. Sulla LAN di casa identifica gli IPv4 privati di telefono, D3 e PC dell'installer. Riserva in DHCP gli indirizzi del D3, del telefono e del Pico. Il D3 e il telefono devono poter raggiungere gli altri dispositivi sulla stessa LAN. Le reti ospiti con isolamento dei client impediscono il collegamento.
3. Tenendo premuto **BOOTSEL**, collega il Pico al PC con il cavo dati. Copia il file **UF2 ARM** di MicroPython 1.29 per **Pico 2 W** sull'unità USB che compare. Dopo il riavvio controlla in Gestione dispositivi quale porta COM appartiene alla scheda. [Download MicroPython](https://micropython.org/download/RPI_PICO2_W/)
4. Copia `config.example.py` in `config.py` e imposta `WIFI_SSID`, `WIFI_PASSWORD`, `PHONE_IP`, `ROBOT_IP` e `SETUP_PC_IP`. L'ultimo è l'indirizzo del PC che esegue l'installer. Carica `config.py`, `relay.py` e `main.py` sulla scheda e riavviala. Puoi usare [Thonny](https://thonny.org/) con l'interprete MicroPython per Pico, oppure il comando sotto dalla cartella `bridge/pico2w` con Python già installato. [Guida a mpremote](https://docs.micropython.org/en/v1.29.0/reference/mpremote.html)
5. Leggi l'IPv4 del Pico nell'elenco DHCP del router o nella console seriale. Con il server Android attivo, apri dal PC dell'installer `http://IP_DEL_PICO:8050/api/server` e controlla che `gen3_port` valga `335`. Nell'installer Vacuula inserisci **`http://IP_DEL_PICO:8050`** come server e completa l'associazione. Se durante l'associazione cambia l'IPv4 assegnato al D3, correggi `ROBOT_IP` e ricarica la configurazione sul Pico. [Installer Vacuula](https://github.com/vacuula/installer/releases)
6. Quando il robot appare nell'app Android, imposta `SETUP_PC_IP = ""` e ricarica `config.py` per chiudere la porta di associazione. Riavvia il Pico, lascialo alimentato e prova la connessione con il PC spento. Per tornare al server Windows occorre associare il D3 al suo indirizzo.

```powershell
py -m pip install mpremote
# Sostituisci COM5 con la porta del Pico.
py -m mpremote connect COM5 fs cp config.py relay.py main.py :
py -m mpremote connect COM5 reset
```

### Porte e limiti

| Sorgente | Pico | Telefono | Quando |
| --- | --- | --- | --- |
| `ROBOT_IP` | TCP `335` | TCP `8335` | Collegamento Gen3 del D3 |
| `SETUP_PC_IP` | TCP `8050` | TCP `8050` | Solo durante l'associazione |

Il Pico inoltra i byte TCP in entrambe le direzioni senza terminare TLS. Il telefono conserva certificato, dati e logica del server. Il ponte limita le connessioni concorrenti a sei, scarta i client con IPv4 diverso da quello configurato e chiude le sessioni se cambia la connessione Wi-Fi. Usa una LAN fidata. L'elenco degli IP limita l'accesso e il TLS Gen3 resta fra D3 e telefono. La porta web di associazione usa HTTP. Lascia disattivati gli inoltri da Internet sul router e mantieni privato il file `config.py`, che contiene la password Wi-Fi.

Su Android sono disponibili pulizia, mappe, guida, cronologia e programmazione. Audio personalizzato, voce e Rave richiedono il server Windows. L'inoltro TCP è stato verificato su PC. La verifica end-to-end con una scheda Pico fisica resta da fare.

## English

Use a **Raspberry Pi Pico 2 W (SC1633)**, a micro USB data cable to upload the program and a 5 V USB power supply to keep it running. The board joins your home 2.4 GHz Wi-Fi. After pairing, the Android phone hosts the server and the Pico relays the D3 connection. The relay sits outside the robot and requires no soldering. [Raspberry Pi board](https://www.raspberrypi.com/products/raspberry-pi-pico-2/) · [SC1633 model](https://meloperoelectronics.com/en/products/raspberry-pi-pico-2-w)

### Setup

For initial pairing, use a computer that can access your home LAN and the D3's temporary Wi-Fi during the installer steps.

1. In the standard **D3 di YNA** Android app version 0.1.2 or later, select **Avvia server**. Use the relay when the app shows forwarding from `335` to `8335`. If it starts on `335` or `443` on the phone, use the phone's web address in the installer.
2. Find the private IPv4 addresses of the phone, D3 and setup computer on your home LAN. Reserve the D3, phone and Pico addresses in DHCP. The D3 and phone must be able to reach the other devices on the same LAN. Guest networks with client isolation block the connection.
3. Hold **BOOTSEL** while plugging the Pico into a PC with the data cable. Copy the MicroPython 1.29 **ARM UF2** for **Pico 2 W** to the USB drive that appears. After it restarts, look up the board's COM port in Device Manager. [MicroPython download](https://micropython.org/download/RPI_PICO2_W/)
4. Copy `config.example.py` to `config.py` and set `WIFI_SSID`, `WIFI_PASSWORD`, `PHONE_IP`, `ROBOT_IP` and `SETUP_PC_IP`. The last setting is the address of the computer running the installer. Upload `config.py`, `relay.py` and `main.py` to the board and restart it. Use [Thonny](https://thonny.org/) with its MicroPython interpreter for Pico or run the commands above from `bridge/pico2w` with Python installed. [mpremote guide](https://docs.micropython.org/en/v1.29.0/reference/mpremote.html)
5. Find the Pico's IPv4 address in your router's DHCP list or the serial console. With the Android server running, open `http://PICO_IP:8050/api/server` from the setup computer and check that `gen3_port` is `335`. In the Vacuula installer, enter **`http://PICO_IP:8050`** as the server and complete pairing. If pairing assigns a different IPv4 address to the robot, update `ROBOT_IP` and upload the new configuration to the Pico. [Vacuula installer](https://github.com/vacuula/installer/releases)
6. When the robot appears in the Android app, set `SETUP_PC_IP = ""` and upload `config.py` again to close the pairing port. Restart the Pico, leave it powered and check the connection with the PC off. To return to the Windows server, pair the D3 with its address again.

### Ports and limits

| Source | Pico | Phone | Use |
| --- | --- | --- | --- |
| `ROBOT_IP` | TCP `335` | TCP `8335` | D3 Gen3 connection |
| `SETUP_PC_IP` | TCP `8050` | TCP `8050` | During pairing only |

The Pico forwards TCP bytes both ways without terminating TLS. The phone holds the certificate, data and server logic. The relay caps concurrent connections at six, rejects clients with an IPv4 address other than the configured one, and closes sessions if its Wi-Fi connection changes. Use a trusted LAN. The IP allowlist limits access and Gen3 TLS stays between the D3 and phone. The pairing web port uses HTTP. Keep Internet port forwarding disabled on the router and keep `config.py` private because it holds the Wi-Fi password.

Android supports cleaning, maps, driving, history and schedules. Custom audio, speech and Rave require the Windows server. TCP forwarding was checked on a PC. End-to-end testing with a physical Pico board is pending.
