"""Frasi "aggiungi/togli il tasto …": Needle cambia i propri tasti di prova e li salva."""
from __future__ import annotations

import json
import queue
import shutil
import tempfile
import unittest
from pathlib import Path

from tests import test_dash as td
from dash import azioni, frasi
from dash.app import App


class TestFrasiTasti(unittest.TestCase):
    def test_add_and_remove(self) -> None:
        self.assertEqual(frasi.interpreta("aggiungi il tasto accendi la cucina"),
                         [("add_needle_button", {"text": "accendi la cucina"})])
        self.assertEqual(frasi.interpreta("Togli il tasto timer 5 minuti"),
                         [("remove_needle_button", {"text": "timer 5 minuti"})])
        self.assertEqual(frasi.interpreta("rimuovi il bottone 2"), [("remove_needle_button", {"text": "2"})])

    def test_other_phrases_untouched(self) -> None:
        self.assertEqual(frasi.interpreta("timer 5 minuti"), [("start_timer", {"seconds": 300})])
        self.assertIsNone(frasi.tasti("aggiungi il tasto"))
        self.assertIsNone(frasi.tasti("aggiungi il tasto " + "a" * 50))


class TestAzioneTasti(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        self.main = Path(tmp) / "config.json"
        self.main.write_text("{}", encoding="utf-8")
        cfg = td.make_cfg()
        cfg["needle"]["queries"] = ["a", "b"]
        self.app = App(cfg, td.MemDisplay(480, 320), queue.Queue(), config_path=self.main)
        self.addCleanup(self.app.close)

    def saved(self) -> list[str]:
        return json.loads(self.main.with_name("config.local.json").read_text())["needle"]["queries"]

    def test_add_saves_and_remove(self) -> None:
        self.assertIn("aggiunto", azioni.esegui(self.app, "add_needle_button", {"text": "c"}))
        self.assertEqual(self.app.needle().queries, ["a", "b", "c"])
        self.assertEqual(self.saved(), ["a", "b", "c"])
        self.assertIn("tolto", azioni.esegui(self.app, "remove_needle_button", {"text": "1"}))
        self.assertEqual(self.saved(), ["b", "c"])

    def test_limits(self) -> None:
        self.assertTrue(azioni.esegui(self.app, "add_needle_button", {"text": "A"}).startswith("errore"))
        for t in "cdef":
            azioni.esegui(self.app, "add_needle_button", {"text": t})
        self.assertTrue(azioni.esegui(self.app, "add_needle_button", {"text": "g"}).startswith("errore"))
        self.assertTrue(azioni.esegui(self.app, "remove_needle_button", {"text": "zzz"}).startswith("errore"))


if __name__ == "__main__":
    unittest.main()


class TestSuggerimenti(unittest.TestCase):
    """Una riga nel pannello di Needle propone una frase in base all'ora; il tocco la esegue."""

    def _w(self, voci: list[dict]) -> "NeedleWidget":
        from dash.widgets.needle import NeedleWidget
        w = NeedleWidget({"queries": ["a"], "suggerimenti": voci}, post=lambda *a, **k: {})
        w._online = True
        return w

    def test_windows_and_midnight(self) -> None:
        from datetime import datetime
        w = self._w([{"dalle": "07:00", "alle": "10:00", "frase": "meteo posizione"},
                     {"dalle": "23:30", "alle": "02:00", "frase": "spegni tutte le luci", "testo": "spengo le luci"}])
        for ora, atteso in ((datetime(2026, 12, 18, 8, 0), "meteo posizione"),
                            (datetime(2026, 12, 18, 12, 0), ""),
                            (datetime(2026, 12, 18, 23, 45), "spengo le luci"),
                            (datetime(2026, 12, 19, 1, 0), "spengo le luci")):
            w.aggiorna_suggerimento(ora)
            self.assertEqual(w.suggerimento(), atteso, ora)

    def test_tap_runs_once_per_window(self) -> None:
        from datetime import datetime
        w = self._w([{"dalle": "23:30", "alle": "02:00", "frase": "spegni tutte le luci"}])
        chiesti: list[str] = []
        w.chiedi = lambda f: chiesti.append(f) or True   # type: ignore[method-assign]
        sera = datetime(2026, 12, 18, 23, 40)
        w.aggiorna_suggerimento(sera)
        w.on_hit("sug", sera)
        self.assertEqual(chiesti, ["spegni tutte le luci"])
        w.aggiorna_suggerimento(datetime(2026, 12, 19, 0, 30))   # stessa notte: non si ripropone
        self.assertEqual(w.suggerimento(), "")
        w.aggiorna_suggerimento(datetime(2026, 12, 19, 23, 40))  # notte dopo: sì
        self.assertEqual(w.suggerimento(), "spegni tutte le luci")

    def test_config_validation(self) -> None:
        from dash.config import ConfigError, _valida_suggerimenti
        _valida_suggerimenti([{"dalle": "07:00", "alle": "10:00", "frase": "x"}])
        for bad in ([{"dalle": "7:00", "alle": "10:00", "frase": "x"}],
                    [{"dalle": "07:00", "alle": "07:00", "frase": "x"}],
                    [{"dalle": "07:00", "alle": "10:00", "frase": " "}]):
            with self.assertRaises(ConfigError):
                _valida_suggerimenti(bad)


class TestRefreshPannello(unittest.TestCase):
    """A pagina ferma l'intero pannello viene riscritto ogni tanto (un pannello SPI può perdere un fotogramma)."""

    def test_full_rewrite_every_30s(self) -> None:
        from datetime import datetime
        d = td.MemDisplay(480, 320)
        chiamate: list[str] = []
        d.refresh = lambda: chiamate.append("refresh")   # type: ignore[method-assign]
        app = App(td.make_cfg(), d, queue.Queue())
        self.addCleanup(app.close)
        now = datetime(2026, 12, 18, 12, 0, 0)
        app.step(now, 0.0, animate=False)
        app.step(now, 10.0, animate=False)
        self.assertEqual(chiamate, [])
        app.step(now, 31.0, animate=False)
        self.assertEqual(chiamate, ["refresh"])
        app.step(now, 40.0, animate=False)
        self.assertEqual(chiamate, ["refresh"])
