"""Terminale ssh dal telefono: rete locale, dispositivi, sessioni, file, server, scheda."""
from __future__ import annotations

import base64
import copy
import http.client
import json
import os
import queue
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path
from typing import Any
from unittest import mock

from dash import terminale as te
from dash.app import App
from dash.config import DEFAULTS, ConfigError, _merge, validate
from dash.render.pages import terminale as pagina
from dash.widgets import WIDGET_NAMES
from dash.widgets.terminale import QR_S, TerminaleWidget
from tests import test_dash as td

NOW = datetime(2026, 9, 24, 7, 42)
TOKEN = "codice-di-prova-lungo-abbastanza"


class TestReteLocale(unittest.TestCase):
    def test_solo_indirizzi_di_casa(self) -> None:
        for ip in ("192.168.1.20", "10.0.0.7", "172.16.4.1", "172.31.255.1", "127.0.0.1",
                   "169.254.3.3", "::1", "fe80::1%wlan0", "fd12::4", "::ffff:192.168.1.5"):
            self.assertTrue(te.locale(ip), ip)
        # fuori casa, Tailscale/CGNAT compreso: rifiutati
        for ip in ("8.8.8.8", "100.101.102.103", "172.32.0.1", "2a00:1450::1", "::ffff:8.8.8.8",
                   "", "non-un-ip"):
            self.assertFalse(te.locale(ip), ip)


class TestDispositivi(unittest.TestCase):
    def test_valida(self) -> None:
        d = te.valida_host({"nome": " barca ", "indirizzo": "barca.local", "utente": "pi",
                            "porta": "2222", "comandi": "uptime\n\n  df -h  "})
        self.assertEqual(d, {"nome": "barca", "indirizzo": "barca.local", "utente": "pi",
                             "porta": 2222, "comandi": ["uptime", "df -h"]})
        self.assertEqual(te.valida_host({"indirizzo": "192.168.1.9"})["nome"], "192.168.1.9")

    def test_utente_con_spazio(self):
        d = te.valida_host({"indirizzo": "192.168.1.20", "utente": "mario rossi"})
        h = te.Host("pc", d["nome"], d["indirizzo"], d["utente"])
        self.assertEqual(te.argv_sessione(h)[0][-1], "mario rossi@192.168.1.20")

    def test_rifiuta_opzioni_e_valori_strani(self) -> None:
        for d in ({"indirizzo": "-oProxyCommand=sh"}, {"indirizzo": ""},
                  {"indirizzo": "a b;rm"}, {"indirizzo": "x", "utente": "-l"},
                  {"indirizzo": "x", "utente": "a -b"}, {"indirizzo": "x", "porta": 0},
                  {"indirizzo": "x", "porta": True}, {"indirizzo": "x", "comandi": ["a"] * 13},
                  "stringa"):
            with self.assertRaises(ValueError, msg=str(d)):
                te.valida_host(d)

    def test_rubrica(self) -> None:
        salvati: list[dict[str, Any]] = []
        r = te.Rubrica({"dispositivi": [{"nome": "Barca", "indirizzo": "1.2.3.4"},
                                        {"nome": "barca", "indirizzo": "1.2.3.5"},
                                        {"nome": "rotto", "indirizzo": "-x"}]},
                       salvati.append, nome_locale="pidash")
        self.assertEqual([h.id for h in r.elenco()], ["pi", "barca", "barca-2"])  # quello rotto scartato
        self.assertTrue(r.elenco()[0].locale)
        h = r.metti({"nome": "pi", "indirizzo": "nas.local", "utente": "admin"})
        self.assertEqual(h.id, "pi-2")                       # "pi" è di questo Pi
        r.metti({"id": "barca", "nome": "barca", "indirizzo": "1.2.3.4", "utente": "root"})
        self.assertEqual(r.trova("barca").destinazione, "root@1.2.3.4")
        self.assertTrue(r.togli("barca-2"))
        self.assertFalse(r.togli("manca"))
        ultimo = salvati[-1]["terminale"]["dispositivi"]
        self.assertEqual([d["nome"] for d in ultimo], ["barca", "pi"])
        self.assertNotIn("id", ultimo[0])
        senza = te.Rubrica({"locale": False, "dispositivi": []})
        self.assertEqual(senza.elenco(), [])

    def test_comandi_ssh(self) -> None:
        h = te.Host("barca", "barca", "barca.local", "pi", 2222)
        argv = te.argv_comando(h, "ls")
        self.assertEqual(argv[:3], ["ssh", "-p", "2222"])
        self.assertIn("BatchMode=yes", argv)
        self.assertEqual(argv[-2:], ["pi@barca.local", "ls"])
        shell, cwd = te.argv_sessione(h)
        self.assertNotIn("BatchMode=yes", shell)    # nel terminale si risponde alle domande
        self.assertEqual(shell[-1], "pi@barca.local")
        copia, _ = te.argv_sessione(h, "chiave")
        self.assertEqual(copia[0], "ssh-copy-id")
        self.assertEqual(te.argv_comando(te.Host("pi", "pi"), "ls"), ["sh", "-c", "ls"])
        with self.assertRaises(ValueError):
            te.argv_sessione(te.Host("pi", "pi"), "chiave")
        self.assertIn("chiave", te.errore_ssh("pi@x: Permission denied (publickey).", 255))
        self.assertEqual(te.errore_ssh("ssh: connect to host x port 22: Connection timed out", 255),
                         "host non raggiungibile")

    def test_nomi_di_file(self) -> None:
        self.assertEqual(te.nome_file(" foto à.jpg "), "foto à.jpg")
        for n in ("", ".", "..", "a/b", "a\0b", "x" * 256, None, "a\nb"):
            with self.assertRaises(ValueError, msg=repr(n)):
                te.nome_file(n)
        self.assertEqual(te.unisci("/tmp/", "a"), "/tmp/a")
        self.assertEqual(te.unisci("/", "a"), "/a")


class TestFileInLocale(unittest.TestCase):
    """Comandi dei file eseguiti davvero con `sh` sul "dispositivo" questo Pi."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.srv = te.TerminaleServer(TOKEN, te.Rubrica({}), None)
        self.pi = te.Host(te.LOCALE, "pi")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_elenco(self) -> None:
        (self.dir / "b.txt").write_bytes(b"12345")
        (self.dir / "A cartella").mkdir()
        (self.dir / "nome\tcon tab").write_text("x")
        r = self.srv.elenco_file(self.pi, str(self.dir))
        self.assertEqual(r["percorso"], str(self.dir.resolve()))
        self.assertEqual([(v["nome"], v["tipo"]) for v in r["voci"]],
                         [("A cartella", "d"), ("b.txt", "f"), ("nome\tcon tab", "f")])
        self.assertEqual(r["voci"][1]["dim"], 5)
        with self.assertRaises(ValueError):
            self.srv.elenco_file(self.pi, str(self.dir / "manca"))

    def test_nuova_cartella(self) -> None:
        self.srv.nuova_cartella(self.pi, str(self.dir), "nuova")
        self.assertTrue((self.dir / "nuova").is_dir())
        with self.assertRaises(ValueError):
            self.srv.nuova_cartella(self.pi, str(self.dir), "nuova")   # c'è già

    def test_carica_controlla_la_lunghezza(self) -> None:
        dest = self.dir / "file.bin"
        dest.write_bytes(b"vecchio")
        rc, _, _ = self.srv.esegui(self.pi, te.comando_carica(str(dest), 3), b"nuovo")
        self.assertEqual(rc, 5)                        # 5 byte invece di 3: niente sostituzione
        self.assertEqual(dest.read_bytes(), b"vecchio")
        self.assertEqual([p.name for p in self.dir.iterdir()], ["file.bin"])   # nessun temporaneo
        rc, _, _ = self.srv.esegui(self.pi, te.comando_carica(str(dest), 5), b"nuovo")
        self.assertEqual((rc, dest.read_bytes()), (0, b"nuovo"))


class TestFileSuWindows(unittest.TestCase):
    def setUp(self) -> None:
        self.srv = te.TerminaleServer(TOKEN, te.Rubrica({}), None)
        self.pc = te.Host("pc", "pc", "192.168.1.20")

    def test_riconosce_windows_una_volta_sola(self) -> None:
        with mock.patch.object(self.srv, "esegui", return_value=(0, b"Windows_NT $env:OS\r\n", "")) as e:
            self.assertTrue(self.srv.windows(self.pc))
            self.assertTrue(self.srv.windows(self.pc))
        self.assertEqual(e.call_count, 1)

    def test_linux_e_host_spento(self) -> None:
        with mock.patch.object(self.srv, "esegui", return_value=(255, b"", "timed out")):
            self.assertFalse(self.srv.windows(self.pc))
        with mock.patch.object(self.srv, "esegui", return_value=(0, b"%OS% :OS\n", "")):
            self.assertFalse(self.srv.windows(self.pc))

    def test_percorso_mai_nel_comando_in_chiaro(self) -> None:
        cattivo = "a'; Remove-Item x; '"
        comando = te.windows_elenco(cattivo)
        script = base64.b64decode(comando.split()[-1]).decode("utf-16-le")
        self.assertNotIn("Remove-Item x", script)
        self.assertLess(len(te.windows_carica("C:/" + "x" * 255, 10)), 8000)   # limite di cmd


class TestSessione(unittest.TestCase):
    def test_shell_vera_in_un_pseudo_terminale(self) -> None:
        s = te.Sessione("s1", "prova", "pi", ["sh"], None, cols=77, rows=21)
        try:
            s.scrivi(b"stty size; echo fatto-$((6*7))\n")
            uscita, pos = b"", 0
            for _ in range(40):
                r = s.leggi(pos, attesa=0.25)
                uscita += base64.b64decode(r["dati"])
                pos = r["fine"]
                if b"fatto-42" in uscita:
                    break
            self.assertIn(b"21 77", uscita)
            self.assertIn(b"fatto-42", uscita)
            s.dimensioni(100, 30)
            s.scrivi(b"exit 3\n")
            for _ in range(40):
                r = s.leggi(pos, attesa=0.25)
                pos = r["fine"]
                if r["finita"]:
                    break
            self.assertTrue(r["finita"])
            self.assertEqual(r["codice"], 3)
        finally:
            s.chiudi()

    def test_chiudi_e_limite(self) -> None:
        orologio = td.FakeClock()
        t = te.Terminali(clock=orologio)
        pi = te.Host(te.LOCALE, "pi")
        with mock.patch.object(te, "argv_sessione", return_value=(["sh"], None)):
            aperte = [t.apri(pi, "shell", 80, 24) for _ in range(te.MAX_SESSIONI)]
            with self.assertRaises(ValueError):
                t.apri(pi, "shell", 80, 24)
            t.chiudi(aperte[0].id)
            self.assertIsNone(t.trova(aperte[0].id))
            self.assertEqual(t.attive(), te.MAX_SESSIONI - 1)
            orologio.t += te.INATTIVA_S + 1        # nessuno le legge più: si chiudono da sole
            t.pulisci()
            self.assertEqual(t.elenco(), [])
        for s in aperte:
            for _ in range(40):
                if s.finita:
                    break
                time.sleep(0.05)
            self.assertTrue(s.finita)

    def test_uscita_oltre_il_buffer(self) -> None:
        with mock.patch.object(te, "BUFFER", 1000):
            s = te.Sessione("s2", "prova", "pi", ["sh", "-c", "head -c 5000 /dev/zero | tr '\\0' x"],
                            None)
            pos = 0
            for _ in range(60):        # come il telefono: si riparte da dove si era arrivati
                r = s.leggi(pos, attesa=0.1)
                pos = r["fine"]
                if r["finita"]:
                    break
            self.assertTrue(r["finita"])
            self.assertEqual(r["fine"], 5000)          # niente perso alla fine del programma
            vecchio = s.leggi(0, attesa=0)                # chi riparte da 0 ha solo gli ultimi 1000
            self.assertTrue(vecchio["perso"])
            self.assertEqual(base64.b64decode(vecchio["dati"]), b"x" * 1000)


class TestServer(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.salvati: list[dict[str, Any]] = []
        self.rubrica = te.Rubrica({"dispositivi": [{"nome": "barca", "indirizzo": "192.168.1.31"}]},
                                  self.salvati.append, nome_locale="pidash")
        self.srv = te.TerminaleServer(TOKEN, self.rubrica, None)   # nei test HTTP senza TLS
        self.porta = self.srv.avvia("127.0.0.1", 0)

    def tearDown(self) -> None:
        self.srv.close()
        self.tmp.cleanup()

    def _req(self, metodo: str, path: str, body: Any = None, raw: bytes | None = None,
             token: str | None = TOKEN) -> tuple[int, bytes]:
        c = http.client.HTTPConnection("127.0.0.1", self.porta, timeout=10)
        h = {"X-Token": token} if token else {}
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        c.request(metodo, path, body=data, headers=h)
        r = c.getresponse()
        out = r.status, r.read()
        c.close()
        return out

    def test_codice_obbligatorio(self) -> None:
        self.assertEqual(self._req("GET", "/")[0], 200)        # la pagina sì: il codice è nel link
        self.assertEqual(self._req("GET", "/static/xterm.js")[0], 200)
        for metodo, path in (("GET", "/api/stato"), ("POST", "/api/host"),
                             ("GET", "/api/file/scarica?h=pi&p=/etc/hostname")):
            self.assertEqual(self._req(metodo, path, token=None)[0], 403, path)
            self.assertEqual(self._req(metodo, path, token="sbagliato")[0], 403, path)
        # il codice nell'indirizzo vale solo per lo scaricamento, non per le API
        self.assertEqual(self._req("GET", f"/api/stato?t={TOKEN}", token=None)[0], 403)

    def test_fuori_dalla_rete_locale_nessuna_risposta(self) -> None:
        with mock.patch.object(te, "locale", return_value=False):
            with self.assertRaises((http.client.RemoteDisconnected, ConnectionError)):
                self._req("GET", "/")

    def test_dispositivi(self) -> None:
        code, body = self._req("GET", "/api/stato")
        self.assertEqual([h["id"] for h in json.loads(body)["host"]], ["pi", "barca"])
        code, body = self._req("POST", "/api/host", {"nome": "nas", "indirizzo": "nas.local"})
        self.assertEqual(code, 200)
        self.assertEqual([h["id"] for h in json.loads(body)["host"]], ["pi", "barca", "nas"])
        code, body = self._req("POST", "/api/host", {"nome": "x", "indirizzo": "-oProxyCommand=x"})
        self.assertEqual(code, 400)
        self.assertEqual(self._req("POST", "/api/host/togli", {"id": "nas"})[0], 200)
        self.assertEqual(len(self.salvati), 2)
        self.assertEqual(self._req("POST", "/api/host", raw=b"x" * (te.MAX_CORPO + 1))[0], 400)

    def test_terminale(self) -> None:
        with mock.patch.object(te, "argv_sessione", return_value=(["sh"], None)):
            code, body = self._req("POST", "/api/term/apri", {"host": "pi", "cols": 90, "rows": 25})
        self.assertEqual(code, 200)
        sid = json.loads(body)["id"]
        self.assertEqual(self._req("POST", "/api/term/scrivi", {"s": sid, "dati": "echo ok-$((1+1))\n"})[0],
                         200)
        uscita, pos = b"", 0
        for _ in range(20):
            r = json.loads(self._req("GET", f"/api/term/leggi?s={sid}&da={pos}")[1])
            uscita += base64.b64decode(r["dati"])
            pos = r["fine"]
            if b"ok-2" in uscita:
                break
        self.assertIn(b"ok-2", uscita)
        self.assertEqual(self._req("POST", "/api/term/dimensioni", {"s": sid, "cols": 40, "rows": 10})[0], 200)
        self.assertEqual(self._req("POST", "/api/term/chiudi", {"s": sid})[0], 200)
        self.assertEqual(self._req("GET", f"/api/term/leggi?s={sid}&da=0")[0], 404)
        self.assertEqual(self._req("POST", "/api/term/apri", {"host": "manca"})[0], 404)

    def test_file(self) -> None:
        cartella = Path(self.tmp.name)
        dati = bytes(range(256)) * 300
        code, body = self._req("POST", f"/api/file/carica?h=pi&p={cartella}&n=prova%20%C3%A0.bin", raw=dati)
        self.assertEqual((code, body), (200, b"{}"))
        self.assertEqual((cartella / "prova à.bin").read_bytes(), dati)
        code, body = self._req("GET", f"/api/file/scarica?h=pi&p={cartella}/prova%20%C3%A0.bin&t={TOKEN}",
                               token=None)
        self.assertEqual((code, body), (200, dati))
        code, body = self._req("GET", f"/api/file/scarica?h=pi&p={cartella}/manca&t={TOKEN}", token=None)
        self.assertEqual(code, 400)
        self.assertEqual(self._req("POST", f"/api/file/carica?h=pi&p={cartella}&n=..", raw=b"x")[0], 400)
        code, body = self._req("GET", f"/api/file/elenco?h=pi&p={cartella}")
        self.assertEqual([v["nome"] for v in json.loads(body)["voci"]], ["prova à.bin"])
        self.assertEqual(self._req("POST", "/api/file/cartella", {"h": "pi", "p": str(cartella),
                                                                  "nome": "dentro"})[0], 200)
        self.assertTrue((cartella / "dentro").is_dir())

    def test_indirizzo_per_il_qr(self) -> None:
        self.assertEqual(self.srv.indirizzo(ip="192.168.1.23"),
                         f"http://192.168.1.23:{self.porta}/?t={TOKEN}")
        self.assertTrue(self.srv.indirizzo(ip="192.168.1.23", host="barca").endswith("#barca"))


class TestAvvio(unittest.TestCase):
    def test_codice_creato_e_salvato(self) -> None:
        salvati: list[dict[str, Any]] = []
        cfg: dict[str, Any] = {"token": ""}
        token = te.codice(cfg, salvati.append)
        self.assertGreaterEqual(len(token), 24)
        self.assertEqual(salvati, [{"terminale": {"token": token}}])
        self.assertEqual(te.codice(cfg, salvati.append), token)    # poi resta quello

    def test_niente_https_niente_terminale(self) -> None:
        with mock.patch("dash.voce.contesto_tls", return_value=None):
            with self.assertRaises(RuntimeError):
                te.avvia({"porta": 0}, te.Rubrica({}), Path("out"))

    def test_config(self) -> None:
        base = _merge(copy.deepcopy(DEFAULTS), {"pages": [{"name": "T", "widget": "terminale"}]})
        validate(base, WIDGET_NAMES)
        for cattiva in ({"porta": -1}, {"porta": True}, {"token": "corto"}, {"locale": "sì"},
                        {"dispositivi": [{"indirizzo": "-x"}]}, {"dispositivi": "barca"}):
            cfg = _merge(copy.deepcopy(base), {"terminale": cattiva})
            with self.assertRaises(ConfigError, msg=str(cattiva)):
                validate(cfg, WIDGET_NAMES)


class FakeServer:
    def __init__(self) -> None:
        self.chiuso = False
        self.terminali = te.Terminali()
        self.https = True

    def indirizzo(self, ip: str | None = None, host: str = "") -> str:
        return "https://192.168.1.23:8444/?t=" + "x" * 24 + (f"#{host}" if host else "")

    def close(self) -> None:
        self.chiuso = True


class TestScheda(unittest.TestCase):
    def _widget(self, **cfg: Any) -> tuple[TerminaleWidget, td.FakeClock]:
        clock = td.FakeClock()
        base = {"porta": 0, "locale": True, "dispositivi": [
            {"nome": f"host {i}", "indirizzo": f"192.168.1.{i}"} for i in range(1, 4)], **cfg}
        w = TerminaleWidget(base, clock=clock)
        w.rubrica.nome_locale = "pidash"
        return w, clock

    def test_qr_a_tempo(self) -> None:
        w, clock = self._widget()
        w.load_demo("https://192.168.1.23:8444/?t=" + "x" * 24, {"host-1": True})
        self.assertFalse(w.qr_visibile())
        w.on_hit("host:host-2", NOW)
        self.assertTrue(w.qr_visibile())
        self.assertTrue(w.qr_url().endswith("#host-2"))
        self.assertTrue(w.qr_moduli())
        w.on_hit("host:host-2", NOW)          # secondo tocco: nasconde
        self.assertFalse(w.qr_visibile())
        w.on_hit("qr", NOW)
        self.assertEqual(w.qr_host, "")
        clock.t += QR_S + 1                   # un minuto dopo sparisce da solo
        self.assertFalse(w.qr_visibile())

    def test_server_con_la_scheda(self) -> None:
        avviati: list[FakeServer] = []

        def finto(cfg: Any, rubrica: Any, cartella: Any, salva: Any) -> FakeServer:
            avviati.append(FakeServer())
            return avviati[-1]

        w = TerminaleWidget({"porta": 8444}, avvia_server=finto)   # type: ignore[arg-type]
        with mock.patch("dash.widgets.terminale.socket.create_connection", side_effect=OSError):
            w.update(NOW)
            for _ in range(50):
                if w.stato == "acceso":
                    break
                time.sleep(0.02)
        self.assertEqual((w.stato, len(avviati)), ("acceso", 1))
        self.assertTrue(w.url.startswith("https://"))
        w.close()
        self.assertTrue(avviati[0].chiuso)
        spento = TerminaleWidget({"porta": 0}, avvia_server=finto)   # type: ignore[arg-type]
        spento.update(NOW)
        self.assertEqual((spento.stato, len(avviati)), ("spento", 1))

    def test_errore_di_avvio_sulla_scheda(self) -> None:
        def rotto(*a: Any) -> Any:
            raise OSError("porta occupata")

        w = TerminaleWidget({"porta": 8444}, avvia_server=rotto)   # type: ignore[arg-type]
        w._accendi()
        self.assertEqual((w.stato, w.errore), ("errore", "porta occupata"))

    def _app(self, **terminale: Any) -> App:
        cfg = td.make_cfg(pages=[{"name": "Terminale", "widget": "terminale"}, {"name": "+", "widget": "new"}],
                          terminale=terminale)
        return App(cfg, td.MemDisplay(480, 320), queue.Queue())

    def test_disegno_e_bottoni(self) -> None:
        for n in (0, 3, 12):     # nessun dispositivo, alcuni, troppi per una colonna
            app = self._app(dispositivi=[{"nome": f"d{i}", "indirizzo": f"10.0.0.{i}"} for i in range(n)])
            try:
                w = app.page.widget
                assert isinstance(w, TerminaleWidget)
                w.load_demo("https://192.168.1.23:8444/?t=" + "x" * 24, {"d0": True})
                app.step(NOW, 0.0, animate=False)
                img = app.render(NOW)
                self.assertEqual(img.size, (480, 320))
                ids = [h for _, h in app.renderer.hit_boxes(app)]
                self.assertEqual(ids[0], "qr")
                righe = [i for i in ids if i.startswith("host:")]
                self.assertEqual(len(righe), min(n + 1, len(righe)))
                if n == 12:      # non ci stanno: l'ultima riga porta alla pagina seguente
                    altri = [i for i in ids if i.startswith("altri:")]
                    self.assertEqual(len(altri), 1)
                    prima = righe[0]
                    w.on_hit(altri[0], NOW)
                    dopo = [h for _, h in app.renderer.hit_boxes(app) if h.startswith("host:")]
                    self.assertNotEqual(dopo[0], prima)
                    w.on_hit("host:" + dopo[0].partition(":")[2], NOW)
                    self.assertTrue(w.qr_visibile())
                    app.render(NOW)
            finally:
                app.close()

    def test_aggiunta_dalle_impostazioni_e_salvataggio(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            conf = Path(tmp) / "config.json"
            conf.write_text("{}")
            cfg = td.make_cfg()
            app = App(cfg, td.MemDisplay(480, 320), queue.Queue(), config_path=conf)
            try:
                app.add_page("terminale")
                self.assertEqual(app.page.kind, "terminale")
                w = app.page.widget
                assert isinstance(w, TerminaleWidget)
                w.rubrica.metti({"nome": "barca", "indirizzo": "192.168.1.31", "utente": "pi"})
                locale = json.loads((Path(tmp) / "config.local.json").read_text())
                self.assertEqual(locale["terminale"]["dispositivi"][0]["indirizzo"], "192.168.1.31")
                self.assertEqual(cfg["terminale"]["dispositivi"][0]["nome"], "barca")
                app.remove_page(app.page.key)
                app.add_page("terminale")           # rimessa: ritrova i dispositivi
                self.assertEqual([h.id for h in app.page.widget.host()], ["pi", "barca"])
            finally:
                app.close()


class TestPagina(unittest.TestCase):
    def test_testi_mai_come_html(self) -> None:
        """I nomi di file e dispositivi arrivano dal Pi: nella pagina solo textContent."""
        self.assertNotIn("innerHTML", te.PAGINA)
        self.assertNotIn("insertAdjacentHTML", te.PAGINA)
        self.assertIn("/static/xterm.js", te.PAGINA)

    def test_file_statici_presenti(self) -> None:
        for nome, _ in te.STATIC_FILES.values():
            self.assertTrue((te.STATIC / nome).is_file(), nome)
        self.assertTrue((te.STATIC / "LICENSE").is_file())
        self.assertTrue(te.icona().startswith(b"\x89PNG"))


if __name__ == "__main__":
    unittest.main()
