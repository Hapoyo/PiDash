"""GitHub ("torre di controllo"): il progetto scelto in grande, il suo prossimo passo, i bottoni
per passare da un progetto all'altro e una riga di stato in fondo.

Pannello grande: nome del repository, tempo dall'ultimo push e ultimo commit; rosa se il
progetto è fermo da più di `github.fermo_giorni`, ambra se ha avuto un push nelle ultime 24 h.
Accanto issue e pull request aperte. `hits` dà i bottoni dei progetti, gli stessi del disegno.
"""
from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from ...layout import Box
from ...widgets.github import Repo, eta, giorni
from ..canvas import Canvas
from ..theme import GRID, font, px

if TYPE_CHECKING:
    from ...app import App

CHIP_H = 30      # altezza dei bottoni dei progetti (pixel a 480×320)
SIDE_W = 0.24    # quota della larghezza per la colonna issue / pr
TOP_H = 0.42     # quota dell'altezza per il pannello del progetto
NEXT_SIZE = 15   # corpo del testo del prossimo passo (Space Grotesk, pixel a 480×320)
DOT = 3          # raggio del pallino di stato nei bottoni
MIN_NUM = 22     # altezza minima del numero grande per lasciare il commit sotto


def _geometry(b: Box, u: float) -> tuple[Box, Box, Box, Box]:
    """Pannello del progetto, riquadro del prossimo passo, riga dei bottoni, riga di stato."""
    g = px(GRID.gap, u)
    foot_h = int(font("mono", px(GRID.small, u)).getbbox("Hgjà", anchor="la")[3])
    foot = Box(b.x, b.bottom - foot_h, b.w, foot_h)
    chip_h = min(px(CHIP_H, u), max(1, round(b.h * 0.2)))
    row = Box(b.x, foot.y - g - chip_h, b.w, chip_h)
    top = Box(b.x, b.y, b.w, round(b.h * TOP_H))
    nxt = Box(b.x, top.bottom + g, b.w, max(1, row.y - g - top.bottom - g))
    return top, nxt, row, foot


def hits(b: Box, widget: Any, u: float) -> list[tuple[Box, str]]:
    """Un bottone per progetto, di uguale larghezza (fuori dai bottoni: progetto seguente)."""
    row = _geometry(b, u)[2]
    n = len(widget.snapshot()[0])
    if not n:
        return []
    g = px(GRID.gap, u)
    cw = (row.w - (n - 1) * g) / n
    return [(Box(round(row.x + i * (cw + g)), row.y, round(cw), row.h), f"repo:{i}")
            for i in range(n)]


def _taglia(s: str, f: Any, w: float) -> str:
    """Testo accorciato con "…" finché sta in `w` pixel."""
    if f.getlength(s) <= w:
        return s
    while s and f.getlength(s + "…") > w:
        s = s[:-1]
    return s.rstrip() + "…" if s else ""


def _a_capo(s: str, f: Any, w: float, righe: int) -> list[str]:
    """Parole su al massimo `righe` righe larghe `w`; l'ultima si accorcia con "…"."""
    out: list[str] = []
    parole = s.split()
    while parole and len(out) < righe:
        riga = parole.pop(0)
        while parole and f.getlength(f"{riga} {parole[0]}") <= w:
            riga += " " + parole.pop(0)
        out.append(riga)
    if parole and out:
        out[-1] = _taglia(out[-1] + " " + " ".join(parole), f, w)
    return [_taglia(r, f, w) for r in out]


def _colore(widget: Any, repo: Repo, now: datetime) -> str:
    """Rosa se fermo, ambra se ha avuto un push nelle ultime 24 h, altrimenti crema."""
    if widget.fermo(repo, now):
        return "pink"
    g = giorni(repo.push, now)
    return "amber" if g is not None and g < 1 else "cream"


def draw(cv: Canvas, b: Box, app: App, now: datetime) -> None:
    gh: Any = app.page.widget
    repos, aggiornato, errore, limite = gh.snapshot()
    if not repos:
        if not gh.configurato():
            msg = "scrivi github.utente in config.local.json"
        else:
            msg = errore or "github in attesa di dati..."
        cv.label((b.x + b.w / 2, b.y + b.h / 2), msg, "orange" if errore else "tan", "mm")
        return
    repo = repos[gh.idx % len(repos)]
    g, pad = cv.gap, cv.pad
    top, nxt, row, foot = _geometry(b, cv.u)
    # pannello del progetto e colonna issue / pr
    side_w = round(top.w * SIDE_W)
    main = Box(top.x, top.y, top.w - side_w - g, top.h)
    col = _colore(gh, repo, now)
    fermo = gh.fermo(repo, now)
    nome = repo.nome + (" · privato" if repo.privato else "") + (" · fermo" if fermo else "")
    # il commit sta sotto il numero solo se c'è posto per entrambi (schedario pieno: solo il numero)
    lab_h, foot_h = cv.height(cv.f_label), cv.height(cv.f_small) + g
    c_alto = main.h >= 2 * pad + lab_h + g + cv.px(MIN_NUM) + foot_h
    commit = _taglia(repo.commit or "nessun commit", cv.f_small, main.w - 2 * pad) if c_alto else ""
    cv.panel(main, col, _taglia(nome, cv.f_label, main.w - 2 * pad), eta(repo.push, now), commit,
             ref="00 g", slot="github.eta")
    half = (top.h - g) // 2
    sx = main.right + g
    cv.panel(Box(sx, top.y, top.right - sx, half), "tan", "issue", str(repo.issue), ref="00",
             slot="github.issue")
    cv.panel(Box(sx, top.y + half + g, top.right - sx, top.h - half - g), "orange", "pr",
             str(repo.pr), ref="00", slot="github.pr")
    # prossimo passo: dal file del repository, altrimenti come aggiungerlo
    cv.rect(nxt, "panel", "amber" if repo.prossimo else "line")
    testo = repo.prossimo.lower() if repo.prossimo else f"scrivi {gh.file.lower()} nel repository"
    testo_col = "cream" if repo.prossimo else "tan"
    head = cv.height(cv.f_small) + cv.px(2)
    f = font("grotesk", cv.px(NEXT_SIZE), 500)
    passo = cv.height(f) + cv.px(2)
    spazio = nxt.h - pad - head - cv.px(2)   # sotto il titolo, fino al bordo del riquadro
    if spazio >= cv.height(f):   # titolo sopra, testo a capo sulle righe che ci stanno
        cv.label((nxt.x + pad, nxt.y + pad - cv.px(2)), "prossimo passo", "amber", small=True)
        righe = 1 + (spazio - cv.height(f)) // passo
        for i, r in enumerate(_a_capo(testo, f, nxt.w - 2 * pad, righe)):
            cv.text((nxt.x + pad, nxt.y + pad + head + i * passo), r, f, testo_col)
    else:                 # riquadro basso: titolo e testo sulla stessa riga
        cy = nxt.y + nxt.h / 2
        cv.label((nxt.x + pad, cy), "prossimo", "amber", "lm", small=True)
        x = nxt.x + pad + round(cv.f_small.getlength("prossimo ")) + g
        cv.label((x, cy), _taglia(testo, cv.f_label, nxt.right - pad - x), testo_col, "lm",
                 lower=False)
    # bottoni dei progetti: pallino di stato e nome; quello scelto in crema
    for (cb, hit), r in zip(hits(b, gh, cv.u), repos):
        scelto = r is repo
        cv.key(cb, "cream" if scelto else "panel", "cream" if scelto else "line", cv.line)
        d = cv.px(DOT)
        cx, cy = cb.x + pad + d, cb.y + cb.h / 2
        stato = _colore(gh, r, now)
        if scelto:   # sul crema il pallino ambra non si vede: resta solo il rosa del fermo
            dot = "pink" if stato == "pink" else "ink"
        else:
            dot = "tan" if stato == "cream" else stato
        cv.d.ellipse((cx - d, cy - d, cx + d, cy + d), fill=cv.c[dot])
        testo = _taglia(r.nome, cv.f_label, cb.right - pad - (cx + d + cv.px(4)))
        cv.label((cx + d + cv.px(4), cy), testo, "ink" if scelto else "cream", "lm")
    # riga di stato: errore recente, altrimenti ora dell'aggiornamento e richieste rimaste
    if errore:
        stato, col_stato = errore, "orange"
    else:
        ora = aggiornato.astimezone().strftime("%H:%M") if aggiornato else "--:--"
        stato = f"aggiornato {ora}" + (f" · api {limite}" if limite is not None else "")
        stato += f" · {gh.idx % len(repos) + 1}/{len(repos)}"
        col_stato = "tan"
    cv.label((foot.x, foot.bottom), _taglia(stato, cv.f_small, foot.w), col_stato, "ld", small=True)
