"""Terminale SSH dal telefono: host salvati, shell interattiva e file, serviti dal Pi.

Il telefono apre una pagina web del Pi (HTTPS, porta `terminale.porta`): elenco degli host,
terminale vero (xterm.js nel browser, `ssh` in un pseudo-terminale sul Pi) e file (elenco,
scarica, carica, nuova cartella). Il Pi fa da ponte: le chiavi SSH stanno solo in `~/.ssh` del Pi,
il telefono non ne ha bisogno. Le password non si salvano mai: si scrivono nel terminale, che le
passa a `ssh` come una tastiera.

Sicurezza: solo rete locale (gli indirizzi fuori da `RETI_LOCALI` ricevono 403), solo HTTPS
(senza certificato il server non parte), codice d'accesso lungo `terminale.token` (creato al primo
avvio in `config.local.json`). Il server lo avvia la scheda Terminale: senza scheda nessuna porta.

Nessuna libreria nuova: `ssh` e `ssh-keygen` del sistema, `pty` e `http.server` di Python.
"""
from __future__ import annotations

import base64
import errno
import fcntl
import hmac
import ipaddress
import json
import logging
import os
import pty
import pwd
import re
import secrets
import select
import shlex
import signal
import socket
import ssl
import struct
import subprocess
import termios
import threading
import time
import warnings
from dataclasses import asdict, dataclass, field
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, quote, urlsplit

from .voce import FONT_FILES, FONTS, _ip_locale, _Server

log = logging.getLogger(__name__)

LOCALE = "pi"                 # id dell'host "questo Pi": shell locale, niente ssh
MAX_HOST = 24
MAX_COMANDI = 12              # comandi rapidi per host
MAX_SESSIONI = 4
BUFFER = 512 * 1024           # byte di uscita tenuti per sessione (si riprende dopo un ricaricamento)
ATTESA_S = 20.0               # attesa massima di una lettura (long polling)
INATTIVA_S = 30 * 60          # sessione che nessuno legge da 30 minuti: chiusa
FINITA_S = 5 * 60             # sessione terminata: resta visibile 5 minuti
MAX_CORPO = 64 * 1024         # richieste JSON
MAX_FILE = 1024 ** 3          # caricamento: 1 GB
MAX_VOCI = 2000               # voci di una cartella
COMANDO_S = 20                # timeout di elenco e nuova cartella
BLOCCO = 64 * 1024
LETTURA_S = 0.2               # attesa di una lettura dal terminale prima di controllare il programma
FINE_S = 2.0                  # programma finito: attesa massima dei processi rimasti sul terminale
STATIC = Path(__file__).resolve().parent / "static" / "xterm"
STATIC_FILES = {"/static/xterm.js": ("xterm.js", "text/javascript; charset=utf-8"),
                "/static/xterm.css": ("xterm.css", "text/css; charset=utf-8"),
                "/static/addon-fit.js": ("addon-fit.js", "text/javascript; charset=utf-8")}

# Solo la rete di casa: privati IPv4 (RFC 1918), loopback, link-local, ULA e link-local IPv6.
# Niente 100.64.0.0/10 (Tailscale e CGNAT dei provider): il terminale non esce dalla LAN.
RETI_LOCALI = tuple(ipaddress.ip_network(n) for n in (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8", "169.254.0.0/16",
    "::1/128", "fc00::/7", "fe80::/10"))

_NOME_HOST = re.compile(r"^[A-Za-z0-9_.:\[\]%-]{1,253}$")
# spazi ammessi (utenti Windows, "mario rossi"), mai seguiti da "-": ssh li rifiuta
_UTENTE = re.compile(r"^[A-Za-z_](?:[A-Za-z0-9_.-]| (?!-)){0,31}$")


def locale(ip: str) -> bool:
    """True se l'indirizzo del client è della rete locale (anche IPv4 dentro IPv6)."""
    try:
        a = ipaddress.ip_address(ip.split("%")[0])
    except ValueError:
        return False
    if isinstance(a, ipaddress.IPv6Address) and a.ipv4_mapped is not None:
        a = a.ipv4_mapped
    return any(a in rete for rete in RETI_LOCALI)


# --- host salvati --------------------------------------------------------------
@dataclass(frozen=True)
class Host:
    """Un dispositivo da raggiungere: `indirizzo` vuoto = questo Pi (shell locale)."""
    id: str
    nome: str
    indirizzo: str = ""
    utente: str = ""
    porta: int = 22
    comandi: tuple[str, ...] = field(default_factory=tuple)

    @property
    def locale(self) -> bool:
        return self.id == LOCALE

    @property
    def destinazione(self) -> str:
        return f"{self.utente}@{self.indirizzo}" if self.utente else self.indirizzo

    def per_cfg(self) -> dict[str, Any]:
        d = asdict(self)
        d["comandi"] = list(self.comandi)
        d.pop("id")
        return d

    def per_pagina(self) -> dict[str, Any]:
        return {**asdict(self), "comandi": list(self.comandi), "locale": self.locale}


def _testo(v: Any, nome: str, massimo: int) -> str:
    if not isinstance(v, str):
        raise ValueError(f"{nome}: serve un testo")
    v = " ".join("".join(c if c.isprintable() else " " for c in v).split())
    if len(v) > massimo:
        raise ValueError(f"{nome}: al massimo {massimo} caratteri")
    return v


def valida_host(d: Any) -> dict[str, Any]:
    """Voce di `terminale.dispositivi` controllata: nome, indirizzo, utente, porta, comandi.

    Indirizzo e utente non possono iniziare con "-": arrivano come argomenti a `ssh`.
    Solleva ValueError con un messaggio da mostrare.
    """
    if not isinstance(d, dict):
        raise ValueError("ogni host è un oggetto con nome e indirizzo")
    nome = _testo(d.get("nome", ""), "nome", 24)
    indirizzo = _testo(d.get("indirizzo", ""), "indirizzo", 253)   # spazi interni: rifiutati sotto
    utente = _testo(d.get("utente", ""), "utente", 32)
    if not indirizzo or not _NOME_HOST.match(indirizzo) or indirizzo.startswith("-"):
        raise ValueError("indirizzo non valido (es. 192.168.1.20 o barca.local)")
    if utente and not _UTENTE.match(utente):
        raise ValueError("utente non valido (es. pi)")
    porta = d.get("porta", 22)
    if isinstance(porta, str) and porta.strip().isdigit():
        porta = int(porta)
    if isinstance(porta, bool) or not isinstance(porta, int) or not 1 <= porta <= 65535:
        raise ValueError("porta fra 1 e 65535 (di solito 22)")
    comandi = d.get("comandi", [])
    if isinstance(comandi, str):
        comandi = comandi.splitlines()
    if not isinstance(comandi, list):
        raise ValueError("comandi: una lista di righe")
    comandi = [c for c in (_testo(c, "comando", 200) for c in comandi) if c]
    if len(comandi) > MAX_COMANDI:
        raise ValueError(f"al massimo {MAX_COMANDI} comandi rapidi per host")
    return {"nome": nome or indirizzo, "indirizzo": indirizzo, "utente": utente, "porta": porta,
            "comandi": comandi}


def _slug(nome: str, presi: set[str]) -> str:
    base = "".join(c if c.isalnum() else "-" for c in nome.lower()).strip("-")[:20] or "host"
    s, n = base, 1
    while s in presi or s == LOCALE:
        n += 1
        s = f"{base}-{n}"
    return s


class Rubrica:
    """Host salvati, condivisi fra la scheda (thread del dashboard) e il server (thread HTTP)."""

    def __init__(self, cfg: dict[str, Any], salva: Callable[[dict[str, Any]], Any] = lambda c: None,
                 nome_locale: str | None = None) -> None:
        self._lock = threading.Lock()
        self.salva = salva
        self.con_locale = bool(cfg.get("locale", True))
        self.nome_locale = nome_locale or socket.gethostname() or "questo pi"
        self._host: list[Host] = []
        presi: set[str] = set()
        for voce in cfg.get("dispositivi") or []:
            try:
                d = valida_host(voce)
            except ValueError as exc:
                log.warning("terminale: host scartato (%s): %s", exc, voce)
                continue
            h = Host(_slug(d["nome"], presi), d["nome"], d["indirizzo"], d["utente"], d["porta"],
                     tuple(d["comandi"]))
            presi.add(h.id)
            self._host.append(h)
        self._version = 0

    @property
    def version(self) -> int:
        return self._version

    def elenco(self) -> list[Host]:
        """Questo Pi (se `terminale.locale`) e poi gli host salvati, nell'ordine."""
        with self._lock:
            out = list(self._host)
        if self.con_locale:
            out.insert(0, Host(LOCALE, self.nome_locale))
        return out

    def trova(self, hid: str) -> Host | None:
        return next((h for h in self.elenco() if h.id == hid), None)

    def _salva(self) -> None:
        with self._lock:
            lista = [h.per_cfg() for h in self._host]
            self._version += 1
        try:
            self.salva({"terminale": {"dispositivi": lista}})
        except OSError as exc:
            log.error("terminale: host non salvati: %s", exc)

    def metti(self, dati: Any) -> Host:
        """Aggiunge un host, o cambia quello con lo stesso `id`; lo salva in config.local.json."""
        d = valida_host(dati)
        hid = dati.get("id") if isinstance(dati, dict) else None
        with self._lock:
            i = next((n for n, h in enumerate(self._host) if hid and h.id == hid), None)
            if i is None:
                if len(self._host) >= MAX_HOST:
                    raise ValueError(f"al massimo {MAX_HOST} host")
                hid = _slug(d["nome"], {h.id for h in self._host})
            h = Host(str(hid), d["nome"], d["indirizzo"], d["utente"], d["porta"], tuple(d["comandi"]))
            if i is None:
                self._host.append(h)
            else:
                self._host[i] = h
        self._salva()
        return h

    def togli(self, hid: str) -> bool:
        with self._lock:
            prima = len(self._host)
            self._host = [h for h in self._host if h.id != hid]
            tolto = len(self._host) != prima
        if tolto:
            self._salva()
        return tolto


# --- comandi per un host -----------------------------------------------------------
def opzioni_ssh(h: Host, batch: bool) -> list[str]:
    """Opzioni comuni; `batch`: niente domande (file), host nuovi accettati alla prima volta."""
    out = ["ssh", "-p", str(h.porta), "-o", "ServerAliveInterval=30", "-o", "ServerAliveCountMax=3",
           "-o", "ConnectTimeout=8"]
    if batch:
        out += ["-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=accept-new"]
    return out


def argv_comando(h: Host, comando: str) -> list[str]:
    """Riga di shell `comando` eseguita sull'host (in locale con `sh -c`)."""
    if h.locale:
        return ["sh", "-c", comando]
    return opzioni_ssh(h, batch=True) + [h.destinazione, comando]


def chiave_privata() -> Path:
    return Path.home() / ".ssh" / "id_ed25519"


def chiave_pubblica(percorso: Path | None = None) -> str:
    """Chiave pubblica del Pi ("" se non c'è ancora)."""
    p = (percorso or chiave_privata()).with_suffix(".pub")
    try:
        return p.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def crea_chiave(percorso: Path | None = None, esegui: Callable[..., Any] = subprocess.run) -> str:
    """Crea la chiave ed25519 del Pi se manca (senza passphrase: la usa il servizio)."""
    p = percorso or chiave_privata()
    if not p.exists():
        p.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        esegui(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C",
                f"pi-dash@{socket.gethostname()}", "-f", str(p)],
               check=True, capture_output=True, timeout=30)
    return chiave_pubblica(p)


def argv_sessione(h: Host, modo: str = "shell") -> tuple[list[str], str | None]:
    """Programma da avviare nel pseudo-terminale e cartella di partenza.

    `shell`: shell di login in locale, `ssh` interattivo per gli altri (le domande, come la
    password o la chiave di un host nuovo, si rispondono nel terminale). `chiave`: `ssh-copy-id`,
    che chiede la password dell'host una volta e da lì in poi basta la chiave del Pi.
    """
    if modo == "chiave":
        if h.locale:
            raise ValueError("questo pi non ha bisogno della chiave")
        return (["ssh-copy-id", "-i", str(chiave_privata().with_suffix(".pub")), "-p", str(h.porta),
                 "-o", "ConnectTimeout=8", h.destinazione], None)
    if modo != "shell":
        raise ValueError("modo sconosciuto")
    if h.locale:
        shell = pwd.getpwuid(os.getuid()).pw_shell or "/bin/bash"
        return [shell, "-l"], str(Path.home())
    return opzioni_ssh(h, batch=False) + [h.destinazione], None


def errore_ssh(stderr: str, rc: int) -> str:
    """Messaggio breve per il telefono dagli errori di `ssh` in modo batch."""
    s = stderr.lower()
    if "permission denied" in s:
        return "accesso negato: copia la chiave del pi su questo host (modifica → copia la chiave)"
    if "host key verification failed" in s or "identification has changed" in s:
        return "la chiave dell'host è cambiata: controlla ~/.ssh/known_hosts sul pi"
    if "could not resolve" in s or "name or service not known" in s:
        return "indirizzo sconosciuto"
    if "connection refused" in s:
        return "l'host rifiuta la connessione: ssh acceso?"
    if "timed out" in s or "no route" in s or "unreachable" in s:
        return "host non raggiungibile"
    righe = [r.strip() for r in stderr.splitlines() if r.strip()]
    return (righe[-1] if righe else f"errore {rc}")[:200]


# --- file ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Voce:
    nome: str
    tipo: str      # "d" cartella, "f" file, "l" collegamento, "?" altro
    dim: int
    mod: float     # secondi dall'epoca


def comando_elenco(percorso: str) -> str:
    """Cartella corrente (NUL) e voci con `find -printf` (GNU: Linux, Raspberry, NAS)."""
    cd = f"cd -- {shlex.quote(percorso)} || exit 3; " if percorso else "cd || exit 3; "
    return (cd + "printf '%s\\0' \"$PWD\"; "
            f"find . -mindepth 1 -maxdepth 1 -printf '%y\\t%s\\t%T@\\t%f\\0' 2>/dev/null | head -z -n {MAX_VOCI}")


def leggi_elenco(out: bytes) -> tuple[str, list[Voce]]:
    """Uscita di `comando_elenco` → (cartella, voci: prima le cartelle, poi per nome)."""
    parti = out.split(b"\0")
    cartella = parti[0].decode("utf-8", errors="replace") if parti else ""
    voci = []
    for p in parti[1:]:
        if not p:
            continue
        campi = p.decode("utf-8", errors="replace").split("\t", 3)
        if len(campi) != 4:
            continue
        tipo, dim, mod, nome = campi
        try:
            voci.append(Voce(nome, tipo if tipo in ("d", "f", "l") else "?", int(dim), float(mod)))
        except ValueError:
            continue
    voci.sort(key=lambda v: (v.tipo != "d", v.nome.lower()))
    return cartella, voci


def nome_file(nome: Any) -> str:
    """Nome di un file da caricare o di una cartella nuova: niente "/", niente "." o ".."."""
    if not isinstance(nome, str):
        raise ValueError("nome mancante")
    nome = nome.strip()
    if (not nome or nome in (".", "..") or "/" in nome or "\0" in nome or len(nome.encode()) > 255
            or not all(c.isprintable() for c in nome)):
        raise ValueError("nome non valido")
    return nome


def unisci(cartella: str, nome: str) -> str:
    return (cartella.rstrip("/") or "") + "/" + nome if cartella else nome


def comando_carica(destinazione: str, n: int) -> str:
    """Scrive stdin in un file temporaneo, controlla i byte e solo allora lo rinomina: un
    caricamento interrotto non lascia un file a metà al posto di quello vecchio."""
    q = shlex.quote(destinazione)
    return (f"t={shlex.quote(destinazione + '.pidash-tmp')}; trap 'rm -f \"$t\"' EXIT HUP INT TERM; "
            f"cat > \"$t\" || exit 4; [ \"$(wc -c < \"$t\")\" -eq {int(n)} ] || exit 5; "
            f"mv -f -- \"$t\" {q}")


# --- file su Windows ------------------------------------------------------------------
# Il server OpenSSH di Windows non ha `find`, `cat` e `mv`: gli stessi quattro comandi in
# PowerShell, con la stessa uscita e gli stessi codici. Lo script viaggia in base64 (nessun
# problema di virgolette fra cmd e PowerShell), e così i percorsi dentro lo script.
def _powershell(script: str) -> str:
    testa = "$ErrorActionPreference='Stop';$ProgressPreference='SilentlyContinue';"
    codice = base64.b64encode((testa + script).encode("utf-16-le")).decode("ascii")
    return "powershell -NoProfile -NonInteractive -EncodedCommand " + codice


def _ps(testo: str) -> str:
    """Espressione PowerShell che vale `testo`, qualunque carattere contenga."""
    b = base64.b64encode(testo.encode("utf-8")).decode("ascii")
    return f"[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{b}'))"


def windows_elenco(percorso: str) -> str:
    return _powershell(
        f"try{{$p={_ps(percorso)};if(-not $p){{$p=$env:USERPROFILE}};"
        "if($p -match '^[A-Za-z]:$'){$p+='/'};$d=Get-Item -LiteralPath $p -Force;"
        "if(-not $d.PSIsContainer){exit 3};$z=[string][char]0;$t=[string][char]9;"
        "$r=($d.FullName -replace '\\\\','/')+$z;"
        f"Get-ChildItem -LiteralPath $d.FullName -ErrorAction SilentlyContinue|Select-Object -First {MAX_VOCI}|"
        "ForEach-Object{$k='f';$n=$_.Length;if($_.PSIsContainer){$k='d';$n=0};"
        "$m=([DateTimeOffset]$_.LastWriteTimeUtc).ToUnixTimeSeconds();$r+=$k+$t+$n+$t+$m+$t+$_.Name+$z};"
        "$b=[Text.Encoding]::UTF8.GetBytes($r);[Console]::OpenStandardOutput().Write($b,0,$b.Length)"
        "}catch{exit 3}")


def windows_scarica(percorso: str) -> str:
    return _powershell(
        f"try{{$f=[IO.File]::OpenRead({_ps(percorso)});$o=[Console]::OpenStandardOutput();"
        "$f.CopyTo($o);$o.Flush();$f.Close()}catch{exit 1}")


def windows_carica(destinazione: str, n: int) -> str:
    """Come `comando_carica`: file temporaneo, controllo dei byte, poi sostituzione."""
    return _powershell(
        f"$d={_ps(destinazione)};$t=$d+'.pidash-tmp';try{{$f=[IO.File]::Create($t);"
        "[Console]::OpenStandardInput().CopyTo($f);$f.Close();"
        f"if((Get-Item -LiteralPath $t -Force).Length -ne {int(n)}){{exit 5}};"
        "Move-Item -LiteralPath $t -Destination $d -Force}catch{exit 4}"
        "finally{if(Test-Path -LiteralPath $t){Remove-Item -LiteralPath $t -Force}}")


def windows_cartella(destinazione: str) -> str:
    return _powershell(
        f"$d={_ps(destinazione)};if(Test-Path -LiteralPath $d){{[Console]::Error.WriteLine('esiste già');exit 1}};"
        "try{[void][IO.Directory]::CreateDirectory($d)}"
        "catch{[Console]::Error.WriteLine('percorso non scrivibile');exit 1}")


# --- sessioni ----------------------------------------------------------------------
class Sessione:
    """Un programma in un pseudo-terminale, con l'uscita tenuta in memoria (gli ultimi `BUFFER`)."""

    def __init__(self, sid: str, titolo: str, host: str, argv: list[str], cwd: str | None,
                 cols: int = 80, rows: int = 24, clock: Callable[[], float] = time.monotonic) -> None:
        self.id, self.titolo, self.host = sid, titolo, host
        self._clock = clock
        self._cond = threading.Condition()
        self._buf = bytearray()
        self._inizio = 0                 # posizione assoluta del primo byte di `_buf`
        self.finita = False
        self.codice: int | None = None
        self.toccata = clock()
        self.finita_t = 0.0
        env = {**os.environ, "TERM": "xterm-256color", "COLORTERM": "truecolor"}
        env.setdefault("LANG", "C.UTF-8")
        # Il Pi tiene aperto anche il lato "slave" finché il programma non è uscito e l'uscita non è
        # stata letta tutta: se l'ultimo a chiuderlo fosse il programma, Linux potrebbe chiudere il
        # terminale con dati ancora da leggere (oltre i 4 kB del buffer andrebbero persi).
        fd, slave = pty.openpty()
        with warnings.catch_warnings():  # fork con thread attivi: il figlio fa solo exec
            warnings.simplefilter("ignore", DeprecationWarning)
            pid = os.fork()
        if pid == 0:   # figlio: sessione nuova con il terminale come controllo, poi exec
            try:
                os.close(fd)
                os.login_tty(slave)
                if cwd:
                    os.chdir(cwd)
                os.execvpe(argv[0], argv, env)
            except BaseException:
                os.write(2, f"impossibile avviare {argv[0]}\r\n".encode())
            finally:
                os._exit(127)
        self.pid, self.fd, self._slave = pid, fd, slave
        self._uscito: int | None = None    # codice d'uscita, appena il programma è finito
        self.dimensioni(cols, rows)
        threading.Thread(target=self._leggi, name=f"term-{sid}", daemon=True).start()

    @property
    def fine(self) -> int:
        return self._inizio + len(self._buf)

    def _esce(self) -> bool:
        """True quando il programma è finito (codice in `_uscito`), senza bloccare."""
        if self._uscito is None:
            try:
                pid, stato = os.waitpid(self.pid, os.WNOHANG)
            except ChildProcessError:
                pid, stato = self.pid, 0
            if pid:
                self._uscito = os.waitstatus_to_exitcode(stato)
        return self._uscito is not None

    def _leggi(self) -> None:
        """Legge finché c'è uscita; a programma finito e nulla da leggere chiude il lato slave
        e aspetta la fine (EIO), al massimo `FINE_S` se un processo rimasto lo tiene aperto."""
        slave_chiuso, quiete = False, 0.0
        while True:
            pronto, _, _ = select.select([self.fd], [], [], LETTURA_S)
            if not pronto:
                if not slave_chiuso and self._esce():
                    os.close(self._slave)
                    slave_chiuso = True
                elif slave_chiuso:
                    quiete += LETTURA_S
                    if quiete >= FINE_S:
                        break
                continue
            try:
                dati = os.read(self.fd, BLOCCO)
            except OSError:          # EIO: nessuno ha più il terminale aperto
                dati = b""
            if not dati:
                break
            quiete = 0.0
            with self._cond:
                self._buf += dati
                if len(self._buf) > BUFFER:
                    via = len(self._buf) - BUFFER
                    del self._buf[:via]
                    self._inizio += via
                self._cond.notify_all()
        for f in ([self.fd] if slave_chiuso else [self.fd, self._slave]):
            try:
                os.close(f)
            except OSError:
                pass
        if self._uscito is None:     # terminale chiuso prima del programma: si aspetta il codice
            try:
                self._uscito = os.waitstatus_to_exitcode(os.waitpid(self.pid, 0)[1])
            except ChildProcessError:
                pass
        with self._cond:
            self.finita, self.codice, self.finita_t = True, self._uscito, self._clock()
            self._cond.notify_all()

    def leggi(self, da: int, attesa: float = ATTESA_S) -> dict[str, Any]:
        """Uscita dalla posizione `da` in poi; aspetta fino ad `attesa` secondi se non c'è nulla."""
        scadenza = self._clock() + attesa
        with self._cond:
            self.toccata = self._clock()
            while self.fine <= da and not self.finita:
                resto = scadenza - self._clock()
                if resto <= 0 or not self._cond.wait(resto):
                    break
            inizio = max(da, self._inizio)
            if da > self.fine:     # posizione di un'altra sessione o futura: si riparte dall'inizio
                inizio = self._inizio
            dati = bytes(self._buf[inizio - self._inizio:])
            return {"dati": base64.b64encode(dati).decode("ascii"), "fine": self.fine,
                    "perso": da < self._inizio, "finita": self.finita, "codice": self.codice}

    def scrivi(self, dati: bytes) -> None:
        if self.finita:
            return
        self.toccata = self._clock()
        vista = memoryview(dati)
        while vista:
            try:
                n = os.write(self.fd, vista)
            except OSError as exc:
                if exc.errno == errno.EAGAIN:
                    time.sleep(0.01)
                    continue
                return
            vista = vista[n:]

    def dimensioni(self, cols: int, rows: int) -> None:
        cols, rows = max(10, min(500, int(cols))), max(4, min(200, int(rows)))
        try:
            fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
        except OSError:
            pass

    def chiudi(self) -> None:
        """SIGHUP al gruppo del programma (come chiudere la finestra), poi SIGKILL se resiste."""
        if self.finita:
            return
        for sig, pausa in ((signal.SIGHUP, 1.0), (signal.SIGKILL, 0.0)):
            try:
                os.killpg(self.pid, sig)
            except (ProcessLookupError, PermissionError):
                return
            with self._cond:
                if self._cond.wait_for(lambda: self.finita, pausa) or not pausa:
                    return

    def info(self) -> dict[str, Any]:
        return {"id": self.id, "titolo": self.titolo, "host": self.host, "finita": self.finita,
                "codice": self.codice}


class Terminali:
    """Sessioni aperte (al massimo `MAX_SESSIONI`); quelle abbandonate si chiudono da sole."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._lock = threading.Lock()
        self._s: dict[str, Sessione] = {}
        self._clock = clock

    def apri(self, h: Host, modo: str, cols: int, rows: int) -> Sessione:
        argv, cwd = argv_sessione(h, modo)
        self.pulisci()
        with self._lock:
            if sum(not s.finita for s in self._s.values()) >= MAX_SESSIONI:
                raise ValueError(f"già {MAX_SESSIONI} terminali aperti: chiudine uno")
            sid = secrets.token_hex(6)
            titolo = h.nome + (" · chiave" if modo == "chiave" else "")
            s = self._s[sid] = Sessione(sid, titolo, h.id, argv, cwd, cols, rows, self._clock)
        log.info("terminale: aperto %s (%s)", titolo, h.id)
        return s

    def trova(self, sid: Any) -> Sessione | None:
        with self._lock:
            return self._s.get(sid) if isinstance(sid, str) else None

    def chiudi(self, sid: str) -> None:
        with self._lock:
            s = self._s.pop(sid, None)
        if s is not None:
            s.chiudi()

    def elenco(self) -> list[Sessione]:
        self.pulisci()
        with self._lock:
            return list(self._s.values())

    def attive(self) -> int:
        with self._lock:
            return sum(not s.finita for s in self._s.values())

    def pulisci(self) -> None:
        adesso = self._clock()
        with self._lock:
            via = [k for k, s in self._s.items()
                   if (s.finita and adesso - s.finita_t > FINITA_S)
                   or (not s.finita and adesso - s.toccata > INATTIVA_S)]
            tolte = [self._s.pop(k) for k in via]
        for s in tolte:
            s.chiudi()

    def chiudi_tutte(self) -> None:
        with self._lock:
            tutte, self._s = list(self._s.values()), {}
        for s in tutte:
            s.chiudi()


# --- server ------------------------------------------------------------------------
def codice(cfg: dict[str, Any], salva: Callable[[dict[str, Any]], Any]) -> str:
    """Codice d'accesso del terminale: `terminale.token`, altrimenti uno nuovo e lungo (144 bit),
    salvato in `config.local.json` perché il QR già inquadrato resti valido."""
    token = str(cfg.get("token") or "")
    if not token:
        token = secrets.token_urlsafe(18)
        try:
            salva({"terminale": {"token": token}})
        except OSError as exc:
            log.warning("terminale: codice d'accesso non salvato: %s", exc)
        cfg["token"] = token
    return token


class TerminaleServer:
    """Pagina del terminale e API: host, sessioni (`/api/term/*`), file (`/api/file/*`)."""

    def __init__(self, token: str, rubrica: Rubrica, tls: ssl.SSLContext | None,
                 terminali: Terminali | None = None,
                 esegui: Callable[..., Any] = subprocess.Popen) -> None:
        if not token:
            raise ValueError("serve un codice d'accesso")
        self.token = token
        self.rubrica = rubrica
        self.terminali = terminali or Terminali()
        self.https = tls is not None
        self._tls = tls
        self._popen = esegui
        self._windows: dict[tuple[str, int], bool] = {}
        self._server: _Server | None = None
        self.porta = 0
        self._handler = self._crea_handler()

    # --- operazioni (fuori dall'HTTP, così si provano da sole) -------------------
    def stato(self) -> dict[str, Any]:
        return {"host": [h.per_pagina() for h in self.rubrica.elenco()],
                "chiave": chiave_pubblica(),
                "sessioni": [s.info() for s in self.terminali.elenco()],
                "max_sessioni": MAX_SESSIONI}

    def esegui(self, h: Host, comando: str, ingresso: bytes | None = None) -> tuple[int, bytes, str]:
        p = self._popen(argv_comando(h, comando), stdin=subprocess.PIPE if ingresso is not None
                        else subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            out, err = p.communicate(ingresso, timeout=COMANDO_S)
        except subprocess.TimeoutExpired:
            p.kill()
            p.communicate()
            return -1, b"", "tempo scaduto: host lento o non raggiungibile"
        return p.returncode, out, err.decode("utf-8", errors="replace")

    def windows(self, h: Host) -> bool:
        """True se l'host è un PC Windows; si chiede una volta sola (se ssh risponde)."""
        if h.locale:
            return False
        chiave = (h.destinazione, h.porta)
        if chiave not in self._windows:
            # cmd espande %OS%, PowerShell $env:OS, sh nessuno dei due
            rc, out, _ = self.esegui(h, "echo %OS% $env:OS")
            if rc != 0:
                return False
            self._windows[chiave] = b"Windows_NT" in out
        return self._windows[chiave]

    def elenco_file(self, h: Host, percorso: str) -> dict[str, Any]:
        comando = windows_elenco if self.windows(h) else comando_elenco
        rc, out, err = self.esegui(h, comando(percorso))
        if rc == 3:
            raise ValueError("cartella non trovata o non leggibile")
        if rc != 0 and not out:
            raise ValueError(errore_ssh(err, rc))
        cartella, voci = leggi_elenco(out)
        return {"percorso": cartella, "voci": [asdict(v) for v in voci],
                "troncato": len(voci) >= MAX_VOCI}

    def nuova_cartella(self, h: Host, cartella: str, nome: str) -> None:
        dest = unisci(cartella, nome_file(nome))
        comando = windows_cartella(dest) if self.windows(h) else f"mkdir -- {shlex.quote(dest)}"
        rc, _, err = self.esegui(h, comando)
        if rc != 0:
            raise ValueError(errore_ssh(err, rc) if rc == 255 else "cartella non creata: " +
                             (err.strip().splitlines() or [f"errore {rc}"])[-1][:160])

    # --- HTTP ------------------------------------------------------------------
    def _crea_handler(self) -> type[BaseHTTPRequestHandler]:
        srv = self
        pagina = PAGINA.encode("utf-8")

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"   # connessioni riusate: una stretta di mano TLS, non una per tasto
            timeout = 75

            def handle(self) -> None:
                if not locale(str(self.client_address[0])):
                    log.warning("terminale: rifiutato %s (fuori dalla rete locale)", self.client_address[0])
                    return    # chiusura senza risposta: dall'esterno non si vede nemmeno il TLS
                if isinstance(self.request, ssl.SSLSocket):
                    try:
                        self.request.do_handshake()
                    except (OSError, ssl.SSLError) as exc:
                        log.debug("terminale: TLS: %s", exc)
                        return
                super().handle()

            def _send(self, code: int, body: bytes = b"", ctype: str = "application/json",
                      extra: dict[str, str] | None = None) -> None:
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Referrer-Policy", "no-referrer")
                for k, v in (extra or {}).items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if body:
                    self.wfile.write(body)

            def _json(self, code: int, data: dict[str, Any]) -> None:
                self._send(code, json.dumps(data, ensure_ascii=False).encode("utf-8"))

            def _q(self) -> dict[str, str]:
                return {k: v[0] for k, v in parse_qs(urlsplit(self.path).query).items()}

            def _autorizzato(self, da_url: bool = False) -> bool:
                dato = self.headers.get("X-Token") or (self._q().get("t", "") if da_url else "")
                return hmac.compare_digest(dato.encode("utf-8"), srv.token.encode("utf-8"))

            def _corpo(self) -> Any:
                try:
                    n = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    n = -1
                if not 0 <= n <= MAX_CORPO:
                    self.close_connection = True   # corpo non letto: la connessione non si riusa
                    raise ValueError("richiesta troppo grande")
                if n == 0:
                    return {}
                try:
                    return json.loads(self.rfile.read(n).decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    raise ValueError("richiesta non valida") from exc

            def _host(self, hid: Any) -> Host:
                h = srv.rubrica.trova(hid) if isinstance(hid, str) else None
                if h is None:
                    raise LookupError("host sconosciuto")
                return h

            def _sessione(self, sid: Any) -> Sessione:
                s = srv.terminali.trova(sid)
                if s is None:
                    raise LookupError("terminale chiuso")
                return s

            def do_GET(self) -> None:  # noqa: N802
                path = urlsplit(self.path).path
                if path == "/":
                    self._send(200, pagina, "text/html; charset=utf-8",
                               {"Content-Security-Policy": CSP})
                elif path in STATIC_FILES or path in FONT_FILES:
                    nome, tipo = STATIC_FILES.get(path) or (FONT_FILES[path], "font/ttf")
                    cartella = STATIC if path in STATIC_FILES else FONTS
                    try:
                        self._send(200, (cartella / nome).read_bytes(), tipo,
                                   {"Cache-Control": "max-age=86400"})
                    except OSError:
                        self._send(404)
                elif path == "/icona.png":
                    self._send(200, icona(), "image/png")
                elif path == "/api/file/scarica":   # link del browser: il codice è nell'indirizzo
                    if not self._autorizzato(da_url=True):
                        self._json(403, {"errore": "codice mancante o sbagliato"})
                        return
                    self._scarica()
                elif path.startswith("/api/"):
                    if not self._autorizzato():
                        self._json(403, {"errore": "codice mancante o sbagliato"})
                        return
                    self._api_get(path)
                else:
                    self._send(404)

            def _api_get(self, path: str) -> None:
                q = self._q()
                try:
                    if path == "/api/stato":
                        self._json(200, srv.stato())
                    elif path == "/api/term/leggi":
                        da = int(q.get("da", "0") or 0)
                        self._json(200, self._sessione(q.get("s")).leggi(da))
                    elif path == "/api/file/elenco":
                        self._json(200, srv.elenco_file(self._host(q.get("h")), q.get("p", "")))
                    else:
                        self._send(404)
                except LookupError as exc:
                    self._json(404, {"errore": str(exc).strip("'\"")})
                except ValueError as exc:
                    self._json(400, {"errore": str(exc)})

            def do_POST(self) -> None:  # noqa: N802
                path = urlsplit(self.path).path
                if not path.startswith("/api/") or not self._autorizzato():
                    self.close_connection = True   # corpo non letto: la connessione non si riusa
                    self._json(403 if path.startswith("/api/") else 404,
                               {"errore": "codice mancante o sbagliato"})
                    return
                if path == "/api/file/carica":
                    self._carica()
                    return
                try:
                    d = self._corpo()
                    if not isinstance(d, dict):
                        raise ValueError("richiesta non valida")
                    if path == "/api/host":
                        srv.rubrica.metti(d)
                        self._json(200, srv.stato())
                    elif path == "/api/host/togli":
                        srv.rubrica.togli(str(d.get("id", "")))
                        self._json(200, srv.stato())
                    elif path == "/api/chiave":
                        try:
                            crea_chiave()
                        except (OSError, subprocess.SubprocessError) as exc:
                            raise ValueError(f"chiave non creata: {exc}") from exc
                        self._json(200, srv.stato())
                    elif path == "/api/term/apri":
                        modo = str(d.get("modo") or "shell")
                        h = self._host(d.get("host"))
                        if modo == "chiave":
                            try:
                                crea_chiave()
                            except (OSError, subprocess.SubprocessError) as exc:
                                raise ValueError(f"chiave non creata: {exc}") from exc
                        s = srv.terminali.apri(h, modo, int(d.get("cols") or 80), int(d.get("rows") or 24))
                        self._json(200, s.info())
                    elif path == "/api/term/scrivi":
                        dati = d.get("dati")
                        if not isinstance(dati, str):
                            raise ValueError("dati mancanti")
                        self._sessione(d.get("s")).scrivi(dati.encode("utf-8"))
                        self._json(200, {})
                    elif path == "/api/term/dimensioni":
                        self._sessione(d.get("s")).dimensioni(int(d.get("cols") or 80),
                                                               int(d.get("rows") or 24))
                        self._json(200, {})
                    elif path == "/api/term/chiudi":
                        srv.terminali.chiudi(str(d.get("s", "")))
                        self._json(200, {})
                    elif path == "/api/file/cartella":
                        srv.nuova_cartella(self._host(d.get("h")), str(d.get("p") or ""), d.get("nome"))
                        self._json(200, {})
                    else:
                        self._send(404)
                except LookupError as exc:
                    self._json(404, {"errore": str(exc).strip("'\"")})
                except (ValueError, TypeError, OSError) as exc:
                    self._json(400, {"errore": str(exc)})

            # --- file in streaming -------------------------------------------------
            def _scarica(self) -> None:
                q = self._q()
                try:
                    h = self._host(q.get("h"))
                except LookupError as exc:
                    self._json(404, {"errore": str(exc).strip("'\"")})
                    return
                percorso = q.get("p", "")
                if not percorso:
                    self._json(400, {"errore": "file mancante"})
                    return
                p = srv._popen(argv_comando(h, windows_scarica(percorso) if srv.windows(h)
                                            else f"cat -- {shlex.quote(percorso)}"),
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                try:
                    primo = p.stdout.read(BLOCCO)
                    if not primo:
                        rc = p.wait(timeout=COMANDO_S)
                        if rc != 0:
                            err = p.stderr.read().decode("utf-8", errors="replace")
                            self._json(400, {"errore": errore_ssh(err, rc) if rc == 255 else
                                             "file non leggibile"})
                            return
                    nome = percorso.rstrip("/").rsplit("/", 1)[-1] or "file"
                    self.send_response(200)
                    self.send_header("Content-Type", "application/octet-stream")
                    self.send_header("Content-Disposition",
                                     f"attachment; filename*=UTF-8''{quote(nome, safe='')}")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Connection", "close")   # lunghezza ignota: la fine è la chiusura
                    self.end_headers()
                    self.close_connection = True
                    while primo:
                        self.wfile.write(primo)
                        primo = p.stdout.read(BLOCCO)
                except (OSError, subprocess.TimeoutExpired) as exc:   # telefono che chiude a metà
                    log.debug("terminale: scaricamento interrotto: %s", exc)
                finally:
                    if p.poll() is None:
                        p.kill()
                    p.wait()
                    p.stdout.close()
                    p.stderr.close()

            def _carica(self) -> None:
                q = self._q()
                try:
                    h = self._host(q.get("h"))
                    dest = unisci(q.get("p", ""), nome_file(q.get("n")))
                    n = int(self.headers.get("Content-Length") or -1)
                    if not 0 <= n <= MAX_FILE:
                        raise ValueError(f"file troppo grande (massimo {MAX_FILE // 1024 ** 2} MB)")
                except LookupError as exc:
                    self._json(404, {"errore": str(exc).strip("'\"")})
                    self.close_connection = True
                    return
                except ValueError as exc:
                    self._json(400, {"errore": str(exc)})
                    self.close_connection = True
                    return
                carica = windows_carica if srv.windows(h) else comando_carica
                p = srv._popen(argv_comando(h, carica(dest, n)), stdin=subprocess.PIPE,
                               stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
                resto, ok = n, True
                try:
                    while resto > 0:
                        blocco = self.rfile.read(min(BLOCCO, resto))
                        if not blocco:
                            ok = False
                            break
                        p.stdin.write(blocco)
                        resto -= len(blocco)
                except OSError:          # ssh caduto: si legge il suo errore qui sotto
                    ok = False
                try:
                    p.stdin.close()
                except OSError:
                    pass
                try:
                    rc = p.wait(timeout=COMANDO_S * 3)
                except subprocess.TimeoutExpired:
                    p.kill()
                    rc = p.wait()
                err = p.stderr.read().decode("utf-8", errors="replace")
                p.stderr.close()
                if resto > 0:
                    self.close_connection = True   # corpo non letto tutto: la connessione non si riusa
                if ok and rc == 0:
                    self._json(200, {})
                elif rc == 255:
                    self._json(400, {"errore": errore_ssh(err, rc)})
                elif rc == 4:
                    self._json(400, {"errore": "cartella non scrivibile"})
                else:
                    self._json(400, {"errore": "caricamento interrotto: riprova"})

            def log_message(self, fmt: str, *args: Any) -> None:
                log.debug("terminale: " + fmt, *args)

        return Handler

    def avvia(self, host: str, porta: int) -> int:
        """Apre la porta e serve in un thread; restituisce la porta vera (0 = scelta dal sistema)."""
        self._server = _Server((host, porta), self._handler)
        self._server.tls = self._tls
        threading.Thread(target=self._server.serve_forever, name="terminale", daemon=True).start()
        self.porta = int(self._server.server_address[1])
        log.info("terminale: pagina su %s://<pi>:%d/ (solo rete locale)",
                 "https" if self.https else "http", self.porta)
        return self.porta

    def indirizzo(self, ip: str | None = None, host: str = "") -> str:
        """Indirizzo per il QR: IP del Pi, porta e codice; `host` apre subito quel terminale."""
        ip = _ip_locale() if ip is None else ip
        nome = ip or f"{socket.gethostname()}.local"
        url = f"{'https' if self.https else 'http'}://{nome}:{self.porta}/?t={quote(self.token, safe='')}"
        return url + (f"#{quote(host, safe='')}" if host else "")

    def close(self) -> None:
        self.terminali.chiudi_tutte()
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None


_ICONA: bytes = b""


def icona() -> bytes:
    """Icona 180×180 per la schermata Home del telefono: ">_" crema su fondo scuro."""
    global _ICONA
    if not _ICONA:
        import io

        from PIL import Image, ImageDraw

        from .render.theme import PALETTE, font
        img = Image.new("RGB", (180, 180), PALETTE["bg"])
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((18, 18, 162, 162), radius=28, fill=PALETTE["orange"])
        d.text((90, 92), ">_", font=font("mono", 72, 700), fill=PALETTE["ink"], anchor="mm")
        buf = io.BytesIO()
        img.save(buf, "PNG", optimize=True)
        _ICONA = buf.getvalue()
    return _ICONA


def avvia(cfg: dict[str, Any], rubrica: Rubrica, cartella: Path,
          salva: Callable[[dict[str, Any]], Any] = lambda c: None) -> TerminaleServer:
    """Server del terminale su `terminale.porta`. Solleva OSError se la porta è occupata e
    RuntimeError se manca HTTPS: un terminale non passa mai in chiaro."""
    from .voce import contesto_tls
    tls = contesto_tls(cfg, cartella)
    if tls is None:
        raise RuntimeError("niente certificato https (serve openssl): terminale spento")
    server = TerminaleServer(codice(cfg, salva), rubrica, tls)
    server.avvia(str(cfg.get("host") or "0.0.0.0"), int(cfg.get("porta") or 0))
    return server


CSP = ("default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
       "img-src 'self' data:; connect-src 'self'; font-src 'self'; frame-ancestors 'none'; "
       "base-uri 'none'; form-action 'none'")

from .terminale_pagina import PAGINA  # noqa: E402  (pagina lunga in un modulo a parte)
