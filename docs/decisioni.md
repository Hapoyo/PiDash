# pi-dash — Decisioni di progetto

Versione 2.0.0 · 2026-12-18

Scelte prese e motivi. Da leggere prima di cambiare il comportamento di una parte;
le regole operative stanno in [CLAUDE.md](../CLAUDE.md).

## 1. Decisioni
- Terminale ssh dal telefono (`dash/terminale.py`, pagina in `dash/terminale_pagina.py`, scheda
  `widgets/terminale.py` e `render/pages/terminale.py`): il Pi fa da ponte invece di un'app sul
  telefono. Un'app nativa per iPhone richiede un Mac e Xcode; un widget della schermata Home non
  può aprire connessioni ssh né mostrare un terminale. Una pagina web servita dal Pi va bene su
  ogni telefono e si aggiunge alla schermata Home come un'app. Le chiavi stanno solo in `~/.ssh`
  del Pi; le password non si salvano mai (si scrivono nel terminale, che le passa a `ssh`).
  Terminale con `pty.fork` + `ssh` del sistema e xterm.js (MIT, in `dash/static/xterm/`, servito
  dal Pi: funziona anche con il telefono senza internet); trasporto con long polling su HTTP/1.1
  con connessioni riusate invece dei WebSocket, perché `http.server` non li ha e una libreria in
  più non vale per la latenza di una LAN. Uscita tenuta 512 kB per sessione, così la pagina si
  ricarica senza perdere il terminale; sessioni abbandonate chiuse dopo 30 minuti, al massimo 4.
  File con `ssh … cat`/`find -printf` invece di sftp: niente parsing di `ls`, streaming senza file
  temporanei sul Pi; il caricamento scrive un temporaneo sul dispositivo, controlla i byte e solo
  allora rinomina. Sicurezza in tre strati, scelti perché la pagina apre una shell: solo rete
  locale (`RETI_LOCALI`, senza 100.64/10 così nemmeno Tailscale passa: il terminale non deve
  uscire di casa), solo HTTPS (senza certificato il server non parte), codice da 144 bit
  separato da quello della voce (header `X-Token`; nell'indirizzo vale solo per lo scaricamento,
  dove il browser non manda header). Il server vive con la scheda (`TerminaleWidget.update` lo
  avvia, `close` lo ferma): accenderlo e spegnerlo è un tocco nelle Impostazioni, e senza scheda
  non c'è nessuna porta. QR solo dopo un tocco e per un minuto (`QR_S`): il codice di una shell
  non resta sullo schermo come quello della voce. `save_local` ora ha un lock perché i
  dispositivi si salvano dal thread del server.
- Scheda GitHub (`widgets/github.py`, `render/pages/github.py`): API REST di GitHub con `urllib`,
  senza librerie nuove, in un thread come il meteo; l'ultimo stato resta a video (e in
  `out/github_cache.json`) se la rete manca o si supera il limite. Il token è facoltativo perché
  per i repository pubblici basta l'API anonima (60 richieste l'ora: 1 + 3 per progetto a giro,
  quindi con 4 progetti l'aggiornamento non scende sotto i 15 minuti senza token); se c'è, sta
  solo in `config.local.json`, come la chiave Hue, e non entra in errori, log o schermo. Niente
  "modifiche non caricate": dal Pi non si vedono le copie locali degli altri computer, e GitHub
  sa solo ciò che è stato caricato. Il prossimo passo è un file nel repository (`PROSSIMO.md`)
  invece di una voce di configurazione, così si scrive dove si lavora, viaggia con il codice e
  si aggiorna con un commit. Issue = `open_issues_count` meno le PR aperte, perché GitHub conta
  le PR fra le issue. Scelta del progetto per nome, non per posizione: se un altro repository
  sale in cima dopo un push, la scheda resta su quello che si stava guardando.
- Needle (`widgets/needle.py`, `render/pages/needle.py`): il modello gira in un **servizio
  systemd separato** (`systemd/needle.service`), non dentro pi-dash, perché è un binario nativo
  con la sua RAM (75 MB, limite 300 MB) e un crash non deve fermare lo schermo. Ascolta solo su
  `127.0.0.1:8090` (il binario non ha autenticazione), quindi pi-dash lo raggiunge in locale e la
  LAN no. Il widget non blocca mai il disegno: controllo TCP ogni 5 s e richieste a `/complete` in
  thread; `POST /reset` prima di ogni frase (`needle.reset`), altrimenti il server accumula i
  turni in un'unica conversazione. La scheda è opzionale (catalogo del "+", `new.tipi`).
- Voce dal telefono (`dash/voce.py`, `voce.porta`: 8443 in `config.json`, 0 nei `DEFAULTS` così
  test e anteprime non aprono porte): il microfono è quello del
  telefono e il riconoscimento lo fa il suo browser (Web Speech API, `it-IT`), non il Pi: un
  modello vocale sul Pi 3 accanto a Needle non ci sta in RAM né in tempo, e il Bluetooth dà audio
  scadente e abbinamenti fragili. Al Pi arriva solo testo (`POST /frase`, max 200 caratteri), che
  diventa un evento `Frase` nella coda: lo passa a Needle `App.step`, quindi il server non tocca mai
  il dashboard e valgono regole, soglie e azioni di sempre. Senza scheda Needle risponde un widget
  senza scheda (`App.needle`). Il browser dà il microfono solo in HTTPS: certificato indicato
  (Tailscale) o autofirmato con `openssl` in `out/voce/`, e senza openssl HTTP con la sola
  dettatura della tastiera. Premi e parla invece di ascolto continuo: con lo schermo bloccato il
  browser smette di ascoltare, e servirebbe un'app nativa. Codice d'accesso `voce.token` (header
  `X-Token` o `?t=`), perché la pagina comanda le luci a chiunque sia in rete: se manca lo crea
  `voce.codice` al primo avvio e lo salva in `config.local.json`, così la pagina accesa di serie
  non è mai aperta a tutti e il QR resta valido dopo i riavvii.
  L'indirizzo (IP del Pi, porta e codice) si mostra in QR al posto del bot, con un tocco: il
  codice è leggibile da chi vede lo schermo, che è già in casa. QR generato in `dash/qr.py`
  (modo byte, versioni 1–10, correzione L) per non aggiungere dipendenze oltre Pillow; a 480×320
  un indirizzo da 50 caratteri è una versione 3, 4 px per modulo nel pannello del bot.
  `App` ricalcola l'indirizzo ogni minuto (`VOCE_IP_S`): all'avvio il Wi-Fi può non essere ancora
  collegato (il QR direbbe `<nome>.local` per sempre) e il DHCP può cambiare l'IP. Le anteprime
  usano un indirizzo e un codice d'esempio (`preview.DEMO_VOCE_URL`), mai quelli veri.
- Luci Hue (`dash/hue.py`, funzioni `lights_on/off` e `set_brightness` in `azioni.py`): API v1 del
  bridge su HTTPS, che basta per stanze e luminosità; certificato autofirmato non verificato (rete
  locale, indirizzo scritto in configurazione), chiave solo in `config.local.json` a 600
  (`save_local` ne conserva i permessi) e mai in URL di errore, log o schermo. Una funzione per
  stanza sarebbe troppe funzioni per il modello: il nome della stanza è un argomento testuale,
  confrontato dal dashboard con le stanze vere senza indovinare (esatta, poi parziale se unica,
  altrimenti "ambigua"). Provato sul modello con 16 frasi: la stanza è sempre giusta, il verso no
  ("accendi tutte le luci" → `lights_off`) e la confidenza sta fra 0,4 e 0,6 anche per risposte
  corrette. Perciò il verbo della frase decide accendere o spegnere, la negazione blocca, la
  luminosità deve essere nel testo, e le luci hanno una soglia propria (0,4) invece di 0,6.
  Se il bridge non risponde (il router può dargli un altro IP) `Hue` lo cerca con `scopri`
  (discovery.meethue.com), controlla che la stessa chiave vi funzioni, ritenta il comando e salva
  il nuovo indirizzo in `config.local.json`; la ricerca non si ripete prima di un minuto.
  Per lo stesso motivo "accendi il soggiorno al 100%" (per il modello `lights_off`, 0,52) prende
  il livello dal testo (`azioni._livello`: "N%", "N per cento", "al massimo"), altrimenti
  accenderebbe alla luminosità di prima.
  Chiamate sincrone con timeout di 2 s: un bridge spento rallenta il dashboard, non lo blocca; un
  thread avrebbe complicato l'esito mostrato in scheda per un caso raro.
- Wi-Fi (`dash/wifi.py`, `--wifi`): da riga di comando, non dallo schermo. Su un 3,5" scrivere una
  password è scomodo e una tastiera a video sarebbe codice grosso e poco provabile; il caso vero è
  un Pi raggiunto via SSH con il cavo. Usa NetworkManager (`nmcli`) e non scrive mai la password in
  un file del progetto: la tiene NetworkManager. Si forza WPA2 (`wpa-psk`), che il chip del Pi 3 gestisce
  senza problemi anche sulle reti miste WPA2/WPA3. Un profilo esistente si aggiorna invece di
  duplicarlo; se il collegamento fallisce il profilo resta (così basta rilanciare). Il comando gira
  prima di caricare la configurazione, perché serve proprio quando il Pi è isolato.
- Interprete di frasi (`dash/frasi.py`): per timer, sveglie e luci decide il codice, non il modello.
  Il modello da 35 MB copia male i numeri e confonde accendi e spegni; durate ("1 ora e 30",
  "un quarto d'ora"), orari ("alle 8 meno un quarto"), giorni, stanze e colori si leggono invece
  con regole sicure, in pochi millisecondi invece di 2 s, e funzionano anche con il servizio
  spento. Principio: ciò che non è certo non si esegue e va al modello (nessuna regola indovina).
  Cancellare tutte le sveglie vuole una parola che lo dica; "alza il volume" non è una luce; senza
  stanza non si accende casa. Le azioni personalizzate (`needle.azioni`) vincono sulle regole,
  perché sono scritte dall'utente, e usano le stesse funzioni (`start_timer`, `set_alarm`, `lights`,
  `open_*`): il modello non le conosce (`azioni.SOLO_REGOLE`), quindi non stanno in `tools.json`.
  Non c'è "domani" per le sveglie: non hanno ancora un "una volta sola".
- Bot di Needle (`render/bot.py`): una funzione disegna la faccia sia ferma (pagina base, `t = 0`)
  sia animata (effetto `bot` di `effects.draw_fx`), così la geometria è una sola. L'umore viene
  da `NeedleWidget.umore()` e fa parte di `state_key`; la faccia dell'esito dura 6 s (`RECENTE_S`).
  La scheda non mostra più frase, funzione e confidenza: lo spazio va al bot (a sinistra, alto
  quanto la pagina) e ai bottoni delle frasi (a destra); resta una riga con esito e stato.
- Azioni di Needle (`dash/azioni.py`): il modello propone, il dashboard decide. Il thread della
  richiesta non tocca mai il dashboard: mette le chiamate in coda (`NeedleWidget.take_calls`) e le
  esegue `App.step` nel ciclo principale, dove si cambiano pagine e widget. Solo le funzioni di
  `AZIONI` (timer, sveglia, apri pagina, meteo, luci), argomenti controllati prima di creare o cambiare
  qualcosa, e nessuna funzione irreversibile (niente spegnimento). Sotto `needle.soglia` (0,6) non
  si esegue. Le funzioni sono disegnate sul modello, misurato sul Pi con 17 frasi italiane: con
  `start_timer(minutes)` e `show_page(page)` "timer di 90 secondi" avviava 90 minuti (confidenza
  0,71) e "apri sistema" non veniva riconosciuto; con una funzione per unità di tempo e una senza
  argomenti per pagina le frasi giuste passano da 10 a 12 su 17 e l'unità è sempre corretta. La
  confidenza non è tarata sull'italiano e per le funzioni senza argomenti è bassa anche quando
  la scelta è giusta (0,38–0,59), mentre timer e sveglia stanno fra 0,8 e 0,95. Due soglie, in base
  al danno di un errore: 0,6 per ciò che cambia lo stato (timer, sveglia), 0,35 per ciò che apre
  solo una pagina (`azioni.solo_pagina`). Con 0,6 per tutto i comandi di navigazione non
  funzionerebbero quasi mai; con 0,35 per tutto un timer sbagliato partirebbe. La sveglia è ogni giorno (le sveglie non hanno ancora un "una volta sola") e non si
  toglie dallo schermo, quindi al massimo 10 e mai duplicate. Frasi di prova senza sveglie: un
  tocco di curiosità non deve programmare la sveglia di domani.
- Barra delle schede (dalla 2.0, al posto dello schedario a linguette e cartelle): una capsula in basso
  a tutta larghezza con una scheda per pagina, di pari larghezza; la pagina aperta è evidenziata.
  Geometria unica in `render/folders.layout(w, h, n, current)` → `Layout(tabs, content, bar)`, usata sia dal
  disegno sia dal tocco. Il contenuto occupa tutto lo spazio sopra la barra.
- Home: ora, data, luogo e coordinate, alba/tramonto, barra della giornata, settimana n:X,
  giorno X/365 (366 negli anni bisestili), tre anelli concentrici (anno arancio, mese ambra,
  settimana crema) con una sfera in testa all'arco: `ClockWidget.cycles`.
- Schede componibili: le Impostazioni (pagina `new`, `widgets/new.py`; scheda con
  ingranaggio senza testo (con un avviso, "impostazioni"), disegnata da `folders.draw_tabs` al posto del nome, che resta "+"
  nei config) elencano solo i tipi opzionali (`new.tipi`, di norma timer, sveglia e Needle); ogni voce fa
  da interruttore, quindi una sola pagina per tipo. `App.add_page`/`remove_page` creano il widget e salvano `pages` in
  `config.local.json`; `App.page_kinds()` dice al widget cosa è già presente. Chiave della pagina
  `tipo` o `tipo#N`, sempre libera anche dopo una rimozione (più copie restano possibili da
  configurazione). La scheda resta ultima e non si può togliere.
- Tocco: bottoni individuali. Ogni modulo di pagina con bottoni espone `hits(box, widget, u)` →
  [(Box, id)] (registro `HITS`), usato da `draw` e da `CyberRenderer.hit_boxes`; `App.handle_tap`
  prova le schede della barra, poi i bottoni (un tocco entro `TAP_TOLERANCE` = 12 px vale per il più vicino),
  poi l'azione della pagina se `widget.tap_action`. Nelle Impostazioni il tocco fuori dai bottoni
  non fa nulla. Il punto grezzo è la mediana dei campioni fra appoggio e distacco, scartati il
  primo e gli ultimi due (sul resistivo sono i più sbagliati).
- Calibrazione a schermo: quattro croci al 10–12 % dai bordi, retta ai minimi quadrati per asse,
  scambio degli assi dalla correlazione più forte; rifiutata se la correlazione è < 0,9 o
  l'escursione < 300 unità grezze. `TouchCalibration.apply` la rende attiva senza riavvio; il
  risultato va in `config.local.json` (`save_local` unisce i dizionari in profondità).
- Luminosità (`dash/backlight.py`): LED vero da `/sys/class/backlight` se `max_brightness > 1`,
  altrimenti immagine scurita con una tabella (`Image.point`) prima di `display.show`. Nel
  simulatore sempre software, per non toccare lo schermo del PC. Livelli 10–100 a passi di 10.
- Alimentazione (`dash/power.py`): il Pi 3 dà solo sopra/sotto 4,63 V, non i volt. Si legge
  hwmon `rpi_volt` (nessun processo), in ripiego `vcgencmd get_throttled`; campione ogni
  `power.sample_s` (5 s) dentro `App.step`, storico di 48 colonne da un minuto (1 se nel minuto
  c'è stato un calo). Un calo conta quando comincia. Tensione bassa adesso → scheda delle
  Impostazioni rosa con "tensione bassa", visibile da ogni pagina. Nel simulatore è spento.
- Spegnimento: doppio tocco entro 4 s; la schermata "spegnimento" arriva sul pannello prima del
  comando `power.cmd` (predefinito `sudo -n /usr/bin/systemctl poweroff`, permesso da
  `/etc/sudoers.d/pi-dash` e da nient'altro). Fuori dal driver `fb` è solo simulato.
- Meteo: direzione del vento come anello della home (`pages/weather._wind_ring` → `cv.ring`): arco
  da nord in senso orario fino alla direzione **da cui** soffia il vento (convenzione meteorologica), sfera in
  testa, gradi al centro, tacca sul nord. Niente aghi né radar. `cv.panel(reserve=...)` libera lo
  spazio a destra del numero.
- Rete: byte/s da `/proc/net/dev` (tutte le schede tranne `lo`), differenza fra due campioni;
  il primo campione dopo l'avvio vale None. Storico nel widget sistema, grafico in scala sul picco.
- Meteo di un'altra città ("meteo Roma", `azioni._citta_meteo`): la città sta nel `WeatherWidget`
  (`set_city`/`clear_city`), non in `Location`, così orologio e alba/tramonto non cambiano e al
  riavvio si torna al luogo configurato. Geocoding sincrono con attesa massima 6 s (come le
  chiamate Hue nel ciclo principale): errore chiaro e meteo invariato se non trova la città.
  Cambiando città i dati vecchi si scartano e il thread scarica subito (`_wake`). La cache su
  disco resta valida solo per il luogo del dashboard (`_near`).
- Meteo: Open-Meteo (nessuna chiave), `wind_speed_unit=kn`, `timezone=auto`, 2 giorni orari;
  cache in `out/weather_cache.json`, contatore di versione per il ridisegno. Fase lunare calcolata
  localmente (mese sinodico medio).
- Posizione: `location.mode` = `auto` (predefinito: GPS da gpsd o NMEA, poi Wi-Fi con nmcli +
  BeaconDB, poi IP), `ip` (ipapi.co poi ip-api.com), `city` (geocoding Open-Meteo), `fixed`.
  L'IP da solo dava il nodo del provider (Lavinio invece di Gaeta). Con GPS e Wi-Fi il nome viene
  da Nominatim, altrimenti dal nome fisso se entro 10 km, altrimenti resta vuoto (mai il nome di
  un altro posto). `name/lat/lon` fanno da ripiego (Gaeta); cache in `out/location.json`,
  aggiornata ogni `refresh_h`, al ritmo del meteo. Cambio di posizione → dati meteo vecchi
  scartati.
- Alba/tramonto della Home: calcolo locale (funziona senza rete), nel fuso del sistema, quindi il
  Pi deve avere Europe/Rome. La pagina meteo usa i valori Open-Meteo.
- Timer: il tempo si compone con i bottoni: `presets_s` ordinati diventano "+N" che si sommano
  (anche in corsa, spostando la scadenza), "−1'" toglie un minuto senza scendere sotto zero, "C"
  azzera. Tocco sul pannello del tempo = avvia/pausa; B somma il preset più corto. All'avvio il
  primo preset con etichetta (`timer.labels`, per esempio 300 s → "PASTA"), altrimenti il primo. La barra
  si misura sul tempo impostato.
- Avvio: 5 s (la sigla "Pi-Dash" si scrive in circa 1,75 s); un tocco lo salta.
- Sistema: campioni ogni `system.sample_s`, storici di CPU e rete su 48 colonne a larghezza fissa.
- Driver `fb`: scrive nel framebuffer (RGB565 o XRGB8888), niente desktop; trova il pannello per
  nome del driver (ili9486…). Con `console_off` mette la console in modalità grafica (KDSETMODE,
  serve CAP_SYS_TTY_CONFIG: già nel servizio). Touch evdev senza dipendenze (`dash/inputs.py`).
- Con allarme attivo (sveglia/timer) qualsiasi tocco o il tasto A lo spegne, ovunque ci si trovi.
- Suono: cicalino su GPIO (`input.buzzer_pin`), altrimenti campanella del terminale (`input.sound`).
- Simulatore web con pulsanti virtuali per sviluppo senza hardware.
- Configurazione a due livelli: `DEFAULTS` ← `config.json` ← `config.local.json` (`_merge`
  ricorsivo sui dizionari, le liste si sostituiscono). Il Pi non modifica mai file in Git: così
  `git pull --ff-only` non trova conflitti.
- `aggiorna.sh`: file tracciati modificati → blocca (tranne config.json, spostato in
  config.local.json, e il file del servizio, ripristinato); test o config non validi → `git reset
  --hard` al commit precedente.
- Motion graphics: pagina base ridisegnata solo se cambia `state_key`; `App.step` compone
  `motion.fps` fotogrammi al secondo sopra di essa. Budget SPI: 480×320×16 bit ≈ 2,46 Mbit, a
  18 MHz ≈ 0,14 s per schermo intero → `fb.py` scrive solo le fasce di 16 righe cambiate.
  Numeri `live` (cpu, timer) si decodificano solo all'apertura della pagina. Con allarme attivo
  gli effetti continui si fermano. `--once` e `--screenshots` danno fotogrammi fermi.
- Da collaudare sull'hardware: overlay e framebuffer, orientamento del touch, pulsanti GPIO, cicalino,
  fluidità delle animazioni e aggiornamento parziale del pannello (damage del driver DRM).
- Griglia di disegno: misure pensate per lo schermo reale 480×320 (non più per 960×540 scalato):
  sotto i 12 px il testo diventa illeggibile sul 3,5". Con lo schedario a linguette (fino alla 0.10) con 6
  pagine restavano ~170 px utili; la barra in basso ne lascia ~266 (vedi la decisione sul design iOS 26),
  ma i pannelli bassi restano a una riga sola e la previsione meteo toglie la terza riga quando non ci sta.

## 8. Design iOS 26 (versione 2.0)
- Stile: iOS 26 scuro. Fondo nero, schede piatte `#1c1c1e` con angoli grandi (`GRID.radius` 16), colori di
  sistema iOS nella `PALETTE` (stessi nomi di prima, più `blue` e `green`: `pink` è ora il rosso di sistema).
  Niente ombre né bordi: su un 3,5" a 480×320 il Liquid Glass vero (trasparenze, sfocature) costerebbe
  troppo in disegno e in banda SPI; restano forma, colore e tipografia.
- Font: Inter al posto di Space Grotesk e Space Mono (rimossi). È l'alternativa libera (OFL) a San Francisco,
  il carattere di iOS, che non si può ridistribuire; un solo font basta, la gerarchia la fanno peso e misura.
- Barra delle schede in basso al posto delle linguette: lascia più spazio ai contenuti, ~266 px invece di
  ~170 con 6 pagine, perché non c'è più la pila di linguette sopra e sotto la pagina. L'ingranaggio delle
  Impostazioni è senza testo, come le icone di iOS.
- Geometria del tocco cambiata: le schede ora sono in basso e a tutta larghezza; chi aveva tarature o
  automazioni basate sulle vecchie posizioni delle linguette deve rivederle (la calibrazione del touch
  resta valida, non dipende dal disegno).
- Bottone "wi-fi" nelle Impostazioni (riga sistema): riprova il collegamento già salvato con
  `wifi.riconnetti` (`nmcli radio wifi on` + `nmcli device connect <interfaccia>`), perché a volte il Pi si
  accende e non si aggancia alla rete e finora serviva spegnerlo e riaccenderlo. Senza `sudo`: l'utente del
  dashboard sta nel gruppo `netdev`, che può gestire il Wi-Fi (nessuna regola sudoers da installare). Non
  tocca le credenziali; il risultato (indirizzo IP o errore) compare nella riga di stato.
- Vetro (liquid glass) senza trasparenza vera: Pillow non ha alfa sul framebuffer, quindi `Canvas.solid` sfoca il
  pezzo di fondo sotto il pannello e lo mescola con una sfumatura della tinta; `backdrop()` dà il fondo con due
  aloni (cache per dimensione). Pochi colori: arancio come accento, rosso solo per gli avvisi.
