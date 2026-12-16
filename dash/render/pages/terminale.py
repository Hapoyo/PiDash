"""Terminale: dispositivi raggiungibili via ssh e QR della pagina per il telefono.

In alto una riga con cosa fare (a sinistra) e lo stato del server (a destra). Sotto, a sinistra,
un pannello arancio con il prompt `>_`: un tocco mostra al suo posto il QR della pagina, da
inquadrare con il telefono. A destra una riga per dispositivo: pallino (crema = risponde,
arancio = terminale aperto, spento = non risponde), nome e `utente@indirizzo`; un tocco su una
riga mostra il QR che apre subito il terminale di quel dispositivo. `hits` dà gli stessi
rettangoli del disegno.
"""
from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from ...layout import Box
from ..canvas import Canvas
from ..theme import GRID, fit, px
from .github import _taglia

if TYPE_CHECKING:
    from ...app import App

LABEL_H = 12      # riga dell'intestazione (pixel a 480×320)
PANEL_W = 0.4     # larghezza massima del pannello del QR, in frazioni della pagina
ROW_MAX = 44      # altezza massima di una riga di dispositivo
ROW_MIN = 30      # sotto questa altezza le righe in più vanno su un'altra "pagina" (bottone "altri")
DOT = 4           # raggio del pallino di stato


def _geometry(b: Box, u: float) -> tuple[Box, Box]:
    """Pannello del QR e colonna dei dispositivi."""
    g = px(GRID.gap, u)
    y = b.y + px(LABEL_H, u) + 2 * g
    h = b.bottom - y
    side = min(h, round(b.w * PANEL_W))
    panel = Box(b.x, y, side, h)
    return panel, Box(panel.right + g, y, b.right - panel.right - g, h)


def _righe(col: Box, u: float) -> int:
    """Quante righe stanno nella colonna."""
    g = px(GRID.gap, u)
    return max(2, (col.h + g) // (px(ROW_MIN, u) + g))


def pagine(widget: Any, col: Box, u: float) -> tuple[list[Any], int | None]:
    """Dispositivi in vista e se serve il bottone "altri": se non ci stanno tutti, l'ultima riga
    passa alla pagina seguente (indice del primo dispositivo di quella pagina, None se non serve)
    e si vede la pagina che contiene quello scelto."""
    hs = widget.host()
    k = _righe(col, u)
    if len(hs) <= k:
        return hs, None
    per = k - 1
    inizio = (widget.idx % len(hs)) // per * per
    seguente = inizio + per if inizio + per < len(hs) else 0
    return hs[inizio:inizio + per], seguente


def hits(b: Box, widget: Any, u: float) -> list[tuple[Box, str]]:
    panel, col = _geometry(b, u)
    out: list[tuple[Box, str]] = [(panel, "qr")] if widget.url else []
    hs, altri = pagine(widget, col, u)
    n = len(hs) + (altri is not None)
    if not n:
        return out
    g = px(GRID.gap, u)
    k = min(_righe(col, u), max(n, len(widget.host())))
    rh = min(px(ROW_MAX, u), (col.h - (k - 1) * g) // k)
    ids = [f"host:{h.id}" for h in hs] + ([f"altri:{altri}"] if altri is not None else [])
    return out + [(Box(col.x, col.y + i * (rh + g), col.w, rh), hid) for i, hid in enumerate(ids)]


def _intestazione(w: Any) -> tuple[str, str]:
    """(testo, colore) della riga in alto a sinistra."""
    if w.errore:
        return w.errore, "pink"
    if w.qr_visibile():
        h = next((x for x in w.host() if x.id == w.qr_host), None)
        return "inquadra con il telefono" + (f" · {h.nome}" if h else ""), "cream"
    if w.stato == "spento":
        return "spento: terminale.porta è 0", "tan"
    if w.stato == "avvio":
        return "avvio del server…", "tan"
    if not w.chiave():
        return "nessuna chiave ssh: creala dal telefono", "amber"
    return "tocca un dispositivo: qr per il telefono", "tan"


def draw(cv: Canvas, b: Box, app: App, now: datetime) -> None:
    w: Any = app.page.widget
    panel, col = _geometry(b, cv.u)
    pad, g = cv.pad, cv.gap
    # intestazione: cosa fare a sinistra, stato a destra (terminali aperti, se ce ne sono)
    n = w.sessioni()
    destra = f"{n} aperti" if n > 1 else ("1 aperto" if n == 1 else w.stato)
    dx_w = round(cv.f_bold.getlength(destra)) + g
    testo, colore = _intestazione(w)
    cv.label((b.x, b.y), _taglia(testo.lower(), cv.f_label, b.w - dx_w), colore)
    cv.label((b.right, b.y), destra, "orange" if n else ("cream" if w.stato == "acceso" else "tan"),
             "ra", bold=True)
    # pannello: QR su crema (la fotocamera vuole scuro su chiaro) oppure il prompt
    moduli = w.qr_moduli()
    if moduli:
        cv.rect(panel, "cream")
        cv.qr(panel, moduli)
    else:
        acceso = w.stato == "acceso"
        bg = "orange" if acceso else "panel"
        cv.rect(panel, bg, None if acceso else "line")   # pieno: il cursore lampeggia sul fondo
        f = fit(">_", "mono", 700, panel.w * 0.62, panel.h * 0.4)
        cx, cy = panel.x + panel.w / 2, panel.y + panel.h / 2 - cv.px(4)
        cv.text((cx, cy), ">_", f, "ink" if acceso else "line", "mm")
        if acceso:
            cv.label((cx, panel.bottom - pad), "tocca: qr", "ink", "md", small=True)
            left, top, right, bottom = f.getbbox(">_", anchor="mm")
            x0 = cx + left + f.getlength(">")
            cv.add_fx("blink", (x0, cy + top, cx + right + cv.px(1), cy + bottom + cv.px(1)), bg=bg)
    # dispositivi
    righe = [hb for hb in hits(b, w, cv.u) if hb[1] != "qr"]
    if not righe:
        cv.label((col.x + col.w / 2, col.y + col.h / 2), "aggiungi i dispositivi dal telefono",
                 "tan", "mm", small=True)
        return
    aperti = w.aperti()
    hs = {h.id: h for h in w.host()}
    scelto = w.host()[w.idx % len(w.host())].id
    for rb, hit in righe:
        if hit.startswith("altri:"):
            tot, per = len(hs), len(righe) - 1
            pagina, n_pag = (w.idx % tot) // per + 1, -(-tot // per)
            cv.key(rb, "panel", "line", cv.line)
            cv.label((rb.x + rb.w / 2, rb.y + rb.h / 2), f"altri dispositivi · {pagina}/{n_pag}",
                     "tan", "mm", small=True)
            continue
        h = hs[hit.partition(":")[2]]
        mostrato = w.qr_visibile() and w.qr_host == h.id
        cv.key(rb, "cream" if mostrato else "panel",
               "cream" if mostrato else ("amber" if h.id == scelto else "line"), cv.line)
        on = w.online(h)
        d = cv.px(DOT)
        cx, cy = rb.x + pad + d, rb.y + rb.h / 2
        if h.id in aperti:
            cv.d.ellipse((cx - d, cy - d, cx + d, cy + d), fill=cv.c["orange"])
        elif on:
            cv.d.ellipse((cx - d, cy - d, cx + d, cy + d), fill=cv.c["ink" if mostrato else "cream"])
        else:     # non risponde (o non ancora controllato): cerchio vuoto, non solo un colore
            cv.d.ellipse((cx - d, cy - d, cx + d, cy + d), outline=cv.c["ink" if mostrato else "tan"],
                         width=cv.line)
        x = cx + d + cv.px(6)
        ink = "ink" if mostrato else "cream"
        sotto = "shell locale" if h.locale else h.destinazione + (f":{h.porta}" if h.porta != 22 else "")
        if rb.h >= 2 * cv.height(cv.f_label) + cv.px(6):   # nome sopra, destinazione sotto
            cv.label((x, cy - cv.px(1)), _taglia(h.nome, cv.f_bold, rb.right - pad - x), ink, "ld",
                     bold=True, lower=False)
            cv.label((x, cy + cv.px(2)), _taglia(sotto, cv.f_small, rb.right - pad - x),
                     "ink" if mostrato else "tan", "la", small=True, lower=False)
        else:      # riga bassa: nome a sinistra, destinazione a destra se c'è posto
            nome = _taglia(h.nome, cv.f_bold, (rb.right - pad - x) * 0.55)
            cv.label((x, cy), nome, ink, "lm", bold=True, lower=False)
            x2 = x + round(cv.f_bold.getlength(nome)) + g
            cv.label((rb.right - pad, cy), _taglia(sotto, cv.f_small, rb.right - pad - x2),
                     "ink" if mostrato else "tan", "rm", small=True, lower=False)
