"""Prova degli strumenti del plugin (quelli che l'agente chiama): stato, cerca, chiedi.

Dal terminale il motore ausiliario di Hermes non parte, quindi qui il nucleo usa il comportamento storico
(gateway del .env, ``cliente = None``): si prova cosi' la logica degli strumenti, non il modello di Hermes.
Uso: python tests/strumenti.py
"""
import importlib.util
import json
import os
import sys
from pathlib import Path

QUI = Path(__file__).resolve().parent
os.environ.setdefault("HERMES_HOME", str(Path.home() / "AppData" / "Local" / "hermes"))

spec = importlib.util.spec_from_file_location("costellazione_tools", QUI.parent / "tools.py")
strumenti = importlib.util.module_from_spec(spec)
spec.loader.exec_module(strumenti)

esiti = []


def controllo(nome, ok, dettaglio=""):
    esiti.append(bool(ok))
    print(f"{'OK ' if ok else 'NO '} {nome} {dettaglio}")


# stato: JSON, pronta, note e motore
s = json.loads(strumenti.stato())
controllo("stato: ok e pronta", s.get("ok") and s.get("pronta"), f"| note {s.get('note')} | motore {s.get('motore', {}).get('ok')} v{s.get('motore', {}).get('versione')} | cartella {s.get('configurazione', {}).get('cartella')}")
controllo("stato: configurazione", s.get("configurazione", {}).get("sorgente") in ("file", "ambiente", "predefiniti"))

# il nucleo senza il modello di Hermes: gateway del .env (comportamento storico)
api = strumenti._api()
api.cliente = None

# cerca: contratto dei plugin (dizionario in prima posizione), argomenti mancanti e domanda vera
r = json.loads(strumenti.cerca({}))
controllo("cerca: senza domanda risponde ok=false", r.get("ok") is False and "domanda" in r.get("errore", ""))
r = json.loads(strumenti.cerca({"domanda": "che differenza c'è tra l'effetto ELIZA e il test di Turing", "limite": 3}))
titoli = [a.get("titolo", "") for a in r.get("articoli", [])]
controllo("cerca (handler(args)): al massimo 3 articoli, giusti in testa", r.get("ok") and len(titoli) <= 3 and any("eliza" in t.lower() for t in titoli[:3]), f"| {titoli[:3]} | {r.get('tempo')} s")
r = json.loads(strumenti.cerca(domanda="effetto ELIZA", limite=2))
controllo("cerca (parole chiave): accettato anche dal codice", r.get("ok") and len(r.get("articoli", [])) <= 2)

# chiedi: risposta con citazioni e fonti
r = json.loads(strumenti.chiedi({"domanda": "che cosa dice Forma Mentis sulla comprensione"}))
import re
cit = sorted(set(int(n) for n in re.findall(r"\[(\d+)\]", r.get("risposta") or "")))
controllo("chiedi: risposta, fonti e citazioni valide", r.get("ok") and r.get("fonti") and cit and all(1 <= n <= len(r["fonti"]) for n in cit),
          f"| modello {r.get('modello')} | fonti {len(r.get('fonti', []))} | citazioni {cit} | recupero {r.get('tempo_recupero')} s")

riusciti = sum(esiti)
print(f"\n{riusciti}/{len(esiti)} controlli degli strumenti superati")
sys.exit(0 if riusciti == len(esiti) else 1)
