"""Spia al riavvio: nessun accesso al profilo, a QMD o alla rete."""
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "lib"), str(ROOT / "dashboard")]
import plugin_api as p
from costellazione_core import avvio

STATUS = """QMD Status
Index: demo.sqlite

Documents
  Total:    3 files indexed
  Vectors:  7 embedded
  Updated:  2h ago

Collections
  demo (qmd://demo/)
    Pattern:  **/*.md
    Files:    3 (updated 2h ago)

Examples
"""


class Spia(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(p, "_casa", return_value=ROOT))
        self.enterContext(patch.dict("os.environ", {"USERPROFILE": str(ROOT), "HOME": str(ROOT)}, clear=True))
        import sqlite3
        from tempfile import TemporaryDirectory
        from contextlib import closing

        self.db = Path(self.enterContext(TemporaryDirectory(dir=ROOT))) / "demo.sqlite"
        self.conn = self.enterContext(closing(sqlite3.connect(self.db)))
        self.conn.executescript("""
            CREATE TABLE store_collections(name TEXT, path TEXT);
            CREATE TABLE documents(collection TEXT, hash TEXT, active INTEGER);
            CREATE TABLE content_vectors(hash TEXT, seq INTEGER, total_chunks INTEGER);
            INSERT INTO documents VALUES ('demo','a',1), ('demo','b',1), ('demo','c',1);
            INSERT INTO content_vectors VALUES ('a',0,1), ('b',0,1), ('c',0,1);
        """)
        self.conn.execute("INSERT INTO store_collections VALUES ('demo', ?)", (str(ROOT),))
        self.conn.commit()
        self.api = avvio.crea_api(False, casa=ROOT)
        self.api.radice = ROOT
        self.api.configurazione.sorgente = "file"
        self.api.configurazione.cartella = str(ROOT)
        self.valori = {"SB_QMD_COLLEZIONE": "demo", "SB_QMD_AMBIENTE": f"INDEX_PATH={self.db}"}
        self.api.opzione = self.valori.get
        self.enterContext(patch.object(p, "_NUCLEO_API", self.api))
        self.enterContext(patch.dict(p._INDICE, stato="ferma", vettori=None))
        qmd = dict(ok=True, comando=["qmd-finto"], locale=False)
        self.trova = self.enterContext(patch.object(avvio, "trova_qmd", return_value=qmd))
        self.cli = self.enterContext(patch.object(subprocess, "run"))
        self.status = STATUS.replace("demo.sqlite", str(self.db))
        self.cli.return_value = subprocess.CompletedProcess([], 0, self.status, "")

    def test_pronta_senza_lavoro(self):
        r = p.stato_indice()
        self.assertEqual((r["stato"], r["vettori"]), ("ferma", False))  # non simulare un lavoro concluso
        self.assertEqual(p._INDICE["stato"], "ferma")
        self.assertEqual(self.cli.call_args.args[0], ["qmd-finto", "status"])
        self.assertEqual(self.cli.call_args.kwargs["env"]["INDEX_PATH"], str(self.db))
        self.assertTrue(0 < self.cli.call_args.kwargs["timeout"] < 15)

    def test_pending(self):
        self.cli.return_value.stdout = self.status.replace("  Updated:", "  Pending:  2 need embedding (run 'qmd embed')\n  Updated:")
        self.assertIs(p.stato_indice()["vettori"], True)

    def test_incerti(self):
        for testo in (self.status.replace("demo (qmd://demo/)", "alt (qmd://alt/)"), self.status.replace("Files:    3", "Files:    0"),
                      self.status.replace("7 embedded", "0 embedded"), self.status.split("Collections")[0],
                      self.status.replace("Updated:", "Pending: ?"), self.status.replace("Total:", "???")):
            with self.subTest(testo=testo):
                self.enterContext(patch.dict(p._SPIA, chiave=None))
                self.cli.return_value.stdout = testo
                self.assertIsNone(p.stato_indice()["vettori"])

    def test_manca_seconda(self):
        self.valori["SB_QMD_COLLEZIONE"] = "demo,altra"
        self.assertIsNone(p.stato_indice()["vettori"])

    def test_cache(self):
        with patch.object(p.time, "monotonic", return_value=100) as ora:
            self.assertIs(p.stato_indice()["vettori"], False)
            self.assertIs(p.stato_indice()["vettori"], False)
            self.assertEqual(self.cli.call_count, 1)
            ora.return_value = 200
            self.cli.side_effect = subprocess.TimeoutExpired("qmd", 6)
            for _ in range(2):
                self.assertIsNone(p.stato_indice()["vettori"])
            self.assertEqual(self.cli.call_count, 2)
            self.valori["SB_QMD_COLLEZIONE"] = "autre"
            p.stato_indice()
            self.assertEqual(self.cli.call_count, 3)

    def test_priorita(self):
        for stato in ("in_corso", "errore", "pronta"):
            p._INDICE.update(stato=stato)
            self.assertEqual(p.stato_indice()["stato"], stato)
        self.trova.assert_not_called()
        p._INDICE.update(stato="ferma")

        def durante(*a, **kw):
            with p._INDICE_SERRATURA:
                p._INDICE.update(stato="errore", errore="lavoro")
            return self.cli.return_value

        self.cli.side_effect = durante
        self.assertEqual(p.stato_indice()["errore"], "lavoro")

    def test_non_configurata(self):
        self.api.configurazione.sorgente = "default"
        self.assertIsNone(p.stato_indice()["vettori"])
        self.trova.assert_not_called()

    def test_cli_fallito(self):
        self.cli.return_value.returncode = 1
        self.assertIsNone(p.stato_indice()["vettori"])

    def test_cartella_diversa(self):
        self.conn.execute("UPDATE store_collections SET path = ?", (str(ROOT.parent),))
        self.conn.commit()
        self.assertIsNone(p.stato_indice()["vettori"])

    def test_vettori_mancanti_nella_raccolta_con_altre_raccolte(self):
        self.conn.execute("UPDATE content_vectors SET total_chunks = 2 WHERE hash = 'a'")
        self.conn.commit()
        self.cli.return_value.stdout = self.status.replace("3 files", "5 files").replace("  Updated:", "  Pending:  1 need embedding\n  Updated:")
        self.assertIs(p.stato_indice()["vettori"], True)

    def test_sequenze(self):
        for righe, mancanti in [([(0, 2), (1, 2)], False), ([(0, 2), (2, 2)], True),
                                ([(0, 2), (0, 2)], True), ([(0, 1), (1, 2)], True),
                                ([(0, None), (1, 2)], True), ([(0, 3), (0.5, 3), (2, 3)], True)]:
            with self.subTest(righe=righe):
                self.conn.execute("DELETE FROM content_vectors WHERE hash='a'")
                self.conn.executemany("INSERT INTO content_vectors VALUES ('a',?,?)", righe)
                self.conn.commit()
                self.assertIs(p._verifica_raccolte(self.db, ROOT, {'demo': 3}), mancanti)

    def test_percorso_implicito_vincolato(self):
        cache = self.db.parent / 'cache'
        indice = cache / 'qmd' / 'index.sqlite'
        indice.parent.mkdir(parents=True)
        indice.touch()
        self.valori['SB_QMD_AMBIENTE'] = f'XDG_CACHE_HOME={cache}'
        self.cli.return_value.returncode = 1
        p.stato_indice()
        self.assertEqual(self.cli.call_args.kwargs['env'].get('INDEX_PATH'), str(indice))

    def test_ambiente_non_disponibile(self):
        with patch.object(avvio, 'ambiente_qmd', side_effect=ValueError('configurazione non valida')):
            self.assertIsNone(p.stato_indice()['vettori'])
        self.cli.assert_not_called()

    def test_indice_assente(self):
        self.valori["SB_QMD_AMBIENTE"] += ".assente"
        self.assertIsNone(p.stato_indice()["vettori"])
        self.trova.assert_not_called()

    def test_cli_altro_indice(self):
        self.cli.return_value.stdout = self.status.replace("demo.sqlite", "altro.sqlite")
        self.assertIsNone(p.stato_indice()["vettori"])

    def test_cache_non_maschera_modifiche(self):
        self.assertIs(p.stato_indice()["vettori"], False)
        self.conn.execute("DELETE FROM content_vectors")
        self.conn.commit()
        self.assertIs(p.stato_indice()["vettori"], True)

    def test_pending_globale_ambiguo(self):
        self.cli.return_value.stdout = self.status.replace("3 files", "5 files").replace(
            "  Updated:", "  Pending:  1 need embedding\n  Updated:")
        self.assertIsNone(p.stato_indice()["vettori"])


if __name__ == "__main__":
    unittest.main()