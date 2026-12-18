"""Tema "ios": colori, font e cache dei testi già rasterizzati.

Stile iOS 26 in modalità scura: fondo nero, schede grigio sistema, colori di sistema (arancio,
giallo, rosso, blu), testo bianco e grigio secondario, tutto in Inter (il più vicino a San
Francisco con licenza libera). I nomi dei colori restano quelli storici: cambiano solo i valori.
"""
from __future__ import annotations

import logging
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

log = logging.getLogger(__name__)

PALETTE: dict[str, str] = {
    "bg": "#050507",       # fondo (nero con una punta di blu)
    "panel": "#1c1c1e",    # scheda (secondarySystemBackground)
    "cream": "#f2f2f7",    # testo primario, barra delle schede
    "paper": "#ffffff",    # bianco (testo sui colori pieni)
    "tan": "#8e8e93",      # testo secondario (secondaryLabel)
    "orange": "#ff9f0a",   # systemOrange
    "amber": "#ffb340",    # arancio chiaro: stessa famiglia dell'accento, niente giallo
    "pink": "#ff453a",     # systemRed (avvisi e allarmi)
    "blue": "#0a84ff",     # systemBlue
    "green": "#30d158",    # systemGreen
    "ink": "#000000",      # testo scuro sui colori pieni
    "line": "#3a3a3c",     # separatori e anelli spenti (systemGray4)
}


@dataclass(frozen=True)
class Grid:
    """Misure dello stile in pixel sullo schermo di riferimento 480×320 (scala 1).

    Tutte le pagine usano queste: cambiandole qui cambia l'aspetto di tutto il dashboard.
    """
    margin: int = 6      # bordo dello schermo
    gap: int = 6         # spazio fra pannelli
    pad: int = 8         # margine dentro i pannelli
    radius: int = 16     # angoli dei pannelli (continui, grandi come in iOS)
    line: int = 1        # contorni sottili
    stroke: int = 2      # contorni in evidenza, anelli
    label: int = 12      # etichette (Inter): titoli dei pannelli, schede, righe
    small: int = 11      # testi secondari (Inter): dettagli, legende
    tab_min: int = 34    # altezza della barra delle schede (tocco)
    tab_max: int = 40


GRID = Grid()
REF_W, REF_H = 480, 320  # schermo di riferimento: scala 1


def unit(w: int, h: int) -> float:
    """Scala del disegno rispetto allo schermo di riferimento 480×320."""
    return min(w / REF_W, h / REF_H)


def px(n: float, u: float) -> int:
    """Misura della griglia (pixel a 480×320) alla scala `u`, almeno 1 pixel."""
    return max(1, round(n * u))


FONT_DIR = Path(__file__).resolve().parents[2] / "fonts"
_FONTS: dict[tuple[str, int, int], ImageFont.FreeTypeFont] = {}


def font(kind: str, size: int, weight: int = 500) -> ImageFont.FreeTypeFont:
    """kind: "grotesk" (numeri, peso 300–700) o "mono" (etichette: 500, grassetto da 600). Entrambi Inter."""
    size = max(8 if kind == "mono" else 6, int(size))  # sotto gli 8 px non si legge
    key = (kind, size, weight)
    if key not in _FONTS:
        try:
            f = ImageFont.truetype(str(FONT_DIR / "Inter.ttf"), size)
            wght = weight if kind == "grotesk" else (650 if weight >= 600 else 500)
            try:  # assi: dimensione ottica (14–32) e peso (100–900)
                f.set_variation_by_axes([max(14, min(32, size)), max(100, min(900, wght))])
            except (OSError, ValueError):
                pass
        except OSError:
            log.warning("font %s non trovato, uso quello di Pillow", kind)
            f = ImageFont.load_default(size)  # type: ignore[assignment]
        _FONTS[key] = f
    return _FONTS[key]


def fit(s: str, kind: str, weight: int, max_w: float, max_h: float) -> ImageFont.FreeTypeFont:
    """Font più grande con cui `s` sta in max_w × max_h."""
    lo, hi = 6, max(6, int(max_h * 1.4))
    while lo < hi:
        mid = (lo + hi + 1) // 2
        left, top, right, bottom = font(kind, mid, weight).getbbox(s, anchor="ls")
        if right - left <= max_w and bottom - top <= max_h:
            lo = mid
        else:
            hi = mid - 1
    return font(kind, lo, weight)


_MASKS: OrderedDict[tuple[str, int, str], tuple[Image.Image, int, int]] = OrderedDict()
MASK_CACHE = 1024  # testi già rasterizzati: FreeType è l'88% del tempo di disegno


def text_mask(s: str, f: Any, anchor: str) -> tuple[Image.Image, int, int]:
    """Maschera "L" del testo e scostamento dal punto di ancoraggio; in cache (LRU)."""
    key = (s, id(f), anchor)  # i font restano in _FONTS per tutta la vita del programma
    hit = _MASKS.get(key)
    if hit is not None:
        _MASKS.move_to_end(key)
        return hit
    left, top, right, bottom = f.getbbox(s, anchor=anchor)
    mask = Image.new("L", (max(1, right - left), max(1, bottom - top)))
    ImageDraw.Draw(mask).text((-left, -top), s, font=f, fill=255, anchor=anchor)
    _MASKS[key] = (mask, left, top)
    if len(_MASKS) > MASK_CACHE:
        _MASKS.popitem(last=False)
    return mask, left, top
