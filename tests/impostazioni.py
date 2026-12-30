"""Installazione guidata: Node, QMD, scrittura del file di configurazione, cartella valida, comandi, indicizzazione.

Uso: python tests/impostazioni.py   (nessuna rete; l'indicizzazione usa un comando finto)
"""
import os
import sys
import tempfile
from pathlib import Path

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent / "lib"))
os.environ.setdefault("HERMES_HOME", str(Path.home() / "AppData" / "Local" / "hermes"))

import costellazione_core as nucleo  # noqa: E402
from costellazione_core import avvio, config  # noqa: E402

esiti = []


def controllo(nome, ok, dettaglio=""):
    esiti.append(bool(ok))
    print(f"{'OK ' if ok else 'NO '} {nome} {dettaglio}")


# 1. Node e QMD su questa macchina
nodo = avvio.node_info()
controllo("Node 22+ trovato", nodo["ok"] and bool(nodo["versione"]), f"| {nodo['versione']} | {nodo['percorso'][-40:]}")
qmd = avvio.trova_qmd()
controllo("QMD trovato (PATH o installazione locale)", qmd["ok"], f"| origine: {'PATH' if qmd.get('origine') == 'PATH' else 'locale'}")
versione = avvio.versione_qmd(qmd) if qmd["ok"] else None
controllo("versione di QMD letta", bool(versione), f"| {versione}")

# 2. il file di configurazione: conserva chiavi e commenti, sostituisce, aggiunge
with tempfile.TemporaryDirectory() as cartella:
    file = Path(cartella) / "costellazione.toml"
    file.write_text('# mio commento\npassaggi = 4\ncartella = "C:/vecchia"\n', encoding="utf-8")
    config.scrivi({"cartella": "C:/nuova", "max_token": 700}, percorso=file)
    testo = file.read_text(encoding="utf-8")
    controllo("file: commenti e altre chiavi conservati, valori sostituiti e aggiunti",
              "# mio commento" in testo and "passaggi = 4" in testo and 'cartella = "C:/nuova"' in testo and "max_token = 700" in testo and "vecchia" not in testo,
              f"| {testo.splitlines()}")
    letto = config.carica(file)
    controllo("file: il nucleo lo rilegge", letto.cartella == "C:/nuova" and letto.valori.get("SB_CHIEDI_MAX_TOKEN") == "700")

    # 3. cartella valida
    (Path(cartella) / "note").mkdir()
    (Path(cartella) / "note" / "a.md").write_text("# A\n", encoding="utf-8")
    (Path(cartella) / "vuota").mkdir()
    valida, dettaglio = avvio.cartella_valida(str(Path(cartella) / "note"))
    controllo("cartella valida con Markdown", valida and dettaglio.endswith("note"))
    controllo("cartella senza Markdown rifiutata", avvio.cartella_valida(str(Path(cartella) / "vuota"))[0] is False)
    controllo("cartella inesistente rifiutata", avvio.cartella_valida("Z:/non/esiste")[0] is False)
    controllo("percorso relativo rifiutato", avvio.cartella_valida("note")[0] is False)

# 4. i comandi: solo quelli che servono
tutti = avvio.comandi_guida("C:/note", "note", qmd_ok=False, server_ok=False, node_ok=False)
nessuno = avvio.comandi_guida("C:/note", "note", qmd_ok=True, server_ok=True, node_ok=True)
controllo("comandi: con tutto a posto resta solo l'indicizzazione", len(nessuno) == 1 and "qmd update" in nessuno[0]["comando"])
controllo("comandi: a vuoto tutte le passo, nell'ordine", [c["titolo"][0] for c in tutti] == ["1", "2", "3", "4", "5"] and "collection add" in tutti[2]["comando"], f"| {[c['titolo'][:2] for c in tutti]}")

for sistema in ("windows", "linux", "darwin"):
    primo = avvio.comandi_guida("/note", "note", False, False, False, sistema)[0]
    controllo(f"Node su {sistema}: fonte ufficiale e sola verifica della versione",
              "https://nodejs.org/en/download" in primo["titolo"] and primo["comando"] == "node --version")

# 5. ambiente e indicizzazione (comando finto: due righe, la seconda chiede embed)
api = nucleo.Api(Path.home() / "second-brain", Path(os.environ["HERMES_HOME"]) / ".env")
env = avvio.ambiente_qmd(api)
controllo("ambiente QMD: su Windows il modello in CPU", (env.get("QMD_FORCE_CPU") == "1") if os.name == "nt" else True)
finto = {"ok": True, "comando": [sys.executable, "-c", "import sys; print('All collections updated.'); print(\"Run 'qmd embed' to update embeddings\")"]}
viste = []
esito = avvio.aggiorna_indice(finto, env, riga=viste.append)
controllo("indicizzazione: update poi embed, righe riportate (piu' l'avviso, la spiegazione degli hash e il tempo)", esito["ok"] and len(esito["righe"]) == 4 and len(viste) == 7 and any("vettori calcolati in" in v for v in viste) and esito["secondi"].get("embed") is not None, f"| codice {esito['codice']} | {len(esito['righe'])} righe di output, {len(viste)} avvisi (uno e' l'annuncio di embed)")

riusciti = sum(esiti)
print(f"\n{riusciti}/{len(esiti)} controlli dell'installazione guidata superati")
sys.exit(0 if riusciti == len(esiti) else 1)
