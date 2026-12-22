"""La stima del tempo di indicizzazione: lettura di ``qmd doctor``, stima, righe di ``aggiorna_indice``.

Senza rete e senza QMD: l'output di ``doctor`` e' quello vero del PC di Ros (20/12/2026); ``qmd`` e' un comando finto.
Uso: python tests/diagnosi.py
"""
import os
import sys
import tempfile
from pathlib import Path

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent / "lib"))   # solo lib/: la radice ha tools.py, che oscurerebbe il pacchetto tools di Hermes

from costellazione_core import avvio  # noqa: E402

esiti = []


def controllo(nome, ok, dettaglio=""):
    esiti.append(bool(ok))
    print(f"{'OK ' if ok else 'NO '} {nome} {dettaglio}")


DOCTOR_CPU = """QMD Doctor
Index: C:/Users/utente/.cache/qmd/index.sqlite
Runtime: better-sqlite3
✓ SQLite runtime: 3.54.1
⚠ environment overrides: 1 set
  - QMD_FORCE_CPU=1: forces llama.cpp to bypass GPU backends; embeddings/query will be slower but GPU crashes are avoided
✓ device mode: CPU forced (QMD_FORCE_CPU)
QMD Warning: no GPU acceleration, running on CPU (slow). Run 'qmd doctor' for device diagnostics.
⚠ device probe: running on CPU (4 math cores). Next: install/configure Metal, CUDA, or Vulkan for faster embeddings, or set QMD_FORCE_CPU=1 to make this explicit.
✓ embedding freshness: all active documents match current fingerprint
✓ embedding fingerprints: 123 docs on current fingerprint (3f4dfd)
"""
DOCTOR_GPU = """✓ device mode: GPU (CUDA)
✓ device probe: running on GPU (NVIDIA RTX 4090). Next: nothing to do.
⚠ embedding freshness: 40 documents need vectors
✓ embedding fingerprints: 1000 docs on current fingerprint (abc123)
"""

d = avvio.leggi_doctor(DOCTOR_CPU)
controllo("doctor del PC di Ros: CPU, 4 core, 123 documenti, nessuno da ricalcolare",
          d["dispositivo"] == "cpu" and d["core"] == 4 and d["documenti"] == 123 and d["da_calcolare"] == 0, f"| {d}")
controllo("doctor del PC di Ros: il suggerimento di QMD viene riportato", "install/configure Metal, CUDA, or Vulkan" in d["suggerimento"])
g = avvio.leggi_doctor(DOCTOR_GPU)
controllo("doctor di una macchina con GPU: GPU, 40 documenti da ricalcolare su 1000",
          g["dispositivo"] == "gpu" and g["da_calcolare"] == 40 and g["documenti"] == 1000, f"| {g}")
s = avvio.leggi_doctor("output inatteso")
controllo("doctor illeggibile: dispositivi sconosciuti, senza numeri inventati", s["dispositivo"] == "sconosciuto" and s["documenti"] is None and s["da_calcolare"] is None)

controllo("durata: secondi, minuti, ore", (avvio.durata(45), avvio.durata(420), avvio.durata(4200), avvio.durata(20000)) == ("45 s", "7 min", "1 h e 10 min", "5 ore"))
n = avvio.stima_indicizzazione(123, "cpu", 0)
controllo("stima: niente da ricalcolare -> poche decine di secondi", n["secondi"] == 0 and "nessun vettore" in n["testo"])
n = avvio.stima_indicizzazione(123, "cpu", 3)
controllo("stima su CPU: 3 documenti -> circa 7 min (coerente con i 16 minuti misurati per 28 chunk: stesso ordine)",
          300 <= n["secondi"] <= 600 and "CPU" in n["testo"] and "GPU" in n["testo"], f"| {n}")
n = avvio.stima_indicizzazione(123, "cpu")
controllo("stima su CPU di tutto l'archivio: 123 documenti -> quasi 5 ore (123 x 4,1 blocchi x 35 s)", 15000 <= n["secondi"] <= 20000 and "h" in n["testo"], f"| {n}")
n = avvio.stima_indicizzazione(1000, "gpu", 40)
controllo("stima con la GPU: 40 documenti -> pochi minuti, dichiarata come stima", n["secondi"] == 164 and "stima" in n["testo"], f"| {n}")
controllo("stima con dispositivo sconosciuto: non inventa un tempo", avvio.stima_indicizzazione(10, "sconosciuto", 10)["secondi"] is None)
controllo("diagnosi senza QMD: ok False, senza eccezioni", avvio.diagnosi({"ok": False, "comando": None}, {})["ok"] is False)

# aggiorna_indice con un comando finto: righe di spiegazione, tempi, codice
with tempfile.TemporaryDirectory() as cartella:
    finto = Path(cartella) / "qmd_finto.py"
    finto.write_text(
        "import sys, time\n"
        "if sys.argv[1] == 'update':\n"
        "    print('Indexed: 0 new, 0 updated, 123 unchanged, 0 removed')\n"
        "    print(\"Run 'qmd embed' to update embeddings (123 unique hashes need vectors)\")\n"
        "else:\n"
        "    time.sleep(1.2)\n"
        "    print('Done! Embedded 28 chunks from 3 documents in 1s')\n", encoding="utf-8")
    viste = []
    esito = avvio.aggiorna_indice({"ok": True, "comando": [sys.executable, str(finto)]}, dict(os.environ), riga=viste.append)
    controllo("aggiorna_indice: ok, con i secondi di update ed embed", esito["ok"] and set(esito["secondi"]) == {"update", "embed"} and esito["secondi"]["embed"] >= 1 and esito.get("vettori") is False, f"| {esito['secondi']} {esito.get('vettori')}")
    controllo("aggiorna_indice: spiega che gli hash non sono documenti e chiude col tempo",
              any("non sono documenti" in r for r in viste) and any("vettori calcolati in" in r for r in viste), f"| {viste[-3:]}")
    viste.clear()
    esito = avvio.aggiorna_indice({"ok": True, "comando": [sys.executable, str(finto)]}, dict(os.environ), riga=viste.append, vettori=False)
    controllo("aggiorna_indice senza vettori: resta al solo update, lo dice e segnala che mancano",
              esito["ok"] and set(esito["secondi"]) == {"update"} and esito["secondi"]["update"] < 1 and esito.get("vettori") is True
              and any("vettori" in r for r in viste) and not any("vettori calcolati in" in r for r in viste), f"| {esito['secondi']} {viste[-2:]}")

print(f"\ndiagnosi: {sum(esiti)}/{len(esiti)}")
sys.exit(0 if all(esiti) else 1)
