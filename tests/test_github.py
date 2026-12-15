"""Scheda GitHub: lettura delle risposte, errori, selezione dei progetti, disegno."""
from __future__ import annotations

import json
import queue
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from dash.app import App
from dash.config import ConfigError, validate
from dash.inputs import Tap
from dash.widgets import WIDGET_NAMES
from dash.widgets.github import GitHubWidget, eta, parse_time, prossimo_passo, titolo_commit
from tests.test_dash import MemDisplay, make_cfg

NOW = datetime(2026, 9, 24, 7, 42)
TOKEN = "ghp_segretissimo"


class FakeGitHub:
    """Risponde come api.github.com a partire da un dizionario percorso → (stato, corpo)."""

    def __init__(self, routes: dict[str, tuple[int, object]], remaining: str = "4999") -> None:
        self.routes = routes
        self.remaining = remaining
        self.calls: list[tuple[str, dict[str, str]]] = []

    def __call__(self, url: str, headers: dict[str, str], timeout: float):
        path = url.removeprefix("https://api.github.com")
        self.calls.append((path, headers))
        status, body = self.routes.get(path, (404, b""))
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        return status, {"X-RateLimit-Remaining": self.remaining}, raw


def _repo(name: str, pushed: str, issues: int = 0, **extra: object) -> dict:
    return {"name": name, "full_name": f"Hapoyo/{name}", "pushed_at": pushed,
            "open_issues_count": issues, "private": False, "archived": False, "fork": False, **extra}


ROUTES: dict[str, tuple[int, object]] = {
    "/users/Hapoyo/repos?sort=pushed&per_page=10": (200, [
        _repo("vecchio", "2025-01-01T00:00:00Z", archived=True),
        _repo("posaboe", "2026-09-21T08:00:00Z", issues=5),
        _repo("pidash", "2026-09-24T05:00:00Z", issues=1),
    ]),
    "/repos/Hapoyo/pidash/commits?per_page=1": (200, [{"commit": {"message": "aggiungi x\n\ncorpo"}}]),
    "/repos/Hapoyo/pidash/pulls?state=open&per_page=100": (200, [{}]),
    "/repos/Hapoyo/pidash/contents/PROSSIMO.md": (200, b"# Prossimo passo\n\n- [ ] provare sul pi\n"),
    "/repos/Hapoyo/posaboe/commits?per_page=1": (409, b""),     # repository vuoto
    "/repos/Hapoyo/posaboe/pulls?state=open&per_page=100": (200, [{}, {}]),
}


def _widget(tmp: str, http: FakeGitHub, **cfg: object) -> GitHubWidget:
    base = {"utente": "Hapoyo", "cache_dir": tmp, **cfg}
    return GitHubWidget(base, http=http)


class TestHelpers(unittest.TestCase):
    def test_prossimo_passo(self) -> None:
        self.assertEqual(prossimo_passo("# Titolo\n"), "Titolo")
        self.assertEqual(prossimo_passo("\n\n- [ ] collegare il gps\n- altro"), "collegare il gps")
        self.assertEqual(prossimo_passo("> [x] fatto"), "fatto")
        self.assertEqual(prossimo_passo("  \n"), "")
        self.assertLessEqual(len(prossimo_passo("a" * 500)), 160)

    def test_titolo_commit(self) -> None:
        self.assertEqual(titolo_commit("aggiungi x\n\ncorpo"), "aggiungi x")
        self.assertEqual(titolo_commit("Merge pull request #28 from a/b\n\nRifinisci la grafica"),
                         "Rifinisci la grafica")
        self.assertEqual(titolo_commit("Merge pull request #3 from a/b"), "Merge pull request #3 from a/b")
        self.assertEqual(titolo_commit(""), "")

    def test_eta(self) -> None:
        t = parse_time("2026-09-24T05:00:00Z")
        adesso = datetime(2026, 9, 24, 5, 30, tzinfo=timezone.utc)
        self.assertEqual(eta(t, adesso), "ora")
        self.assertEqual(eta(t, adesso.replace(hour=10)), "5 h")
        self.assertEqual(eta(t, datetime(2026, 9, 27, 6, tzinfo=timezone.utc)), "3 g")
        self.assertEqual(eta(None, adesso), "--")
        self.assertIsNone(parse_time("ieri"))


class TestFetch(unittest.TestCase):
    def test_reads_repos_newest_first_without_archived(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            gh = _widget(tmp, FakeGitHub(ROUTES))
            self.assertTrue(gh.refresh())
            repos, agg, err, limite = gh.snapshot()
            self.assertEqual([r.nome for r in repos], ["pidash", "posaboe"])
            pidash, posaboe = repos
            self.assertEqual((pidash.commit, pidash.issue, pidash.pr), ("aggiungi x", 0, 1))
            self.assertEqual(pidash.prossimo, "provare sul pi")
            self.assertEqual((posaboe.commit, posaboe.issue, posaboe.pr, posaboe.prossimo),
                             ("", 3, 2, ""))
            self.assertIsNone(err)
            self.assertEqual(limite, 4999)
            self.assertIsNotNone(agg)

    def test_named_repos_and_token(self) -> None:
        routes = dict(ROUTES)
        routes["/repos/Hapoyo/posaboe"] = (200, _repo("posaboe", "2026-09-21T08:00:00Z"))
        with tempfile.TemporaryDirectory() as tmp:
            http = FakeGitHub(routes)
            gh = _widget(tmp, http, repos=["posaboe", "Hapoyo/manca"], token=TOKEN)
            self.assertTrue(gh.refresh())
            self.assertEqual([r.nome for r in gh.snapshot()[0]], ["posaboe"])
            self.assertTrue(all(h.get("Authorization") == f"Bearer {TOKEN}" for _, h in http.calls))

    def test_error_keeps_old_data_and_hides_the_token(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            http = FakeGitHub(ROUTES)
            gh = _widget(tmp, http, token=TOKEN)
            http.routes = {"/user/repos?affiliation=owner&sort=pushed&per_page=10":
                           ROUTES["/users/Hapoyo/repos?sort=pushed&per_page=10"], **ROUTES}
            self.assertTrue(gh.refresh())
            http.routes = {}
            http.remaining = "0"
            http.routes["/user/repos?affiliation=owner&sort=pushed&per_page=10"] = (403, b"")
            self.assertFalse(gh.refresh())
            repos, _, err, _ = gh.snapshot()
            self.assertEqual(len(repos), 2)
            self.assertIn("limite", err or "")
            self.assertNotIn(TOKEN, err or "")

    def test_network_error(self) -> None:
        def down(url: str, headers: dict[str, str], timeout: float):
            raise OSError("rete giù")
        with tempfile.TemporaryDirectory() as tmp:
            gh = GitHubWidget({"utente": "Hapoyo", "cache_dir": tmp}, http=down)
            self.assertFalse(gh.refresh())
            self.assertIn("rete", gh.snapshot()[2] or "")

    def test_cache_survives_restart(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            gh = _widget(tmp, FakeGitHub(ROUTES))
            gh.refresh()
            again = _widget(tmp, FakeGitHub({}))
            self.assertEqual(again.snapshot()[0], gh.snapshot()[0])

    def test_refresh_is_slower_without_token(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(_widget(tmp, FakeGitHub({}), refresh_min=5).refresh_s, 15 * 60)
            self.assertEqual(_widget(tmp, FakeGitHub({}), refresh_min=5, token=TOKEN).refresh_s, 300)


class TestSelection(unittest.TestCase):
    def test_action_back_and_hits_and_stay_on_the_same_repo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            http = FakeGitHub(ROUTES)
            gh = _widget(tmp, http)
            gh.refresh()
            gh.on_action(NOW)
            self.assertEqual(gh.scelto().nome, "posaboe")
            gh.on_action(NOW)
            self.assertEqual(gh.idx, 0)
            gh.on_back(NOW)
            self.assertEqual(gh.idx, 1)
            gh.on_hit("repo:0", NOW)
            self.assertEqual(gh.idx, 0)
            gh.on_hit("repo:9", NOW)   # bottone che non c'è più
            self.assertEqual(gh.idx, 0)
            gh.on_hit("repo:1", NOW)
            lista = http.routes["/users/Hapoyo/repos?sort=pushed&per_page=10"][1]
            lista.append(_repo("nuovo", "2026-09-24T07:00:00Z"))   # sale in cima all'elenco
            gh.refresh()
            self.assertEqual(gh.scelto().nome, "posaboe")


class TestConfig(unittest.TestCase):
    def test_defaults_and_bad_values(self) -> None:
        validate(make_cfg(), WIDGET_NAMES)
        validate(make_cfg(github={"utente": "Hapoyo", "repos": ["posaboe", "altro/repo"]}),
                 WIDGET_NAMES)
        for bad in ({"repos": ["posaboe"]}, {"repos": "posaboe"}, {"max_repo": 9},
                    {"refresh_min": 0}, {"token": 5}, {"file": ""}, {"fermo_giorni": 0}):
            with self.subTest(bad=bad), self.assertRaises(ConfigError):
                validate(make_cfg(github=bad), WIDGET_NAMES)


class TestPage(unittest.TestCase):
    def _app(self, w: int, h: int, n_extra: int = 0) -> App:
        extra = [{"name": f"T{i}", "widget": "timer"} for i in range(n_extra)]
        cfg = make_cfg(display={"width": w, "height": h}, github={"demo": True},
                       pages=[{"name": "Home", "widget": "clock"}, *extra,
                              {"name": "GitHub", "widget": "github"}, {"name": "+", "widget": "new"}])
        app = App(cfg, MemDisplay(w, h), queue.Queue())
        app.page_idx = 1 + n_extra
        return app

    def test_drawn_at_every_size(self) -> None:
        for w, h, extra in ((480, 320, 0), (480, 320, 5), (960, 540, 2), (800, 480, 0)):
            app = self._app(w, h, extra)
            for i in range(4):
                app.page.widget.idx = i
                img = app.render(NOW)
                self.assertEqual(img.size, (w, h))
                colours = {c for _, c in (img.resize((80, 45)).getcolors(8192) or [])}
                self.assertGreater(len(colours), 3)
            app.close()

    def test_tap_on_a_project_button_selects_it(self) -> None:
        app = self._app(480, 320)
        app.motion.boot_start = None   # niente animazione di avvio: il tocco va alla pagina
        gh = app.page.widget
        boxes = app.renderer.hit_boxes(app)
        self.assertEqual([hit for _, hit in boxes], ["repo:0", "repo:1", "repo:2", "repo:3"])
        b = boxes[2][0]
        app.handle_tap(Tap((b.x + b.w / 2) / 480, (b.y + b.h / 2) / 320), NOW)
        self.assertEqual(gh.scelto().nome, "sito-cvv")
        inner = app.renderer.content_inner(app)   # fuori dai bottoni: progetto seguente
        app.handle_tap(Tap((inner.x + 20) / 480, (inner.y + 20) / 320), NOW)
        self.assertEqual(gh.idx, 3)
        app.close()

    def test_empty_states(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = make_cfg(github={"utente": "", "cache_dir": tmp},
                           pages=[{"name": "GitHub", "widget": "github"}])
            app = App(cfg, MemDisplay(480, 320), queue.Queue())
            self.assertFalse(app.page.widget.configurato())
            app.render(NOW)     # messaggio "scrivi github.utente", nessun thread
            app.page.widget.update(NOW)
            self.assertIsNone(app.page.widget._thread)
            app.close()


if __name__ == "__main__":
    unittest.main()
