"""Progetti su GitHub ("torre di controllo"): ultimo commit, issue e PR aperte, prossimo passo.

Lo scaricamento avviene in un thread in background con l'API REST di GitHub; in caso di
errore resta visibile l'ultimo dato valido (anche dalla cache su disco). Il token è
facoltativo: senza, l'API concede 60 richieste l'ora e si vedono solo i repository pubblici.
Il token non compare mai in log, errori o schermo.
"""
from __future__ import annotations

import json
import logging
import threading
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Hashable
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from .base import Widget

log = logging.getLogger(__name__)

API_URL = "https://api.github.com"
MAX_REPO = 6            # bottoni che stanno in una riga a 480×320
MAX_PROSSIMO = 160      # caratteri del prossimo passo mostrati
MIN_REFRESH_MIN = 5     # con il token
MIN_REFRESH_ANON_MIN = 15  # senza token: 60 richieste l'ora, 1 + 3 per progetto a ogni giro

# (stato HTTP, intestazioni, corpo) di una GET; sostituibile nei test
Http = Callable[[str, dict[str, str], float], tuple[int, dict[str, str], bytes]]


@dataclass(frozen=True)
class Repo:
    """Stato di un repository come lo mostra la scheda."""
    nome: str                 # "pidash"
    completo: str             # "Hapoyo/pidash"
    push: datetime | None     # ultimo push (con fuso)
    commit: str = ""          # prima riga del messaggio dell'ultimo commit
    issue: int = 0
    pr: int = 0
    prossimo: str = ""        # prima riga utile del file del prossimo passo, "" se manca
    privato: bool = False


class GitHubError(RuntimeError):
    """Risposta di GitHub non utilizzabile (rete, limite, permessi)."""


def _http_get(url: str, headers: dict[str, str], timeout: float) -> tuple[int, dict[str, str], bytes]:
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, dict(resp.headers.items()), resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers.items()) if exc.headers else {}, b""


def parse_time(s: Any) -> datetime | None:
    """"2026-09-20T10:11:12Z" → datetime con fuso UTC; None se manca o non si legge."""
    if not isinstance(s, str) or not s:
        return None
    try:
        t = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def prossimo_passo(testo: str) -> str:
    """Prima riga utile del file, senza segni di elenco e caselle; i titoli Markdown
    ("# Prossimo passo") si saltano, a meno che il file non abbia solo quelli."""
    titolo = ""
    for riga in testo.splitlines():
        r = riga.strip()
        if r.startswith("#"):
            titolo = titolo or r.lstrip("# ").strip()
            continue
        r = r.lstrip(">*-+ ").strip()
        if r.startswith("[ ]") or r.lower().startswith("[x]"):
            r = r[3:].strip()
        if r:
            return r[:MAX_PROSSIMO]
    return titolo[:MAX_PROSSIMO]


def titolo_commit(messaggio: str) -> str:
    """Prima riga del messaggio; per un merge di PR il titolo della PR (riga dopo l'intestazione)."""
    righe = [r.strip() for r in messaggio.splitlines() if r.strip()]
    if not righe:
        return ""
    if righe[0].startswith("Merge pull request") and len(righe) > 1:
        return righe[1]
    return righe[0]


def eta(t: datetime | None, now: datetime) -> str:
    """Tempo trascorso, corto: "ora", "5 h", "3 g"."""
    if t is None:
        return "--"
    adesso = now if now.tzinfo else now.astimezone()
    s = max(0.0, (adesso - t).total_seconds())
    if s < 3600:
        return "ora"
    if s < 86400:
        return f"{int(s // 3600)} h"
    return f"{int(s // 86400)} g"


def giorni(t: datetime | None, now: datetime) -> float | None:
    """Giorni dall'istante `t` (None se manca)."""
    if t is None:
        return None
    adesso = now if now.tzinfo else now.astimezone()
    return max(0.0, (adesso - t).total_seconds() / 86400)


class GitHubWidget(Widget):
    name = "github"
    has_action = True   # A (o un tocco sul contenuto): progetto seguente; B: precedente

    def __init__(self, cfg: dict[str, Any], http: Http | None = None) -> None:
        super().__init__(cfg)
        self.utente = str(cfg.get("utente") or "").strip()
        self.token = str(cfg.get("token") or "").strip()
        self.elenco = [str(r).strip() for r in cfg.get("repos") or [] if str(r).strip()]
        self.max_repo = max(1, min(MAX_REPO, int(cfg.get("max_repo", 4))))
        minimo = MIN_REFRESH_MIN if self.token else MIN_REFRESH_ANON_MIN
        self.refresh_s = max(minimo, int(cfg.get("refresh_min", 15))) * 60
        self.fermo_giorni = max(1, int(cfg.get("fermo_giorni", 14)))
        self.file = str(cfg.get("file") or "PROSSIMO.md")
        self.timeout_s = float(cfg.get("timeout_s", 10))
        self.cache_file = Path(cfg.get("cache_dir", "out")) / "github_cache.json"
        self.demo = bool(cfg.get("demo", False))
        self._http = http or _http_get
        self._lock = threading.Lock()
        self._repos: list[Repo] = []
        self._aggiornato: datetime | None = None
        self._errore: str | None = None
        self._limite: int | None = None   # richieste rimaste nell'ora (X-RateLimit-Remaining)
        self._version = 0
        self.idx = 0
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._thread: threading.Thread | None = None
        if self.demo:
            self.load_demo()
        else:
            self._load_cache()

    # --- configurazione ----------------------------------------------------
    def configurato(self) -> bool:
        """C'è qualcosa da chiedere a GitHub: utente, repository o token."""
        return bool(self.utente or self.elenco or self.token)

    def load_demo(self) -> None:
        """Progetti finti fissi (anteprime, simulatore): niente rete."""
        from ..demo import github_data
        self.demo = True
        with self._lock:
            self._repos, self._aggiornato = github_data()
            self._limite = 4987
            self._errore = None
            self._version += 1

    # --- stato per la pagina -----------------------------------------------
    def snapshot(self) -> tuple[list[Repo], datetime | None, str | None, int | None]:
        """(progetti, ultimo aggiornamento, errore, richieste rimaste)."""
        with self._lock:
            return list(self._repos), self._aggiornato, self._errore, self._limite

    def scelto(self) -> Repo | None:
        with self._lock:
            if not self._repos:
                return None
            return self._repos[self.idx % len(self._repos)]

    def fermo(self, repo: Repo, now: datetime) -> bool:
        """Nessun push da più di `fermo_giorni`."""
        g = giorni(repo.push, now)
        return g is not None and g > self.fermo_giorni

    def state_key(self, now: datetime) -> Hashable:
        return (self._version, self.idx, now.strftime("%Y%m%d%H%M"))

    # --- comandi -----------------------------------------------------------
    def _sposta(self, passo: int) -> None:
        with self._lock:
            n = len(self._repos)
        self.idx = (self.idx + passo) % n if n else 0

    def on_action(self, now: datetime) -> None:
        self._sposta(1)

    def on_back(self, now: datetime) -> None:
        self._sposta(-1)

    def on_hit(self, hit: str, now: datetime) -> None:
        kind, _, arg = hit.partition(":")
        if kind == "repo" and arg.isdigit():
            with self._lock:
                n = len(self._repos)
            if int(arg) < n:
                self.idx = int(arg)

    def aggiorna(self) -> None:
        """Scarica subito invece di aspettare il prossimo giro."""
        self._wake.set()

    # --- ciclo -------------------------------------------------------------
    def update(self, now: datetime) -> None:
        if self._thread is None and not self.demo and self.configurato():
            self._thread = threading.Thread(target=self._loop, name="github", daemon=True)
            self._thread.start()

    def close(self) -> None:
        self._stop.set()
        self._wake.set()

    def _loop(self) -> None:
        while not self._stop.is_set():
            self.refresh()
            self._wake.wait(self.refresh_s)
            self._wake.clear()

    def refresh(self) -> bool:
        """Un giro di scaricamento; False (e dati di prima) se qualcosa va storto."""
        try:
            repos = self.fetch()
        except GitHubError as exc:
            log.warning("github: %s", exc)
            with self._lock:
                self._errore = str(exc)
                self._version += 1
            return False
        with self._lock:
            scelto = self._repos[self.idx % len(self._repos)].completo if self._repos else None
            self._repos = repos
            self._aggiornato = datetime.now(timezone.utc)
            self._errore = None
            self._version += 1
            nomi = [r.completo for r in repos]
            self.idx = nomi.index(scelto) if scelto in nomi else 0   # resta sullo stesso progetto
        self._save_cache()
        return True

    # --- GitHub ------------------------------------------------------------
    def _headers(self, raw: bool = False) -> dict[str, str]:
        h = {"Accept": "application/vnd.github.raw" if raw else "application/vnd.github+json",
             "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "pi-dash"}
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        return h

    def _get(self, path: str, raw: bool = False, missing_ok: tuple[int, ...] = ()) -> Any:
        """GET su api.github.com: JSON (o testo con `raw`); None per gli stati in `missing_ok`."""
        try:
            status, headers, body = self._http(API_URL + path, self._headers(raw), self.timeout_s)
        except (OSError, ValueError) as exc:   # rete assente, DNS, timeout
            raise GitHubError(f"rete non raggiungibile ({type(exc).__name__})") from exc
        resto = {k.lower(): v for k, v in headers.items()}.get("x-ratelimit-remaining")
        if resto is not None and resto.isdigit():
            with self._lock:
                self._limite = int(resto)
        if status in missing_ok:
            return None
        if status in (403, 429) and resto == "0":
            raise GitHubError("limite di richieste raggiunto: serve un token o più tempo")
        if status == 401:
            raise GitHubError("token non valido o scaduto")
        if status != 200:
            raise GitHubError(f"risposta {status} da github per {path.split('?')[0]}")
        if raw:
            return body.decode("utf-8", errors="replace")
        try:
            return json.loads(body)
        except json.JSONDecodeError as exc:
            raise GitHubError("risposta di github non leggibile") from exc

    def _elenco(self) -> list[dict[str, Any]]:
        """Dati di base dei repository: quelli scritti in config, altrimenti i più recenti."""
        if self.elenco:
            out = []
            for voce in self.elenco[:self.max_repo]:
                completo = voce if "/" in voce else f"{self.utente}/{voce}"
                dati = self._get(f"/repos/{urllib.parse.quote(completo)}", missing_ok=(404,))
                if dati is None:
                    log.warning("github: repository %s non trovato", completo)
                    continue
                out.append(dati)
            return out
        n = self.max_repo + 6   # margine per archiviati e fork
        if self.token:   # anche i privati
            dati = self._get(f"/user/repos?affiliation=owner&sort=pushed&per_page={n}")
        elif self.utente:
            dati = self._get(f"/users/{urllib.parse.quote(self.utente)}/repos?sort=pushed&per_page={n}")
        else:
            return []
        if not isinstance(dati, list):
            raise GitHubError("elenco dei repository non leggibile")
        attivi = [r for r in dati if isinstance(r, dict) and not r.get("archived") and not r.get("fork")]
        attivi.sort(key=lambda r: str(r.get("pushed_at") or ""), reverse=True)
        return attivi[:self.max_repo]

    def _repo(self, dati: dict[str, Any]) -> Repo:
        completo = str(dati.get("full_name") or "")
        q = urllib.parse.quote(completo)
        commits = self._get(f"/repos/{q}/commits?per_page=1", missing_ok=(404, 409))  # 409: vuoto
        commit = ""
        if isinstance(commits, list) and commits:
            commit = titolo_commit(str(commits[0].get("commit", {}).get("message", "")))
        pulls = self._get(f"/repos/{q}/pulls?state=open&per_page=100", missing_ok=(404,))
        pr = len(pulls) if isinstance(pulls, list) else 0
        testo = self._get(f"/repos/{q}/contents/{urllib.parse.quote(self.file)}", raw=True,
                          missing_ok=(404,))
        aperte = int(dati.get("open_issues_count") or 0)   # GitHub conta anche le PR
        return Repo(nome=str(dati.get("name") or completo), completo=completo,
                    push=parse_time(dati.get("pushed_at")), commit=commit,
                    issue=max(0, aperte - pr), pr=pr,
                    prossimo=prossimo_passo(testo) if testo else "",
                    privato=bool(dati.get("private")))

    def fetch(self) -> list[Repo]:
        """Scarica lo stato dei progetti (bloccante: solo dal thread)."""
        return [self._repo(d) for d in self._elenco() if d.get("full_name")]

    # --- cache -------------------------------------------------------------
    def _load_cache(self) -> None:
        try:
            raw = json.loads(self.cache_file.read_text(encoding="utf-8"))
            repos = [Repo(**{**r, "push": parse_time(r.get("push"))}) for r in raw["repos"]]
            agg = parse_time(raw.get("aggiornato"))
        except (OSError, json.JSONDecodeError, KeyError, TypeError):
            return
        self._repos, self._aggiornato = repos[:self.max_repo], agg

    def _save_cache(self) -> None:
        with self._lock:
            repos = [asdict(replace(r, push=None)) | {"push": r.push.isoformat() if r.push else None}
                     for r in self._repos]
            agg = self._aggiornato.isoformat() if self._aggiornato else None
        try:
            self.cache_file.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.cache_file.with_suffix(".tmp")
            tmp.write_text(json.dumps({"repos": repos, "aggiornato": agg}), encoding="utf-8")
            tmp.replace(self.cache_file)
        except OSError as exc:
            log.warning("cache github non salvata: %s", exc)
