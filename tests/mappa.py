"""La costellazione del nucleo: nodi, legami espliciti e semantici, firma stabile.

Uso: python tests/mappa.py [cartella]   (serve QMD per i legami semantici; senza, solo gli espliciti con --solo-espliciti)
"""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent / "lib"))
os.environ.setdefault("HERMES_HOME", str(Path.home() / "AppData" / "Local" / "hermes"))

import costellazione_core as nucleo  # noqa: E402
from costellazione_core import mappa  # noqa: E402

esiti = []


def controllo(nome, ok, dettaglio=""):
    esiti.append(bool(ok))
    print(f"{'OK ' if ok else 'NO '} {nome} {dettaglio}")


# 1. cartella sintetica, senza rete: nodi e legami espliciti
with tempfile.TemporaryDirectory() as cartella:
    radice = Path(cartella)
    (radice / "a").mkdir()
    (radice / "a" / "uno.md").write_text("# Uno\n\nvedi [[due]] e [tre](tre.md)\n", encoding="utf-8")
    (radice / "a" / "due.md").write_text("# Due\n\n[[uno]]\n", encoding="utf-8")
    (radice / "tre.md").write_text("# Tre\n\n", encoding="utf-8")
    (radice / "quattro.md").write_text("nessun titolo\n", encoding="utf-8")
    note = mappa.elenco_note(radice)
    controllo("nodi: quattro note, titoli e gruppi", {n["id"]: (n["titolo"], n["gruppo"]) for n in note} == {"a/due": ("Due", "a"), "a/uno": ("Uno", "a"), "quattro": ("quattro", "note"), "tre": ("Tre", "note")}, f"| {[(n['id'], n['titolo'], n['gruppo']) for n in note]}")
    archi = mappa.legami_espliciti(radice, note)
    controllo("legami espliciti: wikilink e link Markdown, senza doppioni", archi == {("a/due", "a/uno"), ("a/uno", "tre")}, f"| {sorted(archi)}")
    f1 = mappa.firma_cartella(radice, note)
    controllo("firma: stabile a parita' di file", f1 == mappa.firma_cartella(radice, note))
    (radice / "tre.md").write_text("# Tre\n\nmodificato\n", encoding="utf-8")
    controllo("firma: cambia se una nota cambia", f1 != mappa.firma_cartella(radice, mappa.elenco_note(radice)))

# 2. cartella vera (quelle di Ros, o quella data), con QMD per i legami semantici
argomenti = [a for a in sys.argv[1:] if not a.startswith("--")]
radice = Path(argomenti[0]) if argomenti else Path.home() / "second-brain"
api = nucleo.Api(radice, Path(os.environ["HERMES_HOME"]) / ".env")
solo_espliciti = "--solo-espliciti" in sys.argv
inizio = time.time()
if solo_espliciti:
    note = mappa.elenco_note(radice)
    archi = mappa.legami_espliciti(radice, note)
    grado = {n["id"]: 0 for n in note}
    for a, b in archi:
        grado[a] += 1
        grado[b] += 1
    dati = {"nodi": [{**n, "grado": grado[n["id"]]} for n in note], "archi": sorted(list(a) for a in archi),
            "espliciti": len(archi), "semantici": 0}
else:
    progresso = [0]

    def avvisa(fatto, totale):
        if fatto % 25 == 0 or fatto == totale:
            print(f"     {fatto}/{totale} note...")

    dati = mappa.costellazione(api, radice, progresso=avvisa)
nodi, archi = dati["nodi"], dati["archi"]
ids = {n["id"] for n in nodi}
controllo("cartella vera: ogni arco unisce due nodi esistenti", archi and all(a in ids and b in ids and a != b for a, b in archi), f"| nodi {len(nodi)} | archi {len(archi)} | espliciti {dati['espliciti']} | semantici {dati['semantici']} | {round(time.time() - inizio, 1)} s")
gradi = {n["id"]: n["grado"] for n in nodi}
controllo("cartella vera: i gradi contano gli archi", all(gradi[a] >= 1 and gradi[b] >= 1 for a, b in archi) and sum(gradi.values()) == 2 * len(archi))
top = sorted(nodi, key=lambda n: -n["grado"])[:5]
print("     piu' collegate:", [(n["titolo"][:28], n["grado"]) for n in top])
if not solo_espliciti:
    # Output locale per guardare la mappa: contiene i titoli delle note personali, quindi resta fuori dal
    # repository (in .gitignore): un `git add -A` non deve mai pubblicarlo.
    out = QUI.parent / "cache" / "costellazione-prova.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(dati, ensure_ascii=False), encoding="utf-8")
    print(f"     mappa scritta in {out.name} ({out.stat().st_size // 1024} KB)")
riusciti = sum(esiti)
print(f"\n{riusciti}/{len(esiti)} controlli della mappa superati")
sys.exit(0 if riusciti == len(esiti) else 1)
