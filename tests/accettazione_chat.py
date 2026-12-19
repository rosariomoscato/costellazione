"""Accettazione della chat con il nucleo: citazioni sempre valide, fuori tema riconosciuto.

Tre parti:
- A, deterministica (client finto): il percorso costruttore -> QMD -> passaggi -> chat funziona senza rete.
- B, gateway gratuito (chiave nel .env, comportamento storico del servizio): 3 domande dentro tema con
  citazioni [n] valide e contenuto atteso, 2 fuori tema senza citazioni.
- C (--hermes, con il Python di Hermes): una sola domanda col modello configurato in Hermes, per non
  consumare la quota. **Nota**: da uno script avviato a mano il motore ausiliario di Hermes puo' non trovare
  il suo ambiente (fa partire un aiutante che cerca le librerie nell'ambiente di avvio del gateway); la
  prova vera del modello di Hermes si fa dentro l'host del plugin (rotta /chiedi della scheda).
Uso: python tests/accettazione_chat.py [--hermes]
"""
import os
import re
import sys
import time
from pathlib import Path

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent / "lib"))   # solo lib/: la radice ha tools.py, che oscurerebbe il pacchetto tools di Hermes

import costellazione_core as nucleo  # noqa: E402
from costellazione_core.clienti import ClienteFinto  # noqa: E402

DENTRO = [
    ("che differenza c'è tra l'effetto ELIZA e il test di Turing", ["eliza", "turing"]),
    ("che cosa è successo nel caso Guillou con il CLOUD Act", ["guillou", "cloud"]),
    ("che cosa dice Forma Mentis sulla comprensione", ["forma", "mentis", "comprension"]),
]
FUORI = ["a che ora apre la farmacia di turno", "quanto costa un biglietto del tram a Lisbona"]
CITAZIONE = re.compile(r"\[(\d+)\]")


def chiedi(api, domanda):
    prepara = api.prepara_chat(domanda)
    pezzi, fine = [], None
    for tipo, dato in api.flusso_chat(api.messaggi_chat(domanda, prepara["passaggi"]),
                                      int(api.opzione("SB_CHIEDI_MAX_TOKEN") or 900)):
        if tipo == "pezzo":
            pezzi.append(dato)
        else:
            fine = dato
    return prepara, "".join(pezzi), fine


def valuta(api, domanda):
    prepara, testo, fine = chiedi(api, domanda)
    cit = [int(n) for n in CITAZIONE.findall(testo)]
    valide = bool(cit) and all(1 <= n <= len(prepara["passaggi"]) for n in cit)
    return prepara, testo, fine, cit, valide


def main():
    radice = Path(os.environ.get("COSTELLAZIONE_RADICE") or Path.home() / "second-brain")
    env_file = Path(os.environ.get("HERMES_HOME") or Path.home() / "AppData" / "Local" / "hermes") / ".env"
    api = nucleo.Api(radice, env_file)
    esiti = []

    if "--hermes" in sys.argv:
        # Il motore di Hermes sta nella sua cartella del codice e vuole essere trovato PRIMA di eventuali
        # copie installate altrove: la si mette in testa qui (la radice del repository non entra mai in
        # percorso, e lib/ resta raggiungibile piu' in la'). Niente PYTHONPATH: l'ambiente Python di
        # Hermes lo usa per trovare le proprie librerie.
        sys.path.insert(0, os.environ.get("HERMES_AGENT_DIR") or str(Path(os.environ.get("HERMES_HOME") or Path.home() / ".hermes") / "hermes-agent"))
        from costellazione_core.clienti import ClienteHermes

        api.cliente = ClienteHermes()
        inizio = time.time()
        prepara, testo, fine, cit, valide = valuta(api, DENTRO[0][0])
        ok = valide and len(prepara["passaggi"]) >= 1
        esiti.append(ok)
        print(f"{'OK ' if ok else 'NO '} {time.time() - inizio:5.1f}s | modello di Hermes: {(fine or {}).get('modello')} | "
              f"passaggi {len(prepara['passaggi'])} | citazioni {cit}")
        print("   ", testo[:300].replace("\n", " "))
    else:
        # A: client finto, nessuna rete per il modello (QMD invece e' vero)
        api.cliente = ClienteFinto()
        prepara, testo, fine, cit, valide = valuta(api, DENTRO[0][0])
        ok = valide and len(prepara["passaggi"]) >= 1 and api.cliente.chiamate[0]["json_mode"]
        esiti.append(ok)
        print(f"{'OK ' if ok else 'NO '} A  client finto: passaggi {len(prepara['passaggi'])}, citazioni {cit}, "
              f"chiamate {[(c['json_mode'], c['max_tokens']) for c in api.cliente.chiamate]}")
        # B: gateway (comportamento storico)
        api.cliente = None
        for domanda, parole in DENTRO:
            inizio = time.time()
            prepara, testo, fine, cit, valide = valuta(api, domanda)
            contenuto = any(p in testo.lower() for p in parole)
            ok = valide and contenuto and len(prepara["passaggi"]) >= 1
            esiti.append(ok)
            print(f"{'OK ' if ok else 'NO '} B  {time.time() - inizio:5.1f}s | {(fine or {}).get('modello')} | "
                  f"passaggi {len(prepara['passaggi'])} | citazioni {cit} | contenuto {contenuto} | {domanda[:50]}")
        for domanda in FUORI:
            inizio = time.time()
            prepara, testo, fine, cit, valide = valuta(api, domanda)
            ok = not cit
            esiti.append(ok)
            print(f"{'OK ' if ok else 'NO '} B  {time.time() - inizio:5.1f}s | fuori tema senza citazioni | {domanda[:50]}")
            print("     ", testo[:160].replace("\n", " "))

    riusciti = sum(1 for x in esiti if x)
    print(f"\n{riusciti}/{len(esiti)} controlli della chat superati")
    return 0 if riusciti == len(esiti) else 1


if __name__ == "__main__":
    sys.exit(main())
