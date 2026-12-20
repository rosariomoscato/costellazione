"""Parita' deterministica: il nucleo deve dare le stesse risposte dell'originale, sullo stesso input.

Confronta costellazione_core (il nucleo estratto) con serve_static.py (il servizio in esercizio),
senza modelli generativi: stesse funzioni, stesso input, output identici. L'originale viene
importato in sola lettura dal second brain. Uso: python tests/parita_deterministica.py
"""
import importlib.util
import os
import sys
from pathlib import Path

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent / "lib"))

import costellazione_core as nucleo  # noqa: E402

RADICE = Path.home() / "second-brain"
ORIGINALE = RADICE / "tools" / "serve_static.py"
ENV_FILE = Path(os.environ.get("HERMES_HOME") or Path.home() / "AppData" / "Local" / "hermes") / ".env"

spec = importlib.util.spec_from_file_location("serve_static_originale", ORIGINALE)
if spec is None or spec.loader is None:
    sys.exit(f"impossibile caricare {ORIGINALE}")
originale = importlib.util.module_from_spec(spec)
spec.loader.exec_module(originale)

a = originale.Api(RADICE, ENV_FILE)
b = nucleo.Api(RADICE, ENV_FILE)

SOTTOQUERY = [
    {"lex": "CLOUD Act Guillou", "vec": "il caso Guillou e il CLOUD Act", "hyde": "", "vicini": ""},
    {"lex": "effetto ELIZA test di Turing", "vec": "differenza tra l'effetto ELIZA e il test di Turing", "hyde": "", "vicini": ""},
    {"lex": "", "vec": "le sensazioni delle macchine e i qualia", "hyde": "", "vicini": ""},
]


def main():
    esiti = []

    def prova(nome, x, y):
        ok = x == y
        esiti.append((nome, ok))
        print(("OK   " if ok else "NO   ") + nome)

    # Il nucleo puo' aggiungere chiavi (per esempio SB_QMD_COLLEZIONE): i valori dell'originale devono restare identici.
    aggiunte = sorted(set(nucleo.PREDEFINITI) - set(originale.PREDEFINITI))
    prova("configurazione predefinita identica (valori dell'originale)", dict(originale.PREDEFINITI),
          {k: nucleo.PREDEFINITI[k] for k in originale.PREDEFINITI})
    print(f"     chiavi aggiunte dal nucleo rispetto all'originale: {aggiunte}")
    prova("istruzioni del costruttore identiche", (originale.ISTRUZIONI, originale.ISTRUZIONI_SENZA_HYDE),
          (nucleo.ISTRUZIONI, nucleo.ISTRUZIONI_SENZA_HYDE))
    prova("istruzioni della chat identiche", originale.ISTRUZIONI_CHAT, nucleo.ISTRUZIONI_CHAT)
    prova("titoli della wiki identici", a.titoli(), b.titoli())
    for esempio in ("12: @@ Fonti\n13: del testo con **grassetto** [link](x)", "  3: @@ Titolo\n4: corpo", "tags: a, b"):
        prova(f"pulizia dello snippet: {esempio[:24]!r}", originale.pulisci_snippet(esempio), nucleo.pulisci_snippet(esempio))

    for i, sq in enumerate(SOTTOQUERY, 1):
        r_a, _ = a.qmd(sq)
        r_b, _ = b.qmd(sq)
        firme = lambda rs: [(x.get("file"), x.get("line")) for x in rs]  # noqa: E731
        prova(f"QMD {i}: stessi risultati ({len(r_a)})", firme(r_a), firme(r_b))
        prova(f"QMD {i}: stessa classificazione", a.classifica(r_a), b.classifica(r_b))
        articoli, fonti = a.classifica(r_a)
        prova(f"QMD {i}: stessi passaggi letti dal disco", a.passaggi(articoli, fonti), b.passaggi(articoli, fonti))

    def senza_tempi(d):
        d = dict(d)
        d.pop("tempo_qmd", None)          # il tempo di risposta cambia a ogni chiamata
        return d

    prova("stesso stato (senza contatori, eventi e tempi)",
         senza_tempi({k: v for k, v in a.stato().items() if k not in ("contatori", "ultimi_eventi")}),
         senza_tempi({k: v for k, v in b.stato().items() if k not in ("contatori", "ultimi_eventi")}))

    riusciti = sum(1 for _, ok in esiti if ok)
    print(f"\n{riusciti}/{len(esiti)} controlli di parita' superati")
    return 0 if riusciti == len(esiti) else 1


if __name__ == "__main__":
    sys.exit(main())
