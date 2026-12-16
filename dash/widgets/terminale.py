"""Scheda Terminale: accende la pagina SSH per il telefono e mostra i dispositivi salvati.

Il server (`dash/terminale.py`) vive con la scheda: parte quando la scheda c'è (aggiunta dalle
Impostazioni o in `pages`) e si ferma quando si toglie, chiudendo i terminali aperti. Così il
terminale si accende e si spegne dallo schermo, senza modificare file.

Ogni `CHECK_S` un thread prova una connessione TCP alla porta ssh di ogni host (pallino acceso o
spento). Il QR con l'indirizzo e il codice compare solo dopo un tocco e sparisce da solo dopo
`QR_S`: il codice apre una shell, non deve restare sullo schermo.
"""
from __future__ import annotations

import logging
import socket
import threading
import time
from collections.abc import Hashable
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from .. import qr
from ..terminale import LOCALE, Host, Rubrica, TerminaleServer, avvia, chiave_pubblica
from .base import Widget

log = logging.getLogger(__name__)

CHECK_S = 30.0       # ogni quanto si controlla se gli host rispondono
TCP_S = 1.5          # attesa di una connessione di prova
QR_S = 60.0          # il QR resta visibile al massimo un minuto


class TerminaleWidget(Widget):
    name = "terminale"
    has_action = True    # A: QR della pagina (o lo nasconde); B: dispositivo seguente
    tap_action = False   # il tocco agisce solo sui bottoni (pannello del QR e righe)

    def __init__(self, cfg: dict[str, Any], cartella_tls: Path | str = "out/voce",
                 clock: Callable[[], float] = time.monotonic,
                 avvia_server: Callable[..., TerminaleServer] = avvia) -> None:
        super().__init__(cfg)
        self.cartella_tls = Path(cartella_tls)
        self._clock = clock
        self._avvia = avvia_server
        self.salva: Callable[[dict[str, Any]], Any] = lambda changes: None   # impostato da App
        self.rubrica = Rubrica(cfg, lambda changes: self.salva(changes))
        self.server: TerminaleServer | None = None
        self.stato = "spento" if not cfg.get("porta") else "avvio"
        self.errore = ""
        self.demo = False
        self.url = ""                 # indirizzo per il QR ("" finché il server non è acceso)
        self.idx = 0
        self.qr_host: str | None = None   # None = QR nascosto, "" = pagina, id = quel dispositivo
        self._qr_t = -QR_S
        self._qr: tuple[str, list[list[bool]]] = ("", [])
        self._online: dict[str, bool] = {}
        self._checked = -CHECK_S
        self._checking = False
        self._avviato = False
        self._lock = threading.Lock()
        self._chiave = ""
        self._chiave_t = -CHECK_S

    # --- dati per la pagina --------------------------------------------------
    def host(self) -> list[Host]:
        return self.rubrica.elenco()

    def online(self, h: Host) -> bool | None:
        """True/False dall'ultimo controllo, None se non ancora controllato."""
        if h.locale:
            return True
        with self._lock:
            return self._online.get(h.id)

    def sessioni(self) -> int:
        return self.server.terminali.attive() if self.server is not None else 0

    def aperti(self) -> set[str]:
        """Id degli host con un terminale aperto."""
        if self.server is None:
            return set()
        return {s.host for s in self.server.terminali.elenco() if not s.finita}

    def chiave(self) -> bool:
        """Il Pi ha una chiave ssh (letta al massimo ogni `CHECK_S`)."""
        if self.demo:
            return True
        if self._clock() - self._chiave_t >= CHECK_S:
            self._chiave_t = self._clock()
            self._chiave = chiave_pubblica()
        return bool(self._chiave)

    def qr_visibile(self) -> bool:
        return self.qr_host is not None and bool(self.url) and self._clock() - self._qr_t < QR_S

    def qr_url(self) -> str:
        if not self.qr_visibile():
            return ""
        if self.server is not None:
            return self.server.indirizzo(host=self.qr_host or "")
        return self.url + (f"#{self.qr_host}" if self.qr_host else "")

    def qr_moduli(self) -> list[list[bool]]:
        url = self.qr_url()
        if self._qr[0] != url:
            try:
                moduli = qr.codifica(url) if url else []
            except ValueError:
                log.warning("terminale: indirizzo troppo lungo per il QR: %d caratteri", len(url))
                moduli = []
            self._qr = (url, moduli)
        return self._qr[1]

    def state_key(self, now: datetime) -> Hashable:
        hosts = tuple((h.id, h.nome, h.destinazione, self.online(h)) for h in self.host())
        return (hosts, self.stato, self.errore, self.url, self.idx, self.qr_visibile(),
                self.qr_host, self.sessioni(), tuple(sorted(self.aperti())), self.chiave())

    # --- comandi ---------------------------------------------------------------
    def mostra_qr(self, host: str = "") -> None:
        if self.qr_visibile() and self.qr_host == host:
            self.qr_host = None          # secondo tocco sullo stesso: nasconde
        elif self.url:
            self.qr_host, self._qr_t = host, self._clock()

    def on_action(self, now: datetime) -> None:
        hs = self.host()
        scelto = hs[self.idx % len(hs)].id if hs and self.qr_visibile() and self.qr_host else ""
        self.mostra_qr(scelto)

    def on_back(self, now: datetime) -> None:
        n = len(self.host())
        self.idx = (self.idx + 1) % n if n else 0
        if self.qr_visibile() and n:
            self.qr_host, self._qr_t = self.host()[self.idx].id, self._clock()

    def on_hit(self, hit: str, now: datetime) -> None:
        kind, _, arg = hit.partition(":")
        if kind == "qr":
            self.mostra_qr("")
        elif kind == "altri" and arg.isdigit():   # pagina seguente dei dispositivi
            self.idx = int(arg) % max(1, len(self.host()))
            self.qr_host = None
        elif kind == "host":
            hs = self.host()
            i = next((n for n, h in enumerate(hs) if h.id == arg), None)
            if i is not None:
                self.idx = i
                self.mostra_qr(arg)

    # --- ciclo -------------------------------------------------------------------
    def load_demo(self, url: str, online: dict[str, bool]) -> None:
        """Anteprime: nessun server né rete, indirizzo d'esempio e pallini fissi."""
        self.demo = True
        self.stato, self.url = "acceso", url
        with self._lock:
            self._online = dict(online)

    def update(self, now: datetime) -> None:
        if self.demo:
            return
        if not self._avviato and self.cfg.get("porta"):
            self._avviato = True
            threading.Thread(target=self._accendi, name="terminale-avvio", daemon=True).start()
        if not self._checking and self._clock() - self._checked >= CHECK_S:
            self._checking = True
            self._checked = self._clock()
            threading.Thread(target=self._controlla, name="terminale-ping", daemon=True).start()
        if self.qr_host is not None and not self.qr_visibile():
            self.qr_host = None

    def _accendi(self) -> None:
        """In un thread: il primo certificato (openssl) può chiedere qualche secondo."""
        try:
            server = self._avvia(self.cfg, self.rubrica, self.cartella_tls, self.salva)
        except (OSError, RuntimeError, ValueError) as exc:
            log.error("terminale: server non avviato: %s", exc)
            self.stato, self.errore = "errore", str(exc)
            return
        if self._avviato is None:      # scheda già tolta mentre partiva
            server.close()
            return
        self.server = server
        self.url = server.indirizzo()
        self.stato, self.errore = "acceso", ""

    def _controlla(self) -> None:
        esito: dict[str, bool] = {}
        for h in self.host():
            if h.locale:
                continue
            try:
                with socket.create_connection((h.indirizzo.strip("[]"), h.porta), timeout=TCP_S):
                    esito[h.id] = True
            except OSError:
                esito[h.id] = False
        with self._lock:
            self._online = esito
        if self.server is not None:   # l'IP del Pi può cambiare (DHCP): QR sempre giusto
            self.url = self.server.indirizzo()
        self._checking = False

    def close(self) -> None:
        self._avviato = None   # type: ignore[assignment]
        if self.server is not None:
            self.server.close()
            self.server = None
        self.stato = "spento"


__all__ = ["LOCALE", "TerminaleWidget"]
