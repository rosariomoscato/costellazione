"""Accettazione della ricerca con il nucleo: le 13 domande storiche, piu' due fuori tema.

Stesse domande e stessi criteri di prove_ricerca.py (lo script con cui il second brain e' stato
accettato): per ogni domanda, almeno uno degli articoli attesi (oppure tutti, se ``tutte``)
deve comparire tra i primi tre articoli. Qui pero' si chiama il nucleo direttamente, senza server.
Uso: python tests/accettazione_ricerca.py
"""
import os
import sys
import time
from pathlib import Path

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent / "lib"))

import costellazione_core as nucleo  # noqa: E402

# (domanda, attesi: almeno uno tra i primi 3 articoli, tutte = devono esserci tutti)
PROVE = [
    ("che cosa è successo nel caso Guillou con il CLOUD Act", ["guillou"], False),
    ("che cosa pensa Agazzi delle macchine che pensano", ["agazzi"], False),
    ("chi era Joseph Weizenbaum", ["weizenbaum"], False),
    ("come funzionava ELIZA", ["eliza"], False),
    ("cosa sanno le mie note di Nello Cristianini", ["cristianini"], False),
    ("che cos'è il CLOUD Act", ["cloud"], False),
    ("che differenza c'è tra l'effetto ELIZA e il test di Turing", ["effetto-eliza", "test-di-turing"], True),
    ("chi era Alan Turing", ["alan-turing"], False),
    ("che cosa dice Forma Mentis sulla comprensione", ["forma-mentis"], False),
    ("come si legge ciò che una rete neurale ha imparato", ["interpretabilita"], False),
    ("le macchine possono provare sensazioni?", ["qualia", "faggin", "irriducibile", "coscienza"], False),
    ("perché i modelli linguistici inventano cose non vere", ["allucinazioni"], False),
    ("che cosa sono le tre leggi della robotica", ["tre-leggi"], False),
]
FUORI_TEMA = ["a che ora apre la farmacia di turno", "quanto costa un biglietto del tram a Lisbona"]


def main():
    radice = Path(os.environ.get("COSTELLAZIONE_RADICE") or Path.home() / "second-brain")
    env_file = Path(os.environ.get("HERMES_HOME") or Path.home() / "AppData" / "Local" / "hermes") / ".env"
    api = nucleo.Api(radice, env_file)
    riusciti = 0
    for domanda, attese, tutte in PROVE:
        inizio = time.time()
        r = api.cerca(domanda)
        dt = time.time() - inizio
        primi = [str(x.get("id") or "") for x in r.get("articoli", [])][:3]
        trovati = sum(1 for atteso in attese if any(atteso in p for p in primi))
        ok = (trovati == len(attese)) if tutte else (trovati >= 1)
        riusciti += ok
        print(f"{'OK ' if ok else 'NO '} {dt:4.1f}s | {domanda} | primi 3: {[p.split('/')[-1] for p in primi]} | fonti {len(r.get('fonti', []))}")
    for domanda in FUORI_TEMA:
        inizio = time.time()
        r = api.cerca(domanda)
        primi = [str(x.get("id") or "").split("/")[-1] for x in r.get("articoli", [])][:3]
        print(f"--  {time.time() - inizio:4.1f}s | {domanda} | primi 3: {primi}")
    print(f"\n{riusciti}/{len(PROVE)} domande superate")
    return 0 if riusciti == len(PROVE) else 1


if __name__ == "__main__":
    sys.exit(main())
