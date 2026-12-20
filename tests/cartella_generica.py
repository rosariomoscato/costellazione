"""Il nucleo su una cartella qualsiasi di note Markdown (il prodotto), non solo sulla struttura di Ros.

Uso: python tests/cartella_generica.py   (nessuna rete: QMD e modelli sono sostituiti)
"""
import json
import os
import sys
import tempfile
from pathlib import Path

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent / "lib"))

import costellazione_core as nucleo  # noqa: E402
from costellazione_core import api as modulo_api  # noqa: E402

esiti = []


def controllo(nome, ok, dettaglio=""):
    esiti.append(bool(ok))
    print(f"{'OK ' if ok else 'NO '} {nome} {dettaglio}")


with tempfile.TemporaryDirectory() as cartella:
    radice = Path(cartella)
    (radice / "appunti").mkdir()
    (radice / "progetti" / "cliente").mkdir(parents=True)
    (radice / "tools").mkdir()
    (radice / ".nascosta").mkdir()
    (radice / "appunti" / "uno.md").write_text("---\ntags: [a]\n---\n\n# Primo titolo\n\ntesto\n", encoding="utf-8")
    (radice / "progetti" / "cliente" / "due.md").write_text("senza titolo\n", encoding="utf-8")
    (radice / "LOG.md").write_text("# LOG\n", encoding="utf-8")
    (radice / "tools" / "x.md").write_text("# interno\n", encoding="utf-8")
    (radice / ".nascosta" / "y.md").write_text("# nascosta\n", encoding="utf-8")
    env = radice / ".env"
    env.write_text("", encoding="utf-8")
    for k in list(os.environ):
        if k.startswith("SB_"):
            del os.environ[k]

    api = nucleo.Api(radice, env)
    titoli = api.titoli()
    controllo("titoli: cartella generica, gruppi e titoli", "appunti: Primo titolo" in titoli and "progetti: due" in titoli, f"| {titoli!r}")
    controllo("titoli: file interni e nascosti esclusi", "interno" not in titoli and "nascosta" not in titoli and "LOG" not in titoli)

    articoli, fonti = nucleo.Api.classifica([
        {"file": "appunti/uno.md", "title": "Primo titolo", "snippet": "s", "line": 5},
        {"file": "progetti/cliente/due.md", "title": "due", "snippet": "s", "line": 1},
        {"file": "wiki/gruppo/art.md", "title": "art", "snippet": "s", "line": 1},
        {"file": "qmd://wiki/gruppo/art2.md", "title": "art2", "snippet": "s", "line": 1},
        {"file": "raw/doc.pdf", "title": "doc", "snippet": "s", "line": 1},
    ])
    ids = [a["id"] for a in articoli]
    controllo("classifica: le cartelle generiche diventano articoli con id e gruppo",
              ids == ["appunti/uno", "progetti/cliente/due", "gruppo/art", "gruppo/art2"] and articoli[0]["wiki"] == "appunti",
              f"| {ids}")
    controllo("classifica: la struttura di Ros resta identica (wiki/<gruppo>/<articolo>)", articoli[2]["id"] == "gruppo/art" and articoli[2]["wiki"] == "gruppo")
    controllo("classifica: i non-Markdown scartati", not fonti)

    # la collezione passata a QMD: predefinita "wiki", configurabile
    cattura = {}

    def finto_http(url, corpo=None, intestazioni=None, timeout=30):
        cattura["corpo"] = corpo
        return {"results": []}

    vero_http = modulo_api._http
    modulo_api._http = finto_http
    try:
        api.qmd({"lex": "primo titolo", "vec": "primo titolo"})
        controllo("QMD: collezione predefinita wiki", cattura["corpo"]["collections"] == ["wiki"], f"| {cattura['corpo']['collections']}")
        api2 = nucleo.Api(radice, env, configurazione={"SB_QMD_COLLEZIONE": "note,miei"})
        api2.qmd({"lex": "primo titolo", "vec": "primo titolo"})
        controllo("QMD: collezione configurata", cattura["corpo"]["collections"] == ["note", "miei"], f"| {cattura['corpo']['collections']}")
    finally:
        modulo_api._http = vero_http

riusciti = sum(esiti)
print(f"\n{riusciti}/{len(esiti)} controlli della cartella generica superati")
sys.exit(0 if riusciti == len(esiti) else 1)
