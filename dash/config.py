"""Caricamento e validazione della configurazione JSON."""
from __future__ import annotations

import copy
import json
import logging
import threading
from pathlib import Path
from typing import Any

from .hue import COLORI, TEMPERATURE

log = logging.getLogger(__name__)
_SALVA = threading.Lock()   # config.local.json si scrive anche dai thread dei server (terminale)

MAX_AZIONI = 30                # voci di needle.azioni
MAX_TIMER_S = 180 * 60         # come `azioni.MAX_TIMER_MIN`
PAGINE_APRIBILI = ("home", "weather", "timer", "alarm", "system", "settings")   # chiavi di `azioni.PAGINE`

DEFAULTS: dict[str, Any] = {
    "display": {"driver": "sim", "width": 480, "height": 320, "rotate": 0, "tick_s": 0.5},
    "sim": {"out_dir": "out", "scale": 2, "keep_frames": False,
            "web_host": "127.0.0.1", "web_port": 0},
    "theme": {"palette": {}},
    "location": {"mode": "fixed", "name": "", "city": "", "lat": 0.0, "lon": 0.0, "refresh_h": 6,
                 "gps_device": "", "wifi": True},
    "clock": {"progress": "day"},
    "system": {"sample_s": 2, "refresh_s": 2, "history": 90},
    "weather": {"refresh_min": 30, "cache_dir": "out", "demo": False},
    "timer": {"presets_s": [60, 300, 600], "step_s": 10, "labels": {}},
    "alarm": {"ring_max_min": 10, "alarms": []},
    "pages": [{"name": "Home", "widget": "clock"}],
    "hue": {"bridge": "", "key": "", "timeout_s": 2},
    "needle": {"url": "http://127.0.0.1:8090", "timeout_s": 15, "reset": True,
               "esegui": True, "soglia": 0.6, "soglia_pagine": 0.35, "soglia_luci": 0.4,
               "naviga": True, "regole": True, "azioni": [],
               "queries": ["meteo posizione", "timer 5 minuti", "apri la pagina sistema",
                           "vai alla home"],
               "suggerimenti": [
                   {"dalle": "07:00", "alle": "10:00", "frase": "meteo posizione"},
                   {"dalle": "18:30", "alle": "23:00", "frase": "accendi il soggiorno"},
                   {"dalle": "23:30", "alle": "02:00", "frase": "spegni tutte le luci"}]},
    "github": {"utente": "", "token": "", "repos": [], "max_repo": 4, "refresh_min": 15,
               "fermo_giorni": 14, "file": "PROSSIMO.md", "timeout_s": 10, "cache_dir": "out",
               "demo": False},
    "new": {"tipi": ["timer", "alarm", "needle", "github", "terminale"]},
    "voce": {"porta": 0, "host": "0.0.0.0", "cert": "", "key": "", "token": ""},
    "terminale": {"porta": 0, "host": "0.0.0.0", "locale": True, "token": "", "dispositivi": []},
    "wifi": {"auto": True, "attesa_s": 30, "tentativi": 5},
    "motion": {"livello": "pieno", "fps": 8, "avvio": True},
    "backlight": {"level": 100, "mode": "auto"},
    "power": {"cmd": ["sudo", "-n", "/usr/bin/systemctl", "poweroff"], "monitor": True,
              "sample_s": 5},
    "fb": {"device": "auto", "pixel_scale": 1, "console_off": True},
    "input": {"keyboard": True, "gpio": None, "buzzer_pin": None, "sound": False,
              "touch": {"enabled": False, "device": "auto", "swap_xy": False, "invert_x": False,
                        "invert_y": False, "x_min": None, "x_max": None, "y_min": None,
                        "y_max": None, "debounce_s": 0.15, "debug": False}},
}


class ConfigError(ValueError):
    """Configurazione non valida."""


def _merge(base: dict[str, Any], over: dict[str, Any]) -> dict[str, Any]:
    """Unione ricorsiva: i valori di `over` sovrascrivono `base`."""
    out = copy.deepcopy(base)
    for key, val in over.items():
        if isinstance(val, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], val)
        else:
            out[key] = val
    return out


def validate(cfg: dict[str, Any], known_widgets: set[str]) -> None:
    """Solleva ConfigError se la configurazione è incoerente."""
    d = cfg["display"]
    if d["driver"] not in ("sim", "fb"):
        raise ConfigError("display.driver deve essere 'sim' o 'fb'")
    auto = d["width"] == "auto" or d["height"] == "auto"
    if auto and d["driver"] != "fb":
        raise ConfigError("display.width/height 'auto' vale solo con driver 'fb'")
    if not auto and (not isinstance(d["width"], int) or not isinstance(d["height"], int)
                     or d["width"] <= 0 or d["height"] <= 0):
        raise ConfigError("display.width/height devono essere interi > 0 oppure 'auto'")
    if d["rotate"] not in (0, 90, 180, 270):
        raise ConfigError("display.rotate deve essere 0, 90, 180 o 270")
    if cfg["location"]["mode"] not in ("auto", "ip", "city", "fixed"):
        raise ConfigError("location.mode deve essere 'auto', 'ip', 'city' o 'fixed'")
    if cfg["location"]["mode"] == "city" and not (cfg["location"].get("city") or cfg["location"].get("name")):
        raise ConfigError("location.mode 'city' richiede location.city")
    bl = cfg["backlight"]
    if bl.get("mode") not in ("auto", "hw", "sw"):
        raise ConfigError("backlight.mode deve essere 'auto', 'hw' o 'sw'")
    if not isinstance(bl.get("level"), (int, float)) or not 10 <= bl["level"] <= 100:
        raise ConfigError("backlight.level deve essere un numero fra 10 e 100")
    cmd = cfg["power"].get("cmd")
    if cmd is not None and (not isinstance(cmd, list) or not all(isinstance(c, str) for c in cmd)):
        raise ConfigError("power.cmd deve essere una lista di stringhe (o null per disattivarlo)")
    wf = cfg["wifi"]
    if not isinstance(wf.get("attesa_s"), (int, float)) or not 0 <= wf["attesa_s"] <= 600:
        raise ConfigError("wifi.attesa_s deve essere un numero fra 0 e 600")
    if not isinstance(wf.get("tentativi"), int) or not 1 <= wf["tentativi"] <= 20:
        raise ConfigError("wifi.tentativi deve essere un intero fra 1 e 20")
    mo = cfg["motion"]
    if mo.get("livello") not in ("off", "eventi", "pieno"):
        raise ConfigError("motion.livello deve essere 'off', 'eventi' o 'pieno'")
    if not isinstance(mo.get("fps"), (int, float)) or not 1 <= mo["fps"] <= 30:
        raise ConfigError("motion.fps deve essere un numero fra 1 e 30")
    hue = cfg["hue"]
    if not isinstance(hue.get("bridge"), str) or not isinstance(hue.get("key"), str):
        raise ConfigError("hue.bridge e hue.key devono essere stringhe (vuote se Hue non si usa)")
    if not isinstance(hue.get("timeout_s"), (int, float)) or not 0.5 <= hue["timeout_s"] <= 30:
        raise ConfigError("hue.timeout_s deve essere un numero fra 0,5 e 30")
    nd = cfg["needle"]
    if not str(nd.get("url", "")).startswith("http://"):
        raise ConfigError("needle.url deve essere un indirizzo http:// (il servizio è locale)")
    for chiave in ("soglia", "soglia_pagine", "soglia_luci"):
        if not isinstance(nd.get(chiave), (int, float)) or not 0 <= nd[chiave] <= 1:
            raise ConfigError(f"needle.{chiave} deve essere un numero fra 0 e 1")
    if not isinstance(nd.get("regole"), bool):
        raise ConfigError("needle.regole deve essere true o false")
    _valida_azioni(nd.get("azioni"))
    qs = nd.get("queries")
    if not isinstance(qs, list) or not 1 <= len(qs) <= 6 or not all(isinstance(q, str) for q in qs):
        raise ConfigError("needle.queries deve essere una lista da 1 a 6 frasi")
    _valida_suggerimenti(nd.get("suggerimenti"))
    vo = cfg["voce"]
    if isinstance(vo.get("porta"), bool) or not isinstance(vo.get("porta"), int) \
            or not 0 <= vo["porta"] <= 65535:
        raise ConfigError("voce.porta deve essere un intero fra 0 (spento) e 65535")
    for chiave in ("host", "cert", "key", "token"):
        if not isinstance(vo.get(chiave), str):
            raise ConfigError(f"voce.{chiave} deve essere una stringa")
    if vo["key"] and not vo["cert"]:
        raise ConfigError("voce.key senza voce.cert: servono entrambi (o nessuno, per l'autofirmato)")
    _valida_github(cfg["github"])
    _valida_terminale(cfg["terminale"])
    if cfg["clock"]["progress"] not in ("day", "daylight", "hour"):
        raise ConfigError("clock.progress deve essere 'day', 'daylight' o 'hour'")
    if not cfg["pages"]:
        raise ConfigError("serve almeno una pagina in 'pages'")
    for i, page in enumerate(cfg["pages"], 1):
        widget = page.get("widget")
        if widget not in known_widgets:
            raise ConfigError(f"pagina {i}: widget '{widget}' sconosciuto "
                              f"(validi: {', '.join(sorted(known_widgets))})")
        if not str(page.get("name", "")).strip():
            raise ConfigError(f"pagina {i}: manca il nome da scrivere sulla scheda")
    for a in cfg["alarm"]["alarms"]:
        try:
            hh, mm = (int(p) for p in a["time"].split(":"))
        except (KeyError, ValueError) as exc:
            raise ConfigError(f"sveglia non valida: {a}") from exc
        if not (0 <= hh < 24 and 0 <= mm < 60):
            raise ConfigError(f"orario sveglia fuori range: {a['time']}")
        if any(day not in range(7) for day in a.get("days", [])):
            raise ConfigError(f"giorni sveglia: usare 0=lun … 6=dom ({a})")


def local_path(path: str | Path) -> Path:
    """File delle impostazioni personali accanto al principale: config.json → config.local.json."""
    p = Path(path)
    return p.with_name(f"{p.stem}.local{p.suffix}")


def _read_json(p: Path) -> dict[str, Any]:
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ConfigError(f"file di configurazione non trovato: {p}") from exc
    except json.JSONDecodeError as exc:
        raise ConfigError(f"JSON non valido in {p}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ConfigError(f"{p}: la radice del JSON deve essere un oggetto")
    return raw


def save_local(path: str | Path, changes: dict[str, Any]) -> Path:
    """Scrive le voci di `changes` in `config.local.json`, conservando le altre.

    Serve alle Impostazioni: pagine, calibrazione, luminosità restano fuori da Git. I dizionari
    si uniscono in profondità: salvare `input.touch` non cancella `input.gpio`.
    """
    local = local_path(path)
    with _SALVA:   # leggere, unire e scrivere in un colpo: due salvataggi non si perdono a vicenda
        data = _merge(_read_json(local) if local.exists() else {}, changes)
        tmp = local.with_suffix(f"{local.suffix}.tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        # può contenere la chiave del bridge Hue: un file nuovo nasce 600, uno esistente conserva i permessi
        tmp.chmod(local.stat().st_mode & 0o777 if local.exists() else 0o600)
        tmp.replace(local)  # sostituzione atomica: niente file mezzo scritto se manca corrente
    return local


def load_config(path: str | Path, known_widgets: set[str]) -> dict[str, Any]:
    """Legge il file JSON, applica default e impostazioni personali (`*.local.json`), valida.

    Il file locale non è in Git: `git pull` aggiorna config.json senza toccare le modifiche
    fatte sul Raspberry. Contiene solo le voci da cambiare.
    """
    p = Path(path)
    cfg = _merge(DEFAULTS, _read_json(p))
    local = local_path(p)
    if local.exists():
        cfg = _merge(cfg, _read_json(local))
    validate(cfg, known_widgets)
    if not any(pg["widget"] == "new" for pg in cfg["pages"]):
        # senza la scheda "+" non si possono aggiungere timer e sveglia dal dashboard
        log.warning('nessuna scheda "+" in pages: aggiungi {"name": "+", "widget": "new"} '
                    "in %s per gestire le schede dallo schermo", local if local.exists() else p)
    return cfg


def _valida_github(gh: dict[str, Any]) -> None:
    """`github`: utente, token e repository per la scheda dei progetti."""
    for chiave in ("utente", "token", "file"):
        if not isinstance(gh.get(chiave), str):
            raise ConfigError(f"github.{chiave} deve essere una stringa")
    if not gh["file"].strip() or gh["file"].startswith("/"):
        raise ConfigError("github.file deve essere un percorso nel repository (es. PROSSIMO.md)")
    repos = gh.get("repos")
    if not isinstance(repos, list) or not all(isinstance(r, str) and r.strip() for r in repos):
        raise ConfigError("github.repos deve essere una lista di nomi (\"posaboe\" o \"utente/repo\")")
    if any("/" not in r for r in repos) and not gh["utente"].strip():
        raise ConfigError("github.repos senza \"utente/\" davanti richiede github.utente")
    if not _intero(gh.get("max_repo"), 1, 6):
        raise ConfigError("github.max_repo deve essere un intero da 1 a 6")
    if not _intero(gh.get("refresh_min"), 1, 24 * 60):
        raise ConfigError("github.refresh_min deve essere un intero di minuti (almeno 1)")
    if not _intero(gh.get("fermo_giorni"), 1, 365):
        raise ConfigError("github.fermo_giorni deve essere un intero da 1 a 365")
    if not isinstance(gh.get("timeout_s"), (int, float)) or not 1 <= gh["timeout_s"] <= 60:
        raise ConfigError("github.timeout_s deve essere un numero fra 1 e 60")


def _valida_terminale(te: dict[str, Any]) -> None:
    """`terminale`: porta, codice, questo Pi sì/no e dispositivi salvati."""
    from .terminale import MAX_HOST, valida_host
    if isinstance(te.get("porta"), bool) or not _intero(te.get("porta"), 0, 65535):
        raise ConfigError("terminale.porta deve essere un intero fra 0 (spento) e 65535")
    for chiave in ("host", "token"):
        if not isinstance(te.get(chiave), str):
            raise ConfigError(f"terminale.{chiave} deve essere una stringa")
    if te["token"] and len(te["token"]) < 16:
        raise ConfigError("terminale.token troppo corto: almeno 16 caratteri (o vuoto: lo crea pi-dash)")
    if not isinstance(te.get("locale"), bool):
        raise ConfigError("terminale.locale deve essere true o false")
    voci = te.get("dispositivi")
    if not isinstance(voci, list) or len(voci) > MAX_HOST:
        raise ConfigError(f"terminale.dispositivi deve essere una lista di al massimo {MAX_HOST} voci")
    for i, voce in enumerate(voci, 1):
        try:
            valida_host(voce)
        except ValueError as exc:
            raise ConfigError(f"terminale.dispositivi[{i}]: {exc}") from exc


def _intero(v: Any, minimo: int, massimo: int) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and minimo <= v <= massimo


def _ora(v: Any) -> bool:
    """"HH:MM" valido."""
    if not isinstance(v, str) or len(v) != 5 or v[2] != ":" or not (v[:2] + v[3:]).isdigit():
        return False
    return int(v[:2]) < 24 and int(v[3:]) < 60


def _valida_suggerimenti(voci: Any) -> None:
    """`needle.suggerimenti`: finestre orarie (anche a cavallo di mezzanotte) con la frase proposta."""
    if not isinstance(voci, list) or len(voci) > 12:
        raise ConfigError("needle.suggerimenti deve essere una lista di al massimo 12 voci")
    for i, v in enumerate(voci, 1):
        dove = f"needle.suggerimenti[{i}]"
        if not isinstance(v, dict) or not _ora(v.get("dalle")) or not _ora(v.get("alle")):
            raise ConfigError(f"{dove} vuole dalle e alle nel formato HH:MM")
        if v["dalle"] == v["alle"]:
            raise ConfigError(f"{dove}: dalle e alle non possono coincidere")
        if not isinstance(v.get("frase"), str) or not v["frase"].strip():
            raise ConfigError(f"{dove}.frase manca")
        if "testo" in v and not isinstance(v["testo"], str):
            raise ConfigError(f"{dove}.testo deve essere una stringa")


def _valida_azioni(azioni: Any) -> None:
    """`needle.azioni`: voci con frasi chiave e, da sole o insieme, timer, sveglia, luci e pagina."""
    if not isinstance(azioni, list) or len(azioni) > MAX_AZIONI:
        raise ConfigError(f"needle.azioni deve essere una lista di al massimo {MAX_AZIONI} voci")
    for i, a in enumerate(azioni, 1):
        dove = f"needle.azioni[{i}]"
        if not isinstance(a, dict):
            raise ConfigError(f"{dove} deve essere un oggetto")
        if not isinstance(a.get("nome"), str) or not a["nome"].strip():
            raise ConfigError(f"{dove}.nome manca")
        frasi = a.get("frasi")
        if (not isinstance(frasi, list) or not 1 <= len(frasi) <= 8
                or not all(isinstance(f, str) and f.strip() for f in frasi)):
            raise ConfigError(f"{dove}.frasi deve essere una lista da 1 a 8 frasi non vuote")
        if not any(a.get(k) for k in ("timer", "sveglia", "luci", "pagina")):
            raise ConfigError(f"{dove} non fa nulla: serve timer, sveglia, luci o pagina")
        t = a.get("timer")
        if t is not None:
            if not isinstance(t, dict) or not set(t) <= {"ore", "minuti", "secondi"} or not all(
                    _intero(v, 0, MAX_TIMER_S) for v in t.values()):
                raise ConfigError(f"{dove}.timer vuole ore, minuti, secondi (interi)")
            totale = t.get("ore", 0) * 3600 + t.get("minuti", 0) * 60 + t.get("secondi", 0)
            if not 1 <= totale <= MAX_TIMER_S:
                raise ConfigError(f"{dove}.timer da 1 s a 180 minuti")
        s = a.get("sveglia")
        if s is not None:
            try:
                hh, mm = (int(x) for x in str(s).split(":"))
                valido = isinstance(s, str) and 0 <= hh < 24 and 0 <= mm < 60
            except ValueError:
                valido = False
            if not valido:
                raise ConfigError(f"{dove}.sveglia deve essere un orario HH:MM")
        g = a.get("giorni")
        if g is not None and (not isinstance(g, list) or not g or not all(_intero(d, 0, 6) for d in g)):
            raise ConfigError(f"{dove}.giorni deve essere una lista di numeri da 0 (lunedì) a 6")
        if g is not None and s is None:
            raise ConfigError(f"{dove}.giorni serve solo con una sveglia")
        if a.get("pagina") is not None and a["pagina"] not in PAGINE_APRIBILI:
            raise ConfigError(f"{dove}.pagina deve essere una tra {', '.join(PAGINE_APRIBILI)}")
        luci = a.get("luci")
        if luci is not None:
            if not isinstance(luci, list) or not 1 <= len(luci) <= 10:
                raise ConfigError(f"{dove}.luci deve essere una lista da 1 a 10 comandi")
            for luce in luci:
                if (not isinstance(luce, dict) or not isinstance(luce.get("stanza"), str)
                        or not luce["stanza"].strip()):
                    raise ConfigError(f"{dove}.luci: ogni comando vuole la stanza ('tutte' per casa)")
                if "acceso" in luce and not isinstance(luce["acceso"], bool):
                    raise ConfigError(f"{dove}.luci: acceso deve essere true o false")
                if "percentuale" in luce and not _intero(luce["percentuale"], 1, 100):
                    raise ConfigError(f"{dove}.luci: percentuale da 1 a 100")
                if "colore" in luce and luce["colore"] not in COLORI:
                    raise ConfigError(f"{dove}.luci: colore tra {', '.join(COLORI)}")
                if "temperatura" in luce and luce["temperatura"] not in TEMPERATURE:
                    raise ConfigError(f"{dove}.luci: temperatura tra {', '.join(TEMPERATURE)}")
                if "colore" in luce and "temperatura" in luce:
                    raise ConfigError(f"{dove}.luci: colore e temperatura non insieme")
