# pi-dash — CLAUDE.md

Versione 2.0.0 · 2026-12-18

## 1. Scopo
Dashboard da tavolo per Raspberry Pi 3 Model B con schermo SPI 3,5" 480×320 (ILI9486 + touch
XPT2046): orologio, meteo e vento in nodi, timer, sveglia, statistiche del
sistema, progetti su GitHub. Schede componibili: le pagine si aggiungono e si tolgono dalle Impostazioni
(scheda `new`, ingranaggio nella barra delle schede), che regolano anche luminosità, touch, riconnessione
Wi-Fi e spegnimento.
Unico stile, ispirato a iOS 26 scuro: schede piatte con angoli grandi su fondo nero, colori di sistema
iOS, testi in Inter, barra delle schede a capsula in basso.

## 2. Struttura
```
README.md              presentazione per GitHub (anteprime in docs/img/NN-pagina.png)
config.json            configurazione del progetto: display, posizione, pagine, sveglie, touch
config.local.json      impostazioni del singolo Pi, fuori da Git, fuse sopra config.json
dash/main.py           riga di comando: configurazione, schermo, ingressi, avvio
dash/app.py            App: pagine (schede), eventi, ciclo (`step`, `run`)
dash/preview.py        anteprime del README: PNG per pagina e GIF animata
dash/demo.py           dati dimostrativi (meteo, sistema), importati solo con `--demo`/anteprime/test
dash/config.py         default + validazione (ConfigError)
dash/motion.py         tempi delle animazioni: livelli, curve, avvio, scansione, decodifica
dash/render/           tutto il disegno
  theme.py             colori, font, `fit`, cache dei testi
  canvas.py            Canvas: primitive dello stile + registro di numeri ed effetti
  folders.py           barra delle schede in basso: `layout` (`tabs`, `content`, `bar`) per disegno e tocco
  pages/               una `draw(cv, box, app, now)` per tipo di pagina + registro `PAGES`;
                       `hits(box, widget, u)` per le pagine con bottoni (registro `HITS`);
                       `calibrate.py` schermo della calibrazione del touch
  effects.py           animazioni sopra la base, sequenza di avvio, riquadro di allarme
  bot.py               faccia animata del bot di Needle (`draw` per un istante `t`, `MOODS`)
  renderer.py          CyberRenderer: `render` (pagina base) e `compose` (fotogramma animato)
dash/azioni.py         funzioni di Needle eseguibili (`AZIONI`): timer, sveglia, pagina, meteo, luci
dash/frasi.py          interprete di frasi italiane (timer, sveglie, luci, "meteo <città>") e azioni personalizzate `needle.azioni`
dash/voce.py           pagina "premi e parla" per il telefono (HTTPS, `voce.porta`): testo → `Frase` → Needle
dash/terminale.py      terminale ssh per il telefono (HTTPS, `terminale.porta`, solo LAN): dispositivi,
                       sessioni in pty, file; `terminale_pagina.py` = pagina web; `static/xterm/` = xterm.js
dash/qr.py             QR code senza dipendenze (testo → moduli), per l'indirizzo della pagina voce
dash/hue.py            bridge Philips Hue: stanze, comandi, registrazione (`--hue-registra`)
dash/wifi.py           Wi-Fi con nmcli (`--wifi`): profilo, collegamento, avvisi 5 GHz, `riconnetti`
dash/layout.py         Box e nomi di giorni/mesi
dash/location.py       posizione condivisa: "auto" (GPS → Wi-Fi → IP), "ip", "city", "fixed"
dash/backlight.py      luminosità: /sys/class/backlight se regolabile, altrimenti immagine scurita
dash/power.py          alimentazione: rilevatore di sottotensione (4,63 V), storico per minuto
dash/astro.py          alba/tramonto calcolati in locale (NOAA semplificato, ±1–2 min)
dash/sysinfo.py        CPU/RAM/disco/temperatura/uptime/IP da /proc e /sys
dash/inputs.py         Event, tastiera (stdin), pulsanti GPIO, touch evdev, cicalino
dash/display/          base.py, sim.py (PNG + pagina web), fb.py (/dev/fbN)
dash/widgets/          dati e stato: clock, weather, timer, alarm, system, needle, github, terminale, new (nessun disegno);
                       calibrate.py = procedura a quattro croci (`TouchWizard`, `solve`)
docs/                  installazione.md (guida), hardware.md (pin, overlay, SPI), decisioni.md
fonts/                 Inter (OFL, `Inter.ttf`, `OFL-Inter.txt`)
scripts/aggiorna.sh    aggiornamento sul Pi: pull, dipendenze, test, riavvio, rollback
scripts/installa-servizio.sh  installa systemd/pi-dash.service con utente e cartella reali
scripts/console-silenziosa.sh  toglie console e messaggi del kernel dallo schermo (cmdline.txt, sysctl, getty@tty1)
scripts/installa-needle.sh    installa systemd/needle.service (servizio del modello Needle)
systemd/pi-dash.service  avvio automatico (modello: User=pi, /home/pi/pi-dash)
systemd/needle.service   API locale di Needle sulla porta 8090 (modello: /home/pi/needle)
needle/tools.json      funzioni che il modello può riconoscere (meteo, timer, sveglia, pagina)
tests/                 unittest
```

## 3. Comandi
- Setup sviluppo: `python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt`
- Simulatore: `python -m dash --demo --web 8080 --driver sim` → `http://localhost:8080`
- Un fotogramma: `python -m dash --once --demo --driver sim --page 2` → `out/frame.png`
- Anteprime README: `TZ=Europe/Rome python -m dash --screenshots docs/img` → `docs/img/NN-pagina.png`,
  le schermate di sistema (`avvio`, `needle-qr`, `spegni-conferma`, `tensione-bassa`, `calibrazione`,
  `spegnimento`), la scheda GitHub (`github.png`, barra di `preview.GITHUB_PAGES`), la scheda
  Terminale (`terminale.png`, `terminale-qr.png`, dispositivi e indirizzo d'esempio)
  e `docs/img/animazione.gif` (dati demo, posizione fissa, istante 24/09/2026 07:42, nessuna rete,
  indirizzo voce d'esempio `preview.DEMO_VOCE_URL`).
  Rigenerarle quando cambia il disegno.
- Animazioni: `--motion off|eventi|pieno` sovrascrive `motion.livello`.
- Repository: https://github.com/Hapoyo/PiDash
- Test: `python -m unittest -v`
- Installazione sul Raspberry: [docs/installazione.md](docs/installazione.md)
- Aggiornare il Pi: `~/pi-dash/scripts/aggiorna.sh [--no-test]` (segue il ramo in uso, di norma `main`)
- Servizio: `scripts/installa-servizio.sh` (mai `sed -i` sul file in Git)
- GitHub: scheda opzionale (`github` in config); token facoltativo solo in `config.local.json`, mai in
  `config.json` né in Git; prossimo passo da `PROSSIMO.md` nel repository; guida § 5.14
- Luci Hue: `python -m dash --hue-registra [IP]` (premi il tasto del bridge), guida § 5.10; la chiave sta
  solo in `config.local.json` (600), mai in `config.json` né in Git
- Needle (modello per function calling): `scripts/installa-needle.sh [~/needle]`, guida in
  [docs/installazione.md](docs/installazione.md) § 5.9; provare a mano:
  `curl -s -X POST localhost:8090/complete -d '{"input":"timer 5 minuti"}'`
- Wi-Fi del Pi: `.venv/bin/python -m dash --wifi [SSID]` (password chiesta nascosta, mai in config né
  nei log), guida [docs/installazione.md](docs/installazione.md) § 3.1; dallo schermo: Impostazioni →
  riga sistema → `wi-fi` riprova il collegamento già salvato (`wifi.riconnetti`, senza sudo, gruppo `netdev`)
- Voce dal telefono: accesa di serie (porta 8443 in `config.json`, codice creato al primo avvio in
  `config.local.json`); tocco sul bot di Needle → QR dell'indirizzo; guida
  [docs/installazione.md](docs/installazione.md) § 5.13
- Terminale ssh dal telefono: scheda opzionale (`+ terminale`), server sulla porta 8444 solo finché
  c'è la scheda, solo rete locale e HTTPS; codice in `config.local.json` (`terminale.token`),
  dispositivi in `terminale.dispositivi`; guida [docs/installazione.md](docs/installazione.md) § 5.15
- Calibrazione tocco: Impostazioni → calibra touch; a mano `.venv/bin/python -m dash --touch-debug`
- Simulatore: un clic sull'anteprima web è un tocco (`POST /tap?x=…&y=…`)
- Comandi: N pagina seguente · A azione (avvia/ferma timer, spegne sveglia) · B indietro/+preset
- Tocco: scheda della barra in basso → apre quella pagina; bottone (`hits`) → `widget.on_hit(id)`; resto del
  contenuto → azione del widget, se `tap_action`

## 4. Convenzioni
- Python ≥ 3.11, type hints, docstring brevi, errori espliciti (nessun `except:` nudo).
- Sola dipendenza obbligatoria: Pillow. gpiozero solo sul Pi, importato in modo lazy.
- Testi a video in italiano minuscolo; vento in nodi (kn); temperature in °C; orari 24 h.
- I widget forniscono **solo dati e stato**: niente disegno. Tutto il disegno sta in `dash/render/`.
- Nuovo widget: sottoclasse di `Widget`, registrarlo in `widgets/__init__.py` (`WIDGET_NAMES` +
  `WidgetFactory.make`), un modulo `render/pages/<nome>.py` con `draw(cv, box, app, now)` e la
  voce in `PAGES`, l'etichetta in `widgets/new.py` (`ETICHETTE`) e un test.
- Le pagine disegnano solo con i metodi di `Canvas` (`cv.text`, `cv.label`, `cv.big`, `cv.panel`,
  `cv.ring`, `cv.progress`, `cv.rows`, `cv.graph`, `cv.rect`); `cv.d` (ImageDraw) solo per linee
  ed ellissi senza equivalente. Un elemento che serve a due pagine va in `Canvas`.
- Le pagine leggono **solo** `app.page.widget`, mai `app.widgets[...]`: dello stesso tipo possono
  esserci più pagine, ognuna con il proprio stato.
- Tema (`render/theme.py`): palette `PALETTE` con i colori di sistema iOS (stessi nomi di sempre, più `blue` e
  `green`); un solo font, Inter (`fonts/Inter.ttf`), regolare e grassetto; schede piatte, senza bordi, con
  `GRID.radius` 16. Barra delle schede in basso (`folders.layout` → `tabs`, `content`, `bar`): i tocchi
  usano le stesse `tabs` del disegno; l'ingranaggio delle Impostazioni è senza testo.
- Testo a video minuscolo, ma `cv.label`/`cv.rows` accettano `lower=False` dove il maiuscolo
  conta (kB/s, °C).
- Misure: solo dalla griglia `GRID` in `render/theme.py` (pixel sullo schermo 480×320, scala
  `u = min(w/480, h/320)`): `cv.margin`, `cv.gap`, `cv.pad`, `cv.radius`, `cv.line`, `cv.stroke`,
  `cv.px(n)`. Niente numeri magici nelle pagine. Testi: `cv.label` (12 px) e `small=True` (11 px);
  numeri grandi con `cv.big`/`cv.panel` adattati al riquadro, stessa serie con lo stesso `ref`
  ("7%" e "100%" uguali). Allineamento: etichetta, numero e dettaglio a sinistra nei pannelli.
- Ogni widget implementa `state_key()`: se non cambia, la pagina base non viene ridisegnata.
- Bottoni toccabili: rettangoli solo da `hits()` del modulo della pagina, usati anche da `draw`:
  disegno e tocco non devono mai calcolare la geometria due volte.
- Niente comandi di sistema veri nei test: `App.run_cmd` si sostituisce, il driver `sim` simula
  lo spegnimento e usa la luminosità software.
- Animazioni: `motion.py` non disegna e non legge l'orologio (riceve `t`); durante `render` il
  Canvas registra i numeri (`cv.big`/`cv.panel` con `slot=`) e gli effetti (`cv.add_fx`),
  `compose` li anima sopra la base. Un effetto nuovo: ramo in `effects.draw_fx` + `cv.add_fx`.
- Testo sempre con `cv.text` (cache delle maschere): mai `ImageDraw.text` diretto nelle pagine.
- Refactor del disegno: le immagini devono restare identiche. Confrontare le impronte SHA-1 delle
  pagine (più risoluzioni) e dei fotogrammi della GIF prima e dopo.
- Sviluppo solo tramite Claude Code e GitHub, nessun file locale: lavorare su un ramo, aprire
  una PR verso `main` e unirla in `main` appena i controlli sono verdi. Mai lasciare lavoro
  fuori da `main`: il Pi si aggiorna solo da lì.
- Commit: uno per intervento, messaggi in italiano all'imperativo.
- Il Pi si aggiorna da `main`: ciò che arriva su `main` deve passare `python -m unittest`
  (altrimenti `aggiorna.sh` rifiuta l'aggiornamento e torna indietro).
- Nuove voci di configurazione: default in `DEFAULTS` di `config.py`, così i `config.local.json`
  esistenti restano validi. Mai rendere obbligatoria una voce senza default.
- I test non devono dipendere dal `config.local.json` della macchina: `aggiorna.sh` li esegue sul
  Pi, dove quel file esiste ed è diverso. Per provare `config.json` copiarlo in una cartella vuota.
- I test non devono dipendere dall'orologio vero: `App.step(now, t, animate=...)` con istanti
  fissi. Un test che fallisce a caso sul Pi blocca gli aggiornamenti.

## 5. Vincoli hardware
Pin, overlay `piscreen`, alimentazione, calibrazione del touch: [docs/hardware.md](docs/hardware.md).
Leggerlo prima di toccare `display/fb.py` o `inputs.py`.

## 6. Decisioni
Scelte prese e motivi (schede, meteo, posizione, animazioni, configurazione, aggiornamento):
[docs/decisioni.md](docs/decisioni.md). Leggerlo prima di cambiare il comportamento di una parte.

## 7. Glossario
- **WMO code**: codice meteo standard restituito da Open-Meteo (`weather_code`).
- **kn**: nodi (1 kn = 1852 m/h ≈ 0,514 m/s).
- **F (Beaufort)**: forza del vento 0–12, soglie in nodi in `widgets/weather.py`.
- **Rosa dei venti**: 16 quarte (N…NNW) e 8 venti (Tramontana…Maestrale).
- **Fase lunare**: 0 = luna nuova, 0,5 = piena; illuminazione in % del disco.
- **SoC**: System on Chip del Raspberry (temperatura mostrata come "temp").
- **Framebuffer**: `/dev/fb1`, memoria dello schermo scritta direttamente, senza desktop.
- **Impostazioni**: pagina `new` (nome "+" nei config): schede, luminosità, touch, riconnessione Wi-Fi, spegnimento.
- **BeaconDB**: servizio libero di posizione da reti Wi-Fi (formato Mozilla Location Service).
- **Prossimo passo**: prima riga utile di `PROSSIMO.md` in un repository, mostrata dalla scheda GitHub.
- **Fermo**: progetto senza push da più di `github.fermo_giorni` giorni (pannello rosa).
- **NMEA**: frasi di testo dei ricevitori GPS (`$GPRMC`, `$GNGGA`).
