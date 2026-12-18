"""Barra delle schede in stile iOS: geometria delle schede e disegno.

Una capsula in basso con una scheda per pagina (la aperta è evidenziata); il contenuto occupa
tutto lo spazio sopra. La stessa geometria serve al disegno e al tocco.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..layout import Box
from .canvas import Canvas
from .theme import GRID, font, px, unit


@dataclass
class Layout:
    """Rettangoli della pagina: disegno e tocco usano gli stessi."""
    tabs: list[Box]        # una scheda per pagina, da sinistra a destra
    content: Box           # area sopra la barra
    bar: Box               # capsula che contiene le schede


def layout(w: int, h: int, n_pages: int, current: int = 0) -> Layout:
    """Barra in basso a tutta larghezza, schede di pari larghezza, contenuto sopra."""
    u = unit(w, h)
    m, gap = px(GRID.margin, u), px(GRID.gap, u)
    n = max(1, n_pages)
    bar_h = max(px(GRID.tab_min, u), min(px(GRID.tab_max, u), round(h * 0.12)))
    bar = Box(m, h - m - bar_h, w - 2 * m, bar_h)
    # la scheda occupa tutta l'altezza della barra: il tocco non ha zone morte
    tabs = [Box(bar.x + round(bar.w * i / n), bar.y,
                round(bar.w * (i + 1) / n) - round(bar.w * i / n), bar_h) for i in range(n)]
    top = m
    return Layout(tabs=tabs, content=Box(m, top, w - 2 * m, bar.y - gap - top), bar=bar)


def inner(lay: Layout, u: float) -> Box:
    """Area utile della pagina aperta."""
    return lay.content


SETTINGS = "impostazioni"  # parola della scheda "new" in caso di avviso, accanto all'ingranaggio


def _fit_label(cv: Canvas, s: str, max_w: float, bold: bool) -> str:
    """Nome ridotto con "…" finché sta nella scheda."""
    f = cv.f_bold if bold else cv.f_label
    while len(s) > 1 and f.getlength(s) > max_w:
        s = s.rstrip("…")[:-1] + "…"
    return s


def draw_tabs(cv: Canvas, lay: Layout, names: list[str], current: int,
              kinds: list[str] | None = None, warn: str = "") -> None:
    """Capsula grigia con la scheda aperta in rilievo chiaro e il nome in arancio.

    `warn` colora di rosso l'ingranaggio delle Impostazioni (tensione bassa).
    """
    kinds = kinds or [""] * len(names)
    bar = lay.bar
    cv.rect(bar, "panel", "line", r=bar.h // 2)
    pad = cv.px(3)
    for i, b in enumerate(lay.tabs):
        active = i == current
        if active:  # selezione: capsula più chiara dentro la barra
            cv.rect(Box(b.x + pad, b.y + pad, b.w - 2 * pad, b.h - 2 * pad), "line", r=(b.h - 2 * pad) // 2)
        col = "orange" if active else "tan"
        cx, cy = b.x + b.w / 2, b.y + b.h / 2
        if kinds[i] == "new":  # Impostazioni: solo l'ingranaggio
            r = min(b.h * 0.26, b.w * 0.2)
            cv.gear((cx, cy), r, "pink" if warn else col, "line" if active else "panel")
            continue
        name = _fit_label(cv, names[i].lower(), b.w - 2 * pad - cv.px(6), active)
        cv.label((cx, cy), name, col, "mm", bold=active)
