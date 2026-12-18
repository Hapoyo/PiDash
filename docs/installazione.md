# pi-dash — Installazione

Versione 2.0.0 · 2026-12-18

Guida passo passo per chi è nuovo del Raspberry Pi. Si lavora dal PC Windows: il Raspberry non
ha bisogno di monitor né di tastiera ("headless"). Le parti in `grassetto monospazio` si scrivono
esattamente così; `mario` e `dashboard` sono esempi di nome utente e nome del Raspberry.

## 0. Prima di iniziare

### 0.1 Materiale
| Voce | Dato |
|---|---|
| Scheda | Raspberry Pi 3 Model B |
| microSD | da 16 a 32 GB, classe A1 (va bene anche 8 GB) |
| Alimentatore | micro-USB 5,1 V 2,5 A (quello ufficiale del Pi 3); uno più debole causa blocchi |
| Lettore SD | nel PC o adattatore USB |
| Rete | Wi-Fi a 2,4 GHz (il Pi 3 Model B non vede le reti a 5 GHz) o cavo Ethernet |
| Schermo | 3,5" SPI 480×320, ILI9486 + touch XPT2046 |
| PC | Windows 10 o 11 |

### 0.2 Parole che incontrerai
| Termine | Significato |
|---|---|
| Terminale / PowerShell | finestra dove si scrivono i comandi; Invio li esegue |
| SSH | collegamento al terminale del Raspberry dal PC, attraverso la rete |
| `sudo` | esegue il comando come amministratore; può chiedere la password |
| `~` | la cartella personale sul Raspberry (`/home/mario`) |
| Prompt | la riga che aspetta un comando: `mario@dashboard:~ $` = sei sul Raspberry |
| `nano` | editor di testo nel terminale: frecce per muoversi, Ctrl+O e Invio salva, Ctrl+X esce |

Regole utili:
- Copia e incolla: in PowerShell il tasto destro del mouse incolla. Un comando alla volta.
- Le password nel terminale **non si vedono** mentre le scrivi: scrivile e premi Invio.
- Un comando andato bene di solito non scrive niente; le righe con `error` o `errore` vanno lette.
- Ctrl+C interrompe il programma in esecuzione.

## 1. Preparare la microSD
1. Sul PC scarica e installa **Raspberry Pi Imager** da raspberrypi.com/software.
2. Inserisci la microSD nel PC e apri Imager. Dalla versione 2.0 è una procedura a passi
   (Dispositivo → Sistema operativo → Archiviazione → Personalizzazione → Scrittura):
   1. **Dispositivo**: Raspberry Pi 3.
   2. **Sistema operativo**: Raspberry Pi OS (other) → **Raspberry Pi OS Lite (64-bit)**
      (senza desktop: il dashboard non ne ha bisogno ed è più leggero).
   3. **Archiviazione**: la microSD. Attenzione a non scegliere un altro disco.
3. **Personalizzazione** (da non saltare, serve per lavorare senza monitor):
   | Passo | Cosa inserire |
   |---|---|
   | Hostname | `dashboard` (solo lettere, cifre e trattino) |
   | Localizzazione | Roma: imposta da solo fuso orario Europe/Rome, tastiera e paese del Wi-Fi |
   | Utente | nome (es. `mario`) e password: **annotali**, non esiste più l'utente `pi` |
   | Wi-Fi | nome della rete (SSID, attenzione a maiuscole/minuscole) e password |
   | Accesso remoto | attiva **SSH** con autenticazione a password |
   | Raspberry Pi Connect | lascia spento |
4. Controlla il riepilogo, premi **Scrivi** e conferma: Imager scarica il sistema, lo scrive e lo
   verifica (10–20 minuti). Alla fine estrai la microSD.

## 2. Montare lo schermo
Sempre con il Raspberry **spento e senza alimentazione**.
Lo schermo si innesta sui primi 26 pin del connettore GPIO, dal lato della microSD, con il bordo
dello schermo allineato al bordo della scheda. Controlla che nessun pin resti scoperto a metà fila.

## 3. Primo avvio e collegamento dal PC
1. Inserisci la microSD nel Raspberry e collega l'alimentatore. Il primo avvio dura 2–3 minuti
   e può riavviarsi da solo una volta. Lo schermo 3,5" resta bianco: è normale finché non lo
   configuri (§ 5A).
2. Sul PC: Start → scrivi `PowerShell` → apri **Windows PowerShell**.
3. Collegati:
   ```
   ssh mario@dashboard.local
   ```
   - La prima volta chiede se fidarsi del dispositivo: scrivi `yes` e Invio.
   - Poi la password dell'utente (non si vede mentre scrivi).
   - Il prompt diventa `mario@dashboard:~ $`: da qui in poi i comandi girano sul Raspberry.
4. Aggiorna il sistema (5–15 minuti):
   ```
   sudo apt update && sudo apt full-upgrade -y
   sudo reboot
   ```
   Il riavvio chiude il collegamento: aspetta un minuto e ricollegati con il comando del punto 3.
5. Per uscire da SSH: `exit`.

Se `dashboard.local` non viene trovato: cerca l'indirizzo IP del Raspberry nella pagina del router
(dispositivi collegati, nome `dashboard`) e usa `ssh mario@192.168.1.23` (il tuo numero).

### 3.1 Cambiare rete Wi-Fi o password
Se il router cambia nome o password, o il Raspberry non si collega più, collegalo al router con il
cavo Ethernet, entra con SSH e lancia:

```
cd ~/pi-dash && .venv/bin/python -m dash --wifi
```

Mostra le reti visibili (quelle a 2,4 GHz vanno bene, quelle a 5 GHz no: il Pi 3 non le vede), chiede il
nome della rete (SSID, maiuscole comprese) e la password, **nascosta e da scrivere due volte**.
Poi aggiorna il profilo di quella rete, o lo crea, e si collega: alla fine scrive l'indirizzo IP.
Con `--wifi NOME` il nome è già dato. La password è tenuta da NetworkManager, non finisce in
`config.local.json`, nei log né su GitHub; se serve `sudo` ti chiede la password dell'utente.

**Dallo schermo.** Se il Pi si accende e non si collega al Wi-Fi (capita ogni tanto), non serve spegnerlo e
riaccenderlo: **Impostazioni** → riga sistema → **wi-fi**. Riprova il collegamento già salvato (accende la
radio e fa `nmcli device connect`), senza toccare nome e password; l'esito, con l'indirizzo IP o l'errore, compare
nella riga di stato. Non usa `sudo`: l'utente del dashboard è nel gruppo `netdev` (di serie sul Raspberry Pi OS;
verifica con `groups`). Per cambiare rete o password serve invece il comando sopra.

**Tentativo automatico.** All'avvio, se dopo 30 s il Pi non è collegato, il dashboard riprova da solo (fino a 5
volte, pause crescenti) e lo scrive nella riga di stato delle Impostazioni. Si regola con `wifi.attesa_s`,
`wifi.tentativi` e si spegne con `wifi.auto: false` in `config.local.json`.

La rete si salva anche quando non si vede ancora (router spento): il Pi si collega appena compare.
Se scrivi una password sbagliata il profilo resta salvato e il comando lo dice: rilancialo. Con
cavo e Wi-Fi insieme il cavo ha la precedenza: per provare il Wi-Fi davvero scollega il cavo, aspetta
30 secondi e collegati all'indirizzo che ti ha scritto (`hostname -I`). Il comando funziona anche se
`config.json` è rotto, perché non lo legge.

## 4. Trasferire il progetto dal PC al Raspberry
Il progetto arriva come `pi-dash.zip`. Supponiamo che sia nella cartella Download del PC.

### 4.1 Metodo A: da PowerShell (niente da installare)
1. Apri una **seconda** finestra PowerShell (non collegata al Raspberry) e scrivi:
   ```
   cd $HOME\Downloads
   scp .\pi-dash.zip mario@dashboard.local:~/
   ```
   Chiede la password del Raspberry, poi copia il file.
2. Nella finestra collegata al Raspberry:
   ```
   sudo apt install -y unzip
   unzip pi-dash.zip
   ls pi-dash
   ```
   L'ultimo comando deve elencare `CLAUDE.md`, `config.json`, `dash`, `docs`, `fonts`…

`scp` è già incluso in Windows 10 e 11. Se risponde "comando non riconosciuto": Impostazioni →
App → Funzionalità facoltative → Aggiungi → **Client OpenSSH**.

### 4.2 Metodo B: con finestre e trascinamento (WinSCP o FileZilla)
1. Installa **WinSCP** (winscp.net) e crea una connessione: protocollo **SFTP**, host
   `dashboard.local`, porta 22, nome utente e password del Raspberry.
2. Trascina `pi-dash.zip` nella cartella `/home/mario` a destra. Non nella radice `/`:
   lì scrivere è vietato e compare `Permission denied`.
3. Estrai dal terminale SSH come al punto 2 del metodo A.

### 4.3 Metodo C: direttamente da GitHub (consigliato)
Il Raspberry scarica il progetto da solo, senza passare dal PC. Nel terminale SSH:
```
sudo apt install -y git
git clone -b main https://github.com/Hapoyo/PiDash.git ~/pi-dash
ls ~/pi-dash
```
`-b main` scarica il ramo stabile, quello da cui arrivano gli aggiornamenti. Il progetto finisce in `~/pi-dash` qualunque sia il nome del repository. Se il repository è privato, `git clone`
chiede nome utente e **token** (non la password del sito): si crea su GitHub → Settings →
Developer settings → Personal access tokens.

## 5. Schermo 3,5" SPI (480×320, ILI9486, touch XPT2046)

### 5.1 Hardware
| Voce | Dato |
|---|---|
| Schermo | "3.5inch RPi Display" 480×320, controller ILI9486, touch resistivo XPT2046 (compatibile ADS7846) |
| Pin usati (BCM) | SPI0 (MOSI 10, MISO 9, SCLK 11, CE0 8 display, CE1 7 touch), DC 24, RST 25, IRQ touch 17, retroilluminazione 22 |
| Pin liberi | 27–40 (GPIO 5, 6, 13, 19, 26…) per pulsanti opzionali |

Non usare gli script "LCD-show" del produttore: sostituiscono `config.txt` e i driver. Il kernel di
Raspberry Pi OS ha già il driver (overlay `piscreen`).

### 5.2 Attivare lo schermo
1. Apri il file di configurazione di avvio:
   ```
   sudo nano /boot/firmware/config.txt
   ```
2. Vai in fondo con la freccia giù. Sotto l'ultima riga `[all]` aggiungi:
   ```
   dtparam=spi=on
   dtoverlay=piscreen,drm,speed=18000000
   ```
3. Salva (Ctrl+O, Invio) ed esci (Ctrl+X), poi `sudo reboot`.
4. Dopo il riavvio lo schermo mostra le scritte di avvio. Ricollegati e verifica:
   ```
   cat /sys/class/graphics/fb*/name
   grep -A4 ADS7846 /proc/bus/input/devices
   ```
   Il primo deve contenere `ili9486`, il secondo una riga `Handlers=… eventN`.
   Immagine capovolta: nella riga `dtoverlay` aggiungi `,rotate=90` (il predefinito è 270).

### 5.3 Installare il programma
```
sudo apt install -y python3-venv python3-pil
cd ~/pi-dash
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -r requirements.txt
```
`.venv` è un ambiente Python dedicato al progetto: non tocca il Python del sistema.

### 5.4 Prova e calibrazione del tocco
Il modo più semplice è dallo schermo: **Impostazioni** (l'ingranaggio nella barra delle schede in basso) →
**calibra touch**, poi tocca il centro delle quattro croci arancio, una alla volta. Estremi,
scambio e inversione degli assi vengono calcolati, applicati subito e salvati in
`config.local.json` (§ 5.7). Se i tocchi non sono coerenti compare "calibrazione non riuscita":
basta ripetere. Senza tocchi la calibrazione si annulla da sola dopo 30 s.

Se il tocco è così storto da non riuscire a premere "calibra touch", c'è la procedura a mano:
```
cd ~/pi-dash
.venv/bin/python -m dash -c config.json --touch-debug
```
Il dashboard compare sullo schermo. Ogni tocco scrive nel terminale
`tocco: grezzo x=… y=… (N campioni) → fx, fy`:
1. Tocca l'angolo in alto a sinistra: deve dare circa `0.0, 0.0`; in basso a destra circa `1.0, 1.0`.
2. Assi scambiati → `"swap_xy": true`; destra/sinistra al contrario → `"invert_x": true`;
   alto/basso al contrario → `"invert_y": true`. Si modificano con
   `nano config.local.json`, nella sezione `input` → `touch` (vedi § 5.7).
3. Se i bordi non arrivano a 0/1: annota i valori grezzi minimi e massimi agli angoli e
   scrivili in `x_min`, `x_max`, `y_min`, `y_max`.
4. Ctrl+C per fermare, correggi, riprova.

### 5.5 Avvio automatico all'accensione
```
cd ~/pi-dash
scripts/installa-servizio.sh
sudo systemctl start pi-dash
```
Lo script scrive in `/etc/systemd/system/pi-dash.service` il tuo nome utente e la cartella del
progetto, senza modificare i file del repository. Installa anche `/etc/sudoers.d/pi-dash`, che
permette al dashboard un solo comando da amministratore, `systemctl poweroff`, per il bottone
"spegni" delle Impostazioni.
Controllo: `systemctl status pi-dash` deve dire `active (running)`; `q` per uscire.

**Cursore lampeggiante ("-") o testo della console sullo schermo.** È la console di testo del
Pi, che scrive nello stesso framebuffer del dashboard (di solito una lineetta sul bordo sinistro,
all'altezza dell'ultima riga di testo). Pi-dash la ferma da solo, ma servono i permessi del
servizio; per sicurezza si toglie la console dallo schermo, **una volta**:
```
cd ~/pi-dash
scripts/console-silenziosa.sh
sudo reboot
```
Lo script mette in `cmdline.txt` (copia in `cmdline.txt.pi-dash.bak`) `console=tty3`,
`vt.global_cursor_default=0`, `consoleblank=0`, `loglevel=1`, `logo.nologo` e disattiva il login
sul tty1 (`getty@tty1`). A mano, gli stessi passi: `sudo systemctl disable --now getty@tty1`,
`sudo systemctl mask getty@tty1`, poi `sudo nano /boot/firmware/cmdline.txt` (**una sola riga**:
cambia `console=tty1` in `console=tty3` e aggiungi in fondo, dopo uno spazio,
`vt.global_cursor_default=0 consoleblank=0`) e `sudo reboot`.

**Scritta "Undervoltage detected!" sopra il dashboard.** È un messaggio del kernel, stampato sullo
schermo, che resta finché quelle righe non vengono ridisegnate. Lo toglie lo stesso
`scripts/console-silenziosa.sh` (vale subito, senza riavvio per questa parte). A mano:
```
echo 'kernel.printk = 1 4 1 3' | sudo tee /etc/sysctl.d/99-pi-dash-schermo.conf
sudo sysctl -p /etc/sysctl.d/99-pi-dash-schermo.conf
sudo systemctl restart pi-dash
```
Si nasconde solo la scritta: il messaggio resta in `journalctl -k`, l'avviso del dashboard rimane,
e l'alimentazione va comunque sistemata (§ 5.6).

Se il trattino c'è ancora: aggiorna il servizio (`scripts/installa-servizio.sh`, poi
`sudo systemctl restart pi-dash`) e guarda il registro: `journalctl -u pi-dash -b | grep -i console`.
"console non fermata (...)" vuol dire che manca il permesso (gruppo `tty` o `CAP_SYS_TTY_CONFIG`);
lanciato a mano da SSH il dashboard non ha quel permesso, meglio provarlo dal servizio.
Una striscia gialla o una banda scura sul bordo dello schermo non è software: è il bordo del
pannello o il flat del display.

### 5.6 Le Impostazioni: schede, luminosità, spegnimento
In partenza ci sono home, meteo, sistema e le **Impostazioni** (l'ingranaggio nella barra delle schede in basso,
l'ultima). Dentro, quattro righe:

| Riga | Cosa fa |
|---|---|
| schede | `+ timer`, `+ sveglia`, `+ needle`, `+ github`, `+ terminale`: un tocco aggiunge la scheda; la stessa voce diventa `− timer` e la toglie |
| luminosità | `−` e `+` dal 10 al 100 %, a passi di 10 |
| sistema | `calibra touch` (§ 5.4), `wi-fi` (§ 3.1: riprova il collegamento già salvato) e `spegni`: al primo tocco diventa "conferma", al secondo (entro 4 s) spegne il Raspberry |
| tensione | grafico degli ultimi 48 minuti, una colonna al minuto: grigia se l'alimentazione è rimasta sopra 4,63 V, rosa se è scesa sotto |

Con i pulsanti GPIO: B passa alla scheda seguente dell'elenco, A la aggiunge o la toglie.

Le schede e la luminosità vengono salvati in `config.local.json` (§ 5.7) e tornano al
riavvio; le Impostazioni restano sempre l'ultima scheda e non si possono togliere.

**Luminosità.** Se il pannello espone la retroilluminazione (`ls /sys/class/backlight` non è
vuoto e `max_brightness` è più di 1) si regola il LED vero; sulla maggior parte degli schermi
3,5" il LED è collegato fisso, e allora il dashboard scurisce l'immagine. In fondo alle
Impostazioni c'è scritto quale dei due modi è in uso ("retroilluminazione" o "luce software").

**Spegnimento.** Compare la schermata "spegnimento": dopo circa 20 s, quando il LED verde del
Raspberry smette di lampeggiare, si può staccare l'alimentatore. Lo schermo 3,5" resta acceso
anche a Raspberry spento (prende corrente dal connettore): è normale. Lo spegnimento dallo
schermo richiede la regola installata da `scripts/installa-servizio.sh` (§ 5.5); se manca, in
fondo alle Impostazioni compare "spegni non consentito".

**Tensione di alimentazione.** Il Raspberry Pi 3 non misura i volt in ingresso, ma il suo
rilevatore di sottotensione scatta quando scendono sotto circa 4,63 V (il "fulmine giallo"). Il
dashboard lo legge ogni 5 s. A destra del grafico:

| Scritta | Significato |
|---|---|
| `ok ≥ 4,63 V` | nessun calo da quando il dashboard è partito |
| `cali 2 · 07:31` (ambra) | la tensione è scesa sotto soglia 2 volte, l'ultima alle 07:31 |
| `sotto 4,63 V` (rosa, riquadro che lampeggia) | la tensione è bassa adesso |
| `non misurabile qui` | nel simulatore sul PC |

Mentre la tensione è bassa, la scheda delle Impostazioni diventa rosa con scritto
"tensione bassa", ed è visibile da ogni pagina. Rimedio: alimentatore da 5,1 V 2,5 A e cavo
corto e spesso (i cavi sottili perdono tensione sotto carico).

Le schede elencate sono quelle di `new.tipi` (`timer`, `alarm`, `needle`, `github`, `terminale`).
Se il tuo `config.local.json` ha un suo `new.tipi`, aggiungi `"github"` e `"terminale"` a
quell'elenco per vedere le voci. Le pagine fisse — home, meteo,
sistema — stanno in `pages`: si cambiano dal file, non dal dashboard.

**Se vieni da una versione precedente** e il tuo `config.local.json` contiene `pages`, le
Impostazioni non compaiono: quell'elenco sostituisce quello del progetto. Due rimedi, a scelta:
1. togli tutto il blocco `pages` dal tuo `config.local.json` (`nano ~/pi-dash/config.local.json`):
   riprendi le schede del progetto e aggiungi timer e sveglia dalle Impostazioni;
2. oppure aggiungi la scheda in fondo al tuo elenco: `{"name": "+", "widget": "new"}`.

Poi `sudo systemctl restart pi-dash`. Nel log (`journalctl -u pi-dash -n 20`) l'avviso lo ricorda.

### 5.7 Le tue impostazioni: `config.local.json`
`config.json` arriva da GitHub e viene sostituito a ogni aggiornamento. Le tue modifiche vanno in
`config.local.json`, nella stessa cartella: contiene **solo le voci da cambiare** e prevale su
`config.json`. Non è in Git, quindi gli aggiornamenti non lo toccano. Esempio:
```json
{
  "location": {"mode": "fixed", "name": "Ventotene", "lat": 40.796, "lon": 13.436},
  "alarm": {"alarms": [{"time": "06:30", "days": [0, 1, 2, 3, 4], "enabled": true}]},
  "input": {"touch": {"swap_xy": true, "invert_x": true}}
}
```
Le sezioni si fondono voce per voce; gli elenchi (`alarms`, `pages`, `presets_s`) si sostituiscono
per intero. Dopo una modifica: `sudo systemctl restart pi-dash`. Calibrazione del touch,
schede e luminosità ci finiscono da soli quando li cambi dalle Impostazioni; lo stesso vale per
le sveglie create da Needle, la chiave del bridge Hue (§ 5.10) e il codice della pagina voce
(§ 5.13). Per questo il file nasce con permessi 600 (leggibile solo dal tuo utente): non
copiarlo su GitHub né mandarlo in giro.

### 5.8 Posizione: GPS, Wi-Fi, IP
Con `"mode": "auto"` (quella del progetto) il dashboard prova, in ordine:
1. **GPS**, se c'è un ricevitore: tramite `gpsd` o leggendo direttamente la seriale
   (`/dev/ttyACM0`, `/dev/ttyUSB0`, oppure quella in `location.gps_device`);
2. **reti Wi-Fi vicine**: l'elenco delle reti visibili (`nmcli`) va a
   [BeaconDB](https://beacondb.net), che restituisce la posizione con la precisione di una via.
   Vengono inviati gli identificativi (BSSID) delle reti vicine, non il loro traffico; per non
   usarlo: `"location": {"wifi": false}`;
3. **indirizzo IP**: solo a livello di città, e spesso indica il nodo del provider, non il paese
   vero (per esempio Lavinio invece di Gaeta);
4. le coordinate fisse `name`/`lat`/`lon` (nel progetto: Gaeta).

La home mostra accanto alle coordinate da dove arriva la posizione: `gps`, `wifi` o `ip`. La
posizione si aggiorna insieme al meteo, al più ogni `refresh_h` ore.

Il Raspberry Pi 3 non ha un GPS. Per aggiungerlo basta un ricevitore USB (per esempio con
chip u-blox 7 o 8, 10–15 €):
```
sudo apt install -y gpsd gpsd-clients
cgps     # deve comparire un fix con latitudine e longitudine (serve il cielo aperto)
```
Se non vuoi nessuna ricerca automatica: `"location": {"mode": "fixed"}` in `config.local.json`.

### 5.9 Needle: modello locale per function calling
[Needle](https://github.com/cactus-compute/needle) è un modello da 35 MB che trasforma una frase
("timer 5 minuti") nella chiamata a una funzione (`start_timer_minutes(minutes=5)`). Non è un chatbot: gira
sul Raspberry Pi 3 in circa 2 s a frase, con 75 MB di RAM e senza rete. Le funzioni che conosce
sono in `needle/tools.json`. Il servizio ascolta solo su `127.0.0.1:8090`: non è raggiungibile
dalla rete locale.

1. Scarica il runtime e il modello per Raspberry (ARM 64 bit), una volta sola:
   ```
   python3 -m venv ~/needle-env && ~/needle-env/bin/pip install cactus-needle
   ~/needle-env/bin/needle download linux-arm64 --out ~/needle
   ```
2. Installa e avvia il servizio, come per il dashboard:
   ```
   ~/pi-dash/scripts/installa-needle.sh ~/needle
   ```
   Lo script scrive `/etc/systemd/system/needle.service` con il tuo utente e le cartelle vere,
   abilita l'avvio automatico e riavvia il servizio. Limite di memoria: 300 MB.
3. Prova: `curl -s -X POST localhost:8090/complete -d '{"input":"timer 5 minuti"}'` risponde con
   `function_calls`, `confidence` e i tempi. Controllo: `systemctl status needle`.
4. Nelle Impostazioni tocca `+ needle`: compare la scheda **Needle**, con lo stato del servizio
   (pronto, penso…, offline) e quattro bottoni, uno per frase di `needle.queries`. Il tocco invia
   la frase, la esegue (vedi sotto) e scrive in alto cosa ha fatto; il bot ne mostra l'esito. Con i
   pulsanti GPIO: B sceglie la frase, A la invia.

**Cosa fa il dashboard con la risposta.** Se la confidenza è sufficiente la funzione riconosciuta
viene eseguita, e in alto nella scheda compare cosa è successo (`→ timer 5' avviato`). La soglia
dipende dal danno di un errore: 0,6 (`needle.soglia`) per timer e sveglia, che cambiano qualcosa;
0,35 (`needle.soglia_pagine`) per le funzioni che aprono soltanto una pagina, dove sbagliare costa
un tocco sulla scheda giusta; 0,4 (`needle.soglia_luci`) per le luci, che hanno in più i
controlli del § 5.10. Sotto soglia la scheda scrive "confidenza bassa: non eseguo".

| Funzione | Effetto |
|---|---|
| `start_timer_minutes(minutes)`, `start_timer_seconds(seconds)` | imposta il timer e lo avvia (da 1 s a 180′), sostituendo il tempo in corso; se la pagina Timer non c'è la crea |
| `set_alarm(time)` | sveglia `HH:MM` **ogni giorno**, salvata in `config.local.json`; la stessa ora non si duplica, al massimo 10; se la pagina Sveglia non c'è la crea |
| `open_home`, `open_weather`, `open_timer`, `open_alarm`, `open_system`, `open_settings` | apre quella pagina, se c'è |
| `get_weather(city)` | apre il meteo del luogo del dashboard; per un'altra città serve "meteo <città>" (§ 5.11) |
| `set_weather_city(city)` | solo regole (§ 5.11): meteo di quella città, temporaneo; `city` vuota = luogo del dashboard |
| `lights_on(room)`, `lights_off(room)`, `set_brightness(room, percent)` | luci Philips Hue di una stanza o di tutta la casa: § 5.10 |

Il modello è piccolo (35 MB): copia i numeri della frase senza convertire le unità e capisce
l'italiano solo in parte. Per questo ci sono due funzioni per il timer (minuti e secondi) e una
per pagina, e per questo esiste la soglia: con "timer di 90 secondi" una sola `start_timer(minutes)`
avviava 90 minuti. Le frasi che funzionano meglio sono quelle semplici ("timer 5 minuti", "timer
di 90 secondi", "svegliami alle 6:45", "vai alla home", "apri la pagina sistema"); una frase
incerta non viene eseguita e la scheda lo dice. Dopo un riavvio del servizio (o di `aggiorna.sh`
quando cambiano le funzioni) la scheda resta "offline" per circa 30 secondi: il modello sta partendo.

Non esiste nessuna funzione per spegnere il Raspberry: il modello propone, ma il dashboard esegue
solo questo elenco, controllando gli argomenti. Con `needle.naviga: false` le azioni si eseguono
senza cambiare pagina; con `needle.esegui: false` la scheda torna a mostrare e basta. Le sveglie
create così non si tolgono dallo schermo: si modificano in `config.local.json`.

Per cambiare frasi o indirizzo: sezione `needle` di `config.local.json` (§ 5.7). Per cambiare le
funzioni: `needle/tools.json` (e `dash/azioni.py` per eseguirle), poi
`sudo systemctl restart needle`. Adattare il modello alle proprie frasi (`needle finetune`) si
fa su un PC, non sul Pi.

### 5.10 Luci Philips Hue con Needle
Dopo `+ needle` (§ 5.9) il dashboard può accendere, spegnere e regolare le luci del bridge Hue
nella rete di casa: "accendi il soggiorno", "spegni tutte le luci", "soppalco al 30 per cento".
Il modello dice quale stanza; il bridge risponde in meno di un secondo.

1. **Registra PiDash sul bridge**, una volta sola. Sul Raspberry:
   ```
   cd ~/pi-dash && .venv/bin/python -m dash --hue-registra
   ```
   Premi il grande tasto rotondo del bridge entro 30 secondi. Senza indirizzo cerca il bridge
   tramite `discovery.meethue.com` (il servizio di Signify vede il tuo IP pubblico); per evitarlo:
   `--hue-registra 192.168.1.73`. La chiave va in `config.local.json`, che resta a permessi 600,
   e non viene mai stampata: non è in `config.json`, quindi non finisce su GitHub.
2. Aggiorna il dashboard e il modello: `~/pi-dash/scripts/aggiorna.sh` (le funzioni delle luci
   sono in `needle/tools.json`).
3. Aggiungi le frasi alla scheda, in `config.local.json`, per esempio
   `"needle": {"queries": ["accendi il soggiorno", "spegni tutte le luci", ...]}` (da 1 a 6).

**Come si riconoscono le stanze.** Il nome detto viene confrontato con le stanze del bridge senza
accenti né articoli ("la luce del Soppalco" → Soppalco). Se due stanze potrebbero andare bene
("gaeta" per "Corridoio Gaeta" e "Camera Gaeta") non si indovina: la scheda scrive "stanza
ambigua". "tutte", "casa" o nessuna stanza vogliono dire tutte le luci. Se le luci della stanza
non rispondono (spente dall'interruttore) l'esito dice "(non raggiungibili)".

**Controlli di sicurezza.** Il modello piccolo scambia "accendi" con "spegni" (con "accendi tutte
le luci" ha risposto `lights_off`) e inventa i numeri. Per questo il dashboard non si fida di lui
su queste due cose:
- **accendere o spegnere lo decide il verbo della frase** (accendi, attiva · spegni, disattiva):
  se manca, se ce ne sono di opposti o se c'è una negazione ("non accendere") non si esegue;
- **la luminosità deve essere scritta nella frase**: "al 50 per cento" va, "abbassa" no.

**Accendere a un livello.** Una frase che accende e dice anche il livello, come "accendi il
soggiorno al 100%", "…al 100 per cento" o "…al massimo", accende la stanza a quella
luminosità. Il livello lo legge il dashboard dal testo (il modello, con quella frase, risponde
`lights_off` e lo perderebbe). Da 1 a 100: fuori scala non si esegue. Spegnendo il livello è
ignorato; senza livello "accendi il soggiorno" mantiene la luminosità di prima.

Con "accendi tutte le luci" si accende davvero tutta la casa: la frase è proprio quella che dici.
Il bridge è raggiunto in HTTPS senza verificare il certificato (è autofirmato) e solo sulla rete
locale; se il bridge è spento il dashboard rallenta di `hue.timeout_s` (2 s) e lo dice.

### 5.11 Frasi, timer, sveglie e azioni personalizzate
Il modello da 35 MB sbaglia i numeri e le unità, quindi per timer, sveglie e luci il dashboard ha un
**interprete di frasi in italiano** (`dash/frasi.py`) che decide da solo, senza aspettare i 2 secondi
del modello e senza sbagliare. Quello che non riconosce con certezza va al modello come prima
(meteo, apri una pagina…). Funziona anche con il servizio Needle spento. Per disattivarlo:
`"needle": {"regole": false}`.

| Dici | Succede |
|---|---|
| "timer 5 minuti", "timer di 90 secondi", "timer 1h 15min", "timer un'ora e mezza", "timer 1 ora e 30", "timer mezz'ora", "timer un quarto d'ora", "timer due minuti e mezzo", "timer venticinque minuti", "avvisami tra dieci minuti" | timer di quella durata, avviato (da 1 s a 180′) |
| "ferma il timer", "metti in pausa il timer", "riprendi il timer" | ferma (torna al tempo impostato), pausa, riprende |
| "svegliami alle 7", "alle 7:30", "alle sette e mezza", "alle 7 e un quarto", "alle 8 meno un quarto", "alle 9 di sera", "all'una", "a mezzogiorno" | sveglia a quell'ora, ogni giorno |
| "… dal lunedì al venerdì", "… nei giorni feriali", "… nel weekend", "… sabato e domenica", "… il lunedì e il giovedì" | la stessa sveglia solo in quei giorni |
| "cancella la sveglia delle 7", "cancella tutte le sveglie" | toglie quella sveglia, o tutte solo se lo dici ("cancella la sveglia" da sola non fa nulla) |
| "accendi il soggiorno", "spegni tutte le luci", "soggiorno al 50", "soggiorno a metà", "corridoio al massimo" | accende, spegne, regola (§ 5.10) |
| "luce rossa in terrazza", "soggiorno azzurro" | colore: rosso, arancione, giallo, verde, azzurro, blu, viola, rosa |
| "luce calda in soggiorno", "luce fredda", "luce naturale", "luce bianca" | temperatura del bianco |
| "meteo Roma", `meteo "New York"`, "meteo a Forlì", "il meteo di Genova" | la scheda meteo mostra quella città (si apre da sola; se manca la crea) |
| "meteo qui", "meteo di casa", "meteo locale" | la scheda meteo torna al luogo del dashboard |
| "alza la luce del corridoio", "abbassa il soggiorno", "abbassa il soggiorno di 30 percento" | più o meno luminosa di 20 punti (o di quanto dici) rispetto a com'è ora |

**Meteo di un'altra città.** Scrivendo o dicendo "meteo Roma" (con o senza virgolette) dalla pagina
"premi e parla" la scheda meteo del dashboard si aggiorna con i dati di quella città. Il nome si cerca
con il geocoding di Open-Meteo (nessuna chiave); la scelta è **temporanea**: non cambia la posizione
configurata (`location`, orologio e alba/tramonto restano quelli di prima) e dura fino al riavvio
del dashboard o a "meteo qui". Se la città non esiste ("errore: città non trovata: …") o la rete
manca ("ricerca di … non riuscita (rete)") il messaggio compare sul telefono e il meteo resta
com'era. "meteo", "meteo oggi" e le altre frasi senza città vanno al modello come prima.

Una frase con sveglia o timer che non si capisce non passa alle luci ("spegni la sveglia" non
spegne una stanza). Con una negazione ("non accendere") non si esegue. Una stanza che non c'è dà
"stanza sconosciuta: cucina"; senza stanza ("accendi la luce") la scheda chiede "di quale stanza?":
non si accende mai tutta la casa per un equivoco. Cambiare colore o luminosità accende le luci;
spegnendo, il resto della frase è ignorato.

**Azioni personalizzate.** In `config.local.json`, sezione `needle`, `azioni` è una lista (fino a 30
voci) di comandi che scegli tu e richiami con una parola. Ogni voce ha un `nome`, le `frasi` che la
attivano (basta che la parola compaia nella frase: vince la più lunga) e, da sole o insieme, queste
azioni, eseguite nell'ordine timer, sveglia, luci, pagina:

```json
"needle": {
  "azioni": [
    {"nome": "pasta", "frasi": ["pasta", "spaghetti"], "timer": {"minuti": 9}},
    {"nome": "buonanotte", "frasi": ["buonanotte", "vado a dormire"],
     "sveglia": "07:00", "giorni": [0, 1, 2, 3, 4],
     "luci": [{"stanza": "tutte", "acceso": false}], "pagina": "alarm"},
    {"nome": "cinema", "frasi": ["cinema", "film"],
     "luci": [{"stanza": "soggiorno", "percentuale": 15, "temperatura": "calda"},
              {"stanza": "corridoio", "acceso": false}]}
  ]
}
```
- `timer`: `ore`, `minuti`, `secondi` (interi, da 1 s a 180′);
- `sveglia`: `"HH:MM"`, con `giorni` (0 = lunedì … 6 = domenica; senza, ogni giorno);
- `luci`: elenco di comandi con `stanza` ("tutte" per casa) e, a scelta, `acceso` (true/false),
  `percentuale` (1–100), `colore` (rosso, arancione, giallo, verde, azzurro, blu, viola, rosa)
  oppure `temperatura` (fredda, bianca, naturale, calda), non insieme;
- `pagina`: home, weather, timer, alarm, system, settings.

Una voce sbagliata (colore che non esiste, ora 25:00…) ferma il dashboard all'avvio con un messaggio
che dice quale voce e cosa correggere; il file resta com'è. Per usarle bisogna dire la frase: aggiungila
a `needle.queries` (i bottoni della scheda, da 1 a 6; con B scegli e con A invii). Una voce con più
azioni le esegue una dopo l'altra: l'esito le riassume (troncato a 40 caratteri) e se un passo fallisce
(bridge spento) gli altri partono comunque.

### 5.12 Il bot di Needle
Sulla scheda Needle una testa di robot mostra cosa sta facendo il modello. Con `motion.livello`
`pieno` si muove; con `eventi` o `off` resta ferma ma cambia faccia.

| Faccia | Quando |
|---|---|
| zzz, occhi chiusi, antenna spenta | servizio spento (`systemctl start needle`), a meno che la frase sia una che l'interprete capisce da solo |
| occhi stretti che scorrono | controllo se il servizio è acceso (primi secondi) |
| occhi aperti che sbattono, antenna che pulsa | pronto |
| occhi in alto, tre puntini, antenna che lampeggia, fondo arancio | sta pensando (richiesta in corso) |
| occhi sorridenti e sorriso, saltello | frase eseguita |
| un occhio grande, sopracciglio, "?" | nessuna funzione riconosciuta o confidenza troppo bassa |
| occhi a croce rosa, bocca a zig-zag, scossa | errore (servizio che non risponde, bridge Hue spento, argomento rifiutato) |

Dopo una risposta la faccia dell'esito dura 6 secondi, poi il bot torna "pronto".

### 5.13 Parlare a Needle dal telefono
Il Pi non ha un microfono: si usa quello del telefono. pi-dash serve una pagina web con un grande
bottone **premi e parla**; il browser del telefono riconosce la voce in italiano e manda al Pi solo
il testo, che Needle tratta come una frase toccata sullo schermo (stesse regole, soglie e azioni).
Funziona anche senza la scheda Needle: l'esito si legge sul telefono.

1. La pagina è già accesa sulla porta 8443 (`voce` in `config.json`): basta aggiornare il Pi
   (§ 7). Al primo avvio pi-dash crea da solo un codice d'accesso casuale e lo salva in
   `config.local.json` (`voce.token`, mai in Git): senza il codice la pagina non accetta frasi,
   così chi è sulla tua rete non comanda le luci. Per spegnerla: `"voce": {"porta": 0}` in
   `config.local.json`.
2. Al primo avvio pi-dash crea con `openssl` anche un certificato autofirmato in `out/voce/`
   (vale per `<nome-del-pi>.local` e per l'IP di quel momento). Sulla scheda Needle **tocca il
   bot**: al suo posto compare un QR con l'indirizzo completo (IP, porta e codice). Inquadralo con
   la fotocamera del telefono, sulla stessa rete Wi-Fi, e aggiungi la pagina alla schermata Home.
   Un altro tocco riporta il bot.
3. Il browser avvisa che il certificato non è fidato: è normale per un certificato fatto in casa.
   Su Android/Chrome tocca **Avanzate → Procedi**. Su iPhone/Safari tocca **Mostra dettagli →
   visita questo sito web**; se poi il microfono non parte, installa il certificato
   (`out/voce/cert.pem`, mandalo a te stesso via AirDrop o mail) e attivalo in **Impostazioni →
   Generali → Info → Impostazioni certificati attendibili**.
4. **Tieni premuto** il bottone, parla, lascia: la frase compare sul telefono e, poco dopo, cosa ha
   fatto il dashboard ("→ timer 5' avviato"). Un **tocco breve** ascolta fino alla prima pausa.
   Sotto ci sono una casella per scrivere (o dettare con il microfono della tastiera) e le frasi
   di `needle.queries`.

**Limiti.** Il riconoscimento vocale lo fa il telefono (su Android i server di Google), quindi il
telefono deve avere internet; il Pi riceve solo testo. Il browser ascolta solo con la pagina aperta
e lo schermo acceso: niente ascolto continuo in tasca. Firefox per Android non riconosce la voce:
resta la tastiera. Se `openssl` manca la pagina gira in HTTP e il bottone è spento (il browser
non dà il microfono): la casella con la dettatura della tastiera funziona lo stesso.

**Con Tailscale** (telefono e Pi nella stessa tailnet, anche fuori casa) niente avvisi: un
certificato vero si ottiene con `sudo tailscale cert <pi>.<tailnet>.ts.net`; poi in
`config.local.json` `"voce": {"porta": 8443, "cert": "/percorso/<pi>.<tailnet>.ts.net.crt",
"key": "/percorso/<pi>.<tailnet>.ts.net.key"}` (file leggibili dall'utente del servizio) e si apre
`https://<pi>.<tailnet>.ts.net:8443/`. Il certificato autofirmato dura 825 giorni (il massimo per
iOS): per rifarlo, ad esempio dopo un cambio di IP, cancella `out/voce/` e riavvia.

### 5.14 Progetti su GitHub
La scheda **GitHub** (Impostazioni → `+ github`) mostra i tuoi repository con l'ultimo push più
recente: per quello scelto, il tempo dall'ultimo push (`2 h`, `3 g`), l'ultimo commit, le issue e
le pull request aperte e il **prossimo passo**. Il pannello è ambra se c'è stato un push nelle
ultime 24 ore e rosa (con la scritta `fermo`) se non ce ne sono da più di 14 giorni. I bottoni in
basso scelgono il progetto (il pallino ha lo stesso colore); un tocco altrove passa al seguente,
con i pulsanti GPIO A va avanti e B torna indietro. In fondo: ora dell'ultimo aggiornamento e
richieste all'API rimaste nell'ora.

**Il prossimo passo** è la prima riga di `PROSSIMO.md` nella radice di ogni repository (i titoli
`#` si saltano, come `-` e `[ ]` degli elenchi). Esempio:
```markdown
# Prossimo passo
- collegare il gps del gommone del comitato e provare in acqua
```
Scrivilo quando smetti di lavorare a un progetto: la volta dopo sai da dove ripartire. Senza il
file la scheda lo ricorda ("scrivi prossimo.md nel repository").

**Configurazione** (`github` in `config.json`, utente `Hapoyo` già impostato). Per cambiare qualcosa,
in `config.local.json`:
```json
{"github": {"utente": "Hapoyo", "repos": ["posaboe", "PiDash"], "fermo_giorni": 21}}
```
| Voce | Significato |
|---|---|
| `utente` | il tuo nome su GitHub |
| `repos` | repository da mostrare, nell'ordine (`"nome"` o `"utente/nome"`); vuoto = i più recenti, senza fork e archiviati |
| `max_repo` | quanti progetti al massimo (1–6, di serie 4) |
| `refresh_min` | ogni quanti minuti aggiornare (di serie 15; senza token almeno 15) |
| `fermo_giorni` | dopo quanti giorni senza push il progetto diventa rosa (di serie 14) |
| `file` | nome del file del prossimo passo (di serie `PROSSIMO.md`) |
| `token` | facoltativo, vedi sotto; solo in `config.local.json` |

**Token (facoltativo, ma serve per i privati).** Senza token GitHub concede 60 richieste l'ora e
si vedono solo i repository pubblici (PiDash, per esempio, è privato); ogni aggiornamento ne usa 1 più 3 per progetto. Con un token si vedono anche
i privati e il limite sale a 5000. Su GitHub: **Settings → Developer settings → Personal access
tokens → Fine-grained tokens → Generate new token**, accesso ai repository che vuoi, permessi in
**sola lettura** per *Contents*, *Issues*, *Pull requests* e *Metadata*. Poi sul Pi:
```bash
nano ~/pi-dash/config.local.json      # aggiungi "github": {"token": "github_pat_..."}
sudo systemctl restart pi-dash
```
Il token sta solo in `config.local.json` (permessi 600, fuori da Git) e non compare mai sullo
schermo né nei log. Senza rete resta visibile l'ultimo stato (cache in `out/github_cache.json`).

### 5.15 Terminale ssh dal telefono
La scheda **Terminale** (Impostazioni → `+ terminale`) trasforma il Pi in un ponte ssh per il
telefono: una pagina web con i tuoi dispositivi salvati (il Pi stesso, la barca, la stazione del
vento, un NAS…), un **terminale vero** per ognuno e una vista dei **file** per scaricarli e
caricarli. È come un'app tipo Termius, ma fatta in casa e senza installare nulla sul telefono.

**Solo rete di casa.** La pagina risponde solo a indirizzi della rete locale (192.168.x.x, 10.x.x.x,
172.16–31.x.x): ogni altra richiesta viene chiusa senza risposta. Il Pi non apre nulla verso
Internet e non serve toccare il router. Gira solo in HTTPS (senza certificato non parte) e chiede
un codice d'accesso lungo, creato al primo avvio in `config.local.json` (`terminale.token`, mai in Git).

1. **Accendere.** Impostazioni → `+ terminale`. Il server parte con la scheda (porta 8444, stesso
   certificato della pagina "premi e parla", § 5.13) e si spegne quando togli la scheda: niente
   scheda, nessuna porta aperta.
2. **Aprire dal telefono.** Sulla scheda tocca il pannello arancio `>_`: al suo posto compare un
   QR con indirizzo e codice. Inquadralo con la fotocamera (stessa rete Wi-Fi), accetta il
   certificato come al § 5.13 punto 3 e poi, da Safari, **Condividi → Aggiungi alla schermata
   Home**: avrai l'icona `>_` come un'app. Il QR sparisce da solo dopo un minuto. Toccando invece
   un dispositivo nella colonna a destra, il QR apre direttamente il terminale di quel dispositivo.
3. **Aggiungere i dispositivi.** Sul telefono: **+ aggiungi dispositivo** → nome, indirizzo (IP o
   `nome.local`), porta (di solito 22), utente e, se vuoi, i **comandi rapidi** (uno per riga:
   diventano bottoni sopra il terminale). Si salvano in `config.local.json`
   (`terminale.dispositivi`). Il primo della lista è sempre questo Pi (shell locale, nessuna
   password); per toglierlo `"terminale": {"locale": false}`.
4. **Chiave ssh (consigliata).** Sul telefono, in fondo, **crea la chiave** (una volta: la genera
   il Pi in `~/.ssh/id_ed25519`). Poi per ogni dispositivo: ✎ → **copia la chiave**. Si apre un
   terminale con `ssh-copy-id`: scrivi la password del dispositivo **una volta**. Da lì entri
   senza password e funzionano anche i file. La password non viene mai salvata: passa dal
   terminale a `ssh` come da una tastiera.
5. **Terminale.** È un terminale completo (colori, `htop`, `nano`, `vim`). Sotto c'è una barra con
   i tasti che sul telefono mancano: `esc`, `tab`, `ctrl` e `alt` (si accendono e valgono per il
   tasto seguente: `ctrl` poi `c` = Ctrl+C), le frecce, `| ~ / -`, `^C` e `incolla`. La prima
   volta che ti colleghi a un dispositivo ssh chiede se fidarti della sua chiave: scrivi `yes`.
   Se torni indietro o chiudi la pagina il terminale **resta aperto** sul Pi (si ritrova in
   "terminali aperti"); si chiude con ✕, con `exit`, o da solo dopo 30 minuti senza nessuno che
   lo guardi. Al massimo 4 terminali insieme.
6. **File.** Il bottone **file** di un dispositivo (o ▤ dal terminale) mostra la cartella home:
   tocca una cartella per entrare, `↑ su` per risalire, scrivi un percorso e **vai** per saltare.
   Un tocco su un file lo scarica sul telefono; **carica** manda uno o più file del telefono nella
   cartella aperta (fino a 1 GB; il file vecchio viene sostituito solo a caricamento completo);
   **+ cartella** ne crea una. Servono la chiave (punto 4) e un dispositivo Linux (Raspberry,
   NAS, PC con Linux o Windows): su Linux l'elenco usa `find` di GNU, su Windows PowerShell.

**PC con Windows.** Serve il "Server OpenSSH" (Impostazioni di Windows → funzionalità
facoltative) avviato. Il nome utente è quello dopo la barra in `whoami`; gli spazi sono ammessi.
**copia la chiave** non funziona con Windows: la chiave si aggiunge a mano. Sul Pi leggila con
`cat ~/.ssh/id_ed25519.pub`, poi sul PC apri il **Prompt dei comandi** (non PowerShell) come
amministratore e incolla, mettendo la tua chiave al posto di `CHIAVE`, ogni comando su una riga:
```
echo CHIAVE>>%ProgramData%\ssh\administrators_authorized_keys
icacls %ProgramData%\ssh\administrators_authorized_keys /inheritance:r /grant *S-1-5-32-544:F /grant *S-1-5-18:F
```
Se l'utente non è amministratore la chiave va invece in `%USERPROFILE%\.ssh\authorized_keys`.
Con la chiave autorizzata funzionano terminale e file (in PowerShell). Chi usa il terminale di pi-dash entra
nel PC senza password.

**Sulla scheda del Pi** ogni dispositivo ha un pallino: pieno crema = risponde sulla porta ssh,
cerchio vuoto = non risponde, arancio = terminale aperto (controllo ogni 30 s). In alto a destra
il numero di terminali aperti. Se i dispositivi non stanno nella colonna, l'ultima riga
"altri dispositivi" passa ai successivi.

**Da sapere.**
- La shell di "questo Pi" è quella dell'utente del servizio (`pi`): `sudo` funziona come sempre.
  Se dal terminale riavvii pi-dash (`sudo systemctl restart pi-dash`, anche `aggiorna.sh`) il
  terminale si chiude insieme al dashboard: è normale, riaprilo dopo qualche secondo.
- Per spegnere tutto: togli la scheda dalle Impostazioni, oppure `"terminale": {"porta": 0}` in
  `config.local.json`.
- Per cambiare il codice d'accesso (per esempio se qualcuno ha fotografato il QR): cancella la
  riga `"token"` sotto `"terminale"` in `config.local.json` e riavvia; inquadra il nuovo QR.
- Configurazione completa:

| Voce | Significato |
|---|---|
| `porta` | porta della pagina (8444; 0 = spento anche con la scheda) |
| `locale` | `true`: il primo dispositivo è questo Pi |
| `dispositivi` | elenco salvato dal telefono: `nome`, `indirizzo`, `utente`, `porta`, `comandi` |
| `token` | codice d'accesso, creato da solo; solo in `config.local.json` |

## 6. Comandi di tutti i giorni
Nome del servizio: `pi-dash`.

| Cosa | Comando |
|---|---|
| Stato del dashboard | `systemctl status pi-dash` (q per uscire) |
| Messaggi in diretta | `sudo journalctl -u pi-dash -f` (Ctrl+C per uscire) |
| Ultimi 50 messaggi | `sudo journalctl -u pi-dash -n 50` |
| Riavviare il dashboard | `sudo systemctl restart pi-dash` |
| Fermarlo (per le prove a mano) | `sudo systemctl stop pi-dash` |
| Non avviarlo più all'accensione | `sudo systemctl disable pi-dash` |
| Aggiungere o togliere una pagina | Impostazioni sul dashboard (§ 5.6) |
| Luminosità, calibrazione, spegnimento | Impostazioni sul dashboard (§ 5.6) |
| Modificare le impostazioni | `nano ~/pi-dash/config.local.json`, poi riavviare il dashboard (§ 5.7) |
| Cambiare rete Wi-Fi o password | `cd ~/pi-dash && .venv/bin/python -m dash --wifi` (§ 3.1) |
| Aggiornare dal repository | `~/pi-dash/scripts/aggiorna.sh` (§ 7) |
| Terminale ssh dal telefono | Impostazioni → `+ terminale`, poi tocco su `>_` e QR (§ 5.15) |
| Indirizzo IP | `hostname -I` |
| Temperatura del processore | `vcgencmd measure_temp` |
| Spazio libero | `df -h /` |
| Riavviare il Raspberry | `sudo reboot` |
| Spegnere il Raspberry | Impostazioni → spegni → conferma, oppure `sudo poweroff`; poi staccare quando il LED verde smette di lampeggiare |

Non staccare mai l'alimentazione senza spegnere prima: si rischia di rovinare la microSD.

## 7. Aggiornare il programma a una nuova versione
Se hai installato da GitHub (§ 4.3), un solo comando:
```
~/pi-dash/scripts/aggiorna.sh
```
Lo script:
1. controlla i file modificati a mano. Se hai cambiato `config.json` sposta le modifiche in
   `config.local.json` (§ 5.7); se hai il file del servizio modificato col vecchio metodo lo ripristina;
2. scarica da GitHub (`git pull`) il ramo in uso, di solito `main`, ed elenca le novità;
3. aggiorna le dipendenze se `requirements.txt` è cambiato;
4. esegue i test e verifica che la tua configurazione sia ancora valida: se qualcosa non va
   **torna da solo alla versione precedente** e lascia il dashboard com'era;
5. reinstalla il servizio se il suo file è cambiato, poi riavvia `pi-dash`.

Chiede la password di `sudo` solo per il riavvio. Con `--no-test` salta i test (più veloce).
Se non c'è niente di nuovo scrive "già all'ultima versione" e non riavvia nulla.

Aggiornamento dal PC, senza aprire una sessione SSH:
```
ssh mario@dashboard.local ~/pi-dash/scripts/aggiorna.sh
```

### 7.1 Passare dallo zip (o dalla copia dal PC) a GitHub
Una volta sola, poi si aggiorna con `aggiorna.sh`. Le tue impostazioni diventano `config.local.json`:
```
sudo systemctl stop pi-dash
mv ~/pi-dash ~/pi-dash-vecchio
git clone -b main https://github.com/Hapoyo/PiDash.git ~/pi-dash
cp ~/pi-dash-vecchio/config.json ~/pi-dash/config.local.json
cd ~/pi-dash
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -r requirements.txt
scripts/installa-servizio.sh
sudo systemctl start pi-dash
```
Se tutto funziona: `rm -rf ~/pi-dash-vecchio`.

### 7.2 Aggiornare dallo zip
Se continui a installare dallo zip:
1. Copia il nuovo `pi-dash.zip` sul Raspberry come al § 4.
2. Sul Raspberry:
   ```
   sudo systemctl stop pi-dash
   unzip -o pi-dash.zip
   cd ~/pi-dash && .venv/bin/pip install -r requirements.txt
   sudo systemctl start pi-dash
   ```
   `-o` sovrascrive i file senza chiedere; `.venv` resta com'è.
3. `config.json` viene sovrascritto; `config.local.json` (§ 5.7) non è nello zip e resta com'è.

## 8. Problemi comuni
| Sintomo | Causa probabile e rimedio |
|---|---|
| `Could not resolve hostname dashboard.local` | usa l'indirizzo IP (§ 3); aspetta 2–3 minuti dopo l'accensione |
| `Permission denied, please try again` | nome utente o password errati: sono quelli scelti in Imager |
| `REMOTE HOST IDENTIFICATION HAS CHANGED` dopo aver riscritto la microSD | sul PC: `ssh-keygen -R dashboard.local`, poi ricollegati |
| Il Raspberry non compare nella rete | rete a 5 GHz (serve 2,4 GHz) o password Wi-Fi errata; collegalo con il cavo Ethernet, poi `python -m dash --wifi` (§ 3.1) |
| Schermo 3,5" bianco | righe mancanti o scritte male in `config.txt` (§ 5.2) |
| `aggiorna.sh`: "ci sono file modificati a mano" | l'elenco dice quali; salva le modifiche che ti servono in `config.local.json`, poi `git checkout -- <file>` |
| Animazioni a scatti o processore caldo | abbassa `motion.fps` o usa `"livello": "eventi"` (§ 9.1) |
| Mancano le Impostazioni dopo un aggiornamento | il tuo `config.local.json` contiene `pages`: § 5.6, in fondo |
| `aggiorna.sh`: "test falliti" o "configurazione non valida" | la versione precedente è già ripristinata; manda l'output a chi sviluppa |
| Schermo acceso ma dashboard assente | `sudo journalctl -u pi-dash -n 50` e leggi l'ultimo errore |
| Tocco nel punto sbagliato | Impostazioni → calibra touch (§ 5.4) |
| Scheda Needle "offline" | `systemctl status needle`; se manca, `scripts/installa-needle.sh` (§ 5.9); log: `sudo journalctl -u needle -n 50` |
| Il telefono non apre la pagina "premi e parla" | stessa rete Wi-Fi del Pi; indirizzo dal QR (tocco sul bot); avviso sul certificato: § 5.13 punto 3; "codice mancante o sbagliato": inquadra di nuovo il QR |
| Il bottone "premi e parla" è spento | pagina in HTTP perché manca `openssl` (`sudo apt install -y openssl`, poi riavvia), oppure Firefox per Android: usa la tastiera |
| Scheda GitHub: "limite di richieste raggiunto" | senza token sono 60 richieste l'ora: aggiungi un token (§ 5.14) o meno progetti (`max_repo`) |
| Scheda GitHub: "token non valido o scaduto" | il token è scaduto o revocato: creane uno nuovo (§ 5.14) |
| Terminale: la pagina non si apre | stessa rete Wi-Fi del Pi (da fuori casa o con i dati mobili non risponde, di proposito); scheda Terminale presente; avviso sul certificato: § 5.13 punto 3 |
| Terminale: scheda con "niente certificato https" | manca `openssl`: `sudo apt install -y openssl`, poi riavvia |
| Terminale, file: "accesso negato: copia la chiave…" | i file non chiedono password: copia la chiave del Pi sul dispositivo (§ 5.15 punto 4) |
| Terminale, file: elenco vuoto o errore su un dispositivo non Linux | la vista file usa `find` di GNU: su macOS o router usa il terminale (`ls`, `scp`) |
| Luci: "bridge non risponde" | bridge spento o fuori rete; se ha cambiato indirizzo pi-dash lo ritrova da solo; "chiave rifiutata dal bridge": rifai `--hue-registra` (§ 5.10) |
| "spegni non consentito" | lancia `scripts/installa-servizio.sh` (installa la regola per lo spegnimento) |
| Località sbagliata (es. Lavinio invece di Gaeta) | posizione da IP: § 5.8 (Wi-Fi, GPS o coordinate fisse) |
| Orario sbagliato | serve la rete all'avvio; controlla il fuso con `timedatectl` (deve dire Europe/Rome) |
| Blocchi o riavvii improvvisi, fulmine giallo, "tensione bassa" sulla scheda | alimentatore o cavo insufficiente: usa 5,1 V 2,5 A e un cavo corto (§ 5.6) |
| `unzip: command not found` | `sudo apt install -y unzip` |

## 9. Aspetto

### 9.1 Animazioni
In `config.local.json`, sezione `motion`:

| Voce | Valori | Effetto |
|---|---|---|
| `livello` | `"pieno"` (predefinito) | accensione, scansione al cambio pagina, cifre che si decodificano, più effetti continui (radar, aloni, spie, due punti) |
| | `"eventi"` | solo le animazioni brevi legate a un evento: lo schermo resta fermo il resto del tempo |
| | `"off"` | nessuna animazione |
| `fps` | 1–30, predefinito `8` | fotogrammi al secondo delle animazioni |
| `avvio` | `true` / `false` | sequenza di accensione (un tocco la salta) |

Esempio: `{"motion": {"livello": "eventi"}}`. Poi `sudo systemctl restart pi-dash`.

Se il Raspberry scalda o le animazioni scattano, prova `"fps": 5` oppure `"livello": "eventi"`.
Temperatura: `vcgencmd measure_temp` (sopra 80 °C il processore rallenta da solo).

### 9.2 Colori
I colori si cambiano in `config.local.json` (§ 5.7), sezione `theme` → `palette`: si indicano solo le voci da
sostituire, in formato `#rrggbb`.

| Voce | Uso |
|---|---|
| `bg` | fondo dello schermo |
| `panel` | schede e riquadri scuri |
| `cream` | testo chiaro e barra delle schede |
| `paper` | crema più chiaro (riquadro di allarme) |
| `tan` | grigio caldo (etichette, pannello disco) |
| `orange` `amber` `pink` `blue` `green` | colori di sistema iOS: pannelli in evidenza (vento, pressione, pioggia, pagina attiva), avvisi e allarmi (`pink` è il rosso) |
| `ink` | testo scuro sui pannelli chiari |
| `line` | separatori e anelli spenti |

Esempio:
```json
"theme": { "palette": { "pink": "#d64550", "amber": "#e8b04b" } }
```
