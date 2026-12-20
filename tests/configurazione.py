"""Prova della configurazione esplicita: il file vince sull'ambiente e sul .env, gli errori non fermano nulla.

Uso: python tests/configurazione.py
"""
import os
import sys
import tempfile
from pathlib import Path

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent / "lib"))

import costellazione_core as nucleo  # noqa: E402

esiti = []


def controllo(nome, ok):
    esiti.append(bool(ok))
    print(f"{'OK ' if ok else 'NO '} {nome}")


with tempfile.TemporaryDirectory() as cartella:
    cartella = Path(cartella)
    # 1. file ben formato: cartella, interi e testo mappati sulle variabili del nucleo
    buono = cartella / "buono.toml"
    buono.write_text('cartella = "E:/note"\nqmd_url = "http://localhost:9999/query"\npassaggi = 4\n', encoding="utf-8")
    cfg = nucleo.config.carica(buono)
    controllo("file: cartella letta", cfg.cartella == "E:/note" and cfg.sorgente == "file")
    controllo("file: nomi tradotti nelle variabili del nucleo",
              cfg.valori == {"SB_QMD_URL": "http://localhost:9999/query", "SB_CHIEDI_PASSAGGI": "4"} and not cfg.avvisi)

    # 2. file con errori: valori diventano avvisi, il resto si legge lo stesso
    rotto = cartella / "rotto.toml"
    rotto.write_text('passaggi = "sei"\nmai_vista = 1\nqmd_url = "http://x/query"\n', encoding="utf-8")
    cfg = nucleo.config.carica(rotto)
    controllo("file con errori: il valore non intero viene segnalato e il resto letto",
              len(cfg.avvisi) == 2 and cfg.valori == {"SB_QMD_URL": "http://x/query"})
    cfg = nucleo.config.carica(cartella / "assente.toml")
    controllo("file assente: predefiniti, nessun avviso", cfg.sorgente == "predefiniti" and not cfg.avvisi and not cfg.valori)

    # 3. i valori espliciti vincono sull'ambiente, e senza valori nulla cambia
    env = cartella / ".env"
    env.write_text("SB_QMD_URL=http://dal-file-env/query\nSB_CHIEDI_MAX_TOKEN=777\n", encoding="utf-8")
    os.environ.pop("SB_QMD_URL", None)
    api = nucleo.Api(cartella, env, configurazione={"SB_QMD_URL": "http://esplicito/query", "SB_CHIEDI_PASSAGGI": 4})
    controllo("esplicito vince sul .env", api.opzione("SB_QMD_URL") == "http://esplicito/query")
    controllo("esplicito intero accettato", api.opzione("SB_CHIEDI_PASSAGGI") == "4")
    controllo("ciò che non è esplicito viene dal .env", api.opzione("SB_CHIEDI_MAX_TOKEN") == "777")
    api_storica = nucleo.Api(cartella, env)
    controllo("senza configurazione esplicita: comportamento storico", api_storica.opzione("SB_QMD_URL") == "http://dal-file-env/query")
    os.environ["SB_QMD_URL"] = "http://dall-ambiente/query"
    try:
        controllo("l'ambiente vince sul .env (come prima)", api_storica.opzione("SB_QMD_URL") == "http://dall-ambiente/query")
        controllo("l'esplicito vince anche sull'ambiente", api.opzione("SB_QMD_URL") == "http://esplicito/query")
    finally:
        del os.environ["SB_QMD_URL"]

riusciti = sum(esiti)
print(f"\n{riusciti}/{len(esiti)} controlli della configurazione superati")
sys.exit(0 if riusciti == len(esiti) else 1)
