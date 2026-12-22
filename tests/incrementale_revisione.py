"""Regressioni dalla revisione indipendente del 22/12/2026: cartelle temporanee, nessuna rete."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import sys

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root / "lib"), str(root / "dashboard")]
import plugin_api as p  # noqa: E402
from costellazione_core import creazione as c  # noqa: E402

esiti = []


def controllo(nome, ok, dettaglio=""):
    esiti.append(bool(ok))
    print(f"{'OK ' if ok else 'NO '} {nome} {dettaglio if dettaglio else ''}")


def errore(fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
        return ""
    except ValueError as e:
        return str(e)


class Cliente:
    def __init__(self, risposta):
        self.risposta = risposta

    def completa(self, messaggi, max_tokens):
        return json.dumps(self.risposta), {"modello": "finto"}


SCHEDA = {"id": 1, "sintesi": "Sintesi.", "concetti": ["concetto"]}
with TemporaryDirectory() as tmp:
    casa = Path(tmp)
    p._casa = lambda: casa
    p._NUCLEO_API = None
    src, dst = casa / "fonti", casa / "archivi"
    src.mkdir(), dst.mkdir()

    def fonte(nome, testo):
        p_ = src / nome
        p_.parent.mkdir(parents=True, exist_ok=True)
        p_.write_text(testo, encoding="utf8")

    fonte("a.txt", "Il concerto Aurora del 9 maggio al Teatro Blu inizia alle 15.")
    fonte("b.md", "# Orari\nIl concerto Aurora del 9 maggio al Teatro Blu inizia alle 16.")
    fonte("c.txt", "La cucina romana: la gricia e la cacio e pepe.")
    base, docs, _, _ = c.scansione(str(src), str(dst))
    c.crea(base, docs, fonti_dir=str(src))
    wiki = base / "wiki" / "documenti"
    file_stato = base / ".costellazione" / "importazione.json"

    stato = c.leggi_stato(base)
    stato["fonti"]["a.txt"]["scheda"] = ".." + "/.." + "/segreto"
    file_stato.write_text(json.dumps(stato), encoding="utf8")
    msg = errore(c.confronta, str(src), base)
    controllo("R1 nome di scheda fuori formato nello stato: archivio rifiutato, nessuna lettura fuori",
              c.leggi_stato(base) is None and "Costellazione" in msg, msg)
    stato["fonti"]["a.txt"]["scheda"] = "doc-001"
    file_stato.write_text(json.dumps(stato), encoding="utf8")
    controllo("R1 stato corretto: di nuovo leggibile", c.leggi_stato(base) is not None)

    esistenti = [{"rif": -1, "scheda": "doc-003", "titolo": "x", "estratto": "y"}]
    negativo = Cliente({"schede": [SCHEDA, dict(SCHEDA, id=-1)], "temi": []})
    msg = errore(c.compila, docs[:2], negativo, esistenti)
    controllo("R2 una scheda con id negativo viene rifiutata prima di scrivere", "riferimenti" in msg, msg)
    salto = Cliente({"schede": [SCHEDA, dict(SCHEDA, id=3)], "temi": []})
    msg = errore(c.compila, docs[:2], salto, esistenti)
    controllo("R2 una scheda con id mancante viene rifiutata", "riferimenti" in msg, msg)

    fonte("a.txt", "Il concerto Aurora del 9 maggio al Teatro Blu inizia alle 15. Rinnovato.")
    piano = c.confronta(str(src), base)
    controllo("R3 premessa: all'anteprima la scheda non risulta cambiata a mano",
              [(m["scheda"], m["manuale"]) for m in piano["modificate"]] == [("doc-001", False)])
    (wiki / "doc-001.md").write_text("# Corretta a mano dopo l'anteprima\n", encoding="utf8")
    esito = c.aggiorna(base, piano)
    controllo("R3 una scheda corretta a mano dopo l'anteprima non viene sovrascritta",
              esito["manuali"] == 1 and (wiki / "doc-001.md").read_text(encoding="utf8") == "# Corretta a mano dopo l'anteprima\n", esito)

    (src / "b.md").rename(casa / "b-fuori.md")
    fonte("d.txt", "La pasta alla gricia: guanciale, pecorino e pepe.")
    esito = c.aggiorna(base, c.confronta(str(src), base))
    segni = {r for r, v in c.leggi_stato(base)["fonti"].items() if v.get("assente")}
    controllo("R4 premessa: la fonte scomparsa è segnata nello stato", esito["assenti"] == 1 and segni == {"b.md"}, segni)
    (casa / "b-fuori.md").rename(src / "b.md")
    piano = c.confronta(str(src), base)
    esito = c.aggiorna(base, piano)
    segni = {r for r, v in c.leggi_stato(base)["fonti"].items() if v.get("assente")}
    finto_piano = {"nuove": [("", b"", "concerto teatro")], "modificate": []}
    contesto = c.contesto_esistenti(base, finto_piano, c.leggi_stato(base))
    controllo("R4 fonte tornata identica: segno di scomparsa tolto e articolo di nuovo nel contesto",
              not piano["assenti"] and segni == set() and any(e["scheda"] == "doc-002" for e in contesto), segni)

    (src / "c.txt").write_text("La cucina romana: la gricia, la cacio e pepe e l'amatriciana.", encoding="utf8")
    fonte("g.txt", "La gricia romana: guanciale, pecorino, pepe.")
    piano = c.confronta(str(src), base)
    contesto = c.contesto_esistenti(base, piano, piano["stato"])
    controllo("R6 le schede che stanno per essere riscritte non finiscono nel contesto del modello",
              [m["scheda"] for m in piano["modificate"]] == ["doc-003"] and bool(contesto) and "doc-003" not in {e["scheda"] for e in contesto},
              sorted(e["scheda"] for e in contesto))

    (src / "g.txt").unlink()
    (src / "d.txt").unlink()
    piano = c.confronta(str(src), base)
    copia = json.dumps(piano["stato"], sort_keys=True)
    esito = c.aggiorna(base, piano)
    controllo("R8 aggiornare non modifica il piano ricevuto", json.dumps(piano["stato"], sort_keys=True) == copia)

    stato = c.leggi_stato(base)
    stato["fonti_dir"] = str(casa / "sparita")
    file_stato.write_text(json.dumps(stato), encoding="utf8")
    altre = casa / "altre"
    altre.mkdir()
    (altre / "estranea.txt").write_text("Un documento senza alcun legame.", encoding="utf8")
    msg = errore(c.confronta, str(altre), base)
    controllo("R5 cartella originale sparita: una cartella estranea viene rifiutata", "fonti di questo archivio" in msg, msg)
    spostata = casa / "spostata"
    spostata.mkdir()
    for f in src.iterdir():
        f.rename(spostata / f.name)
    piano = c.confronta(str(spostata), base)
    controllo("R5 la cartella spostata, con gli stessi documenti, viene riconosciuta",
              not piano["nuove"] and not piano["modificate"] and piano["invariate"] == 3, (len(piano["nuove"]), piano["invariate"]))
    src = spostata
    fonte("f.txt", "La gricia: guanciale e pecorino.")
    c.aggiorna(base, c.confronta(str(src), base))
    msg = errore(c.confronta, str(altre), base)
    controllo("R5 registrata la nuova posizione: una cartella diversa viene rifiutata",
              Path(c.leggi_stato(base)["fonti_dir"]) == spostata.resolve() and "fonti di questo archivio" in msg, msg)

    fonte("h.txt", "Un nuovo documento di prova.")
    ante = p.prepara_brain(p.NuovoBrain(fonti=str(src), destinazione=str(dst)))
    finto_api = type("Nucleo", (), {"radice": base, "cliente": None})()
    with patch.object(crea := p._modulo_installato("creazione"), "compila") as finto, \
            patch.object(p, "_api_nucleo", return_value=finto_api):
        p._MAPPA["stato"] = "in_corso"
        try:
            r = p.aggiorna_brain(p.ConfermaBrain(gettone=ante["gettone"], intelligente=True))
        finally:
            p._MAPPA["stato"] = "ferma"
    controllo("R9 con la mappa in costruzione non si chiama il modello e la conferma resta valida",
              not r["ok"] and "Mappa in costruzione" in r["errore"] and not finto.called and not (base / "raw" / "h.txt").exists(), r.get("errore"))
    with patch.object(crea, "compila", return_value=({1: ("Sintesi.", ["concetto"])}, [], {"modello": "finto"})) as finto2, \
            patch.object(p, "_api_nucleo", return_value=finto_api):
        r2 = p.aggiorna_brain(p.ConfermaBrain(gettone=ante["gettone"], intelligente=True))
    controllo("R9 al termine della costruzione la stessa conferma riesce",
              r2["ok"] and r2["nuove"] == 1 and (base / "raw" / "h.txt").is_file() and finto2.call_count == 1, r2.get("errore"))

    ultimo = c.leggi_stato(base)["ultimo"]
    occupata = wiki / f"doc-{ultimo + 1:03}.md"
    occupata.write_text("# Scheda scritta a mano\n", encoding="utf8")
    fonte("i.txt", "La matriciana: guanciale, pecorino e pomodoro.")
    msg = errore(c.aggiorna, base, c.confronta(str(src), base))
    controllo("R7 una scheda presente in una posizione non registrata non viene sovrascritta",
              "non registrata" in msg and occupata.read_text(encoding="utf8") == "# Scheda scritta a mano\n"
              and not (base / "raw" / "i.txt").exists(), msg)
    occupata.rename(casa / "occupata.md")                     # libero la posizione della scheda nuova
    tema_occupato = wiki / f"doc-{ultimo + 2:03}.md"
    tema_occupato.write_text("# Anche questa scritta a mano\n", encoding="utf8")
    msg = errore(c.aggiorna, base, c.confronta(str(src), base),
                 ({1: ("Sintesi.", ["concetto"])}, [("Titolo", "Testo del tema.", [1], "")], {}))
    controllo("R7 un tema non sovrascrive una scheda presente in una posizione non registrata",
              "non registrata" in msg and tema_occupato.read_text(encoding="utf8") == "# Anche questa scritta a mano\n", msg)
    stato = c.leggi_stato(base)
    stato["fonti_dir"] = 12
    file_stato.write_text(json.dumps(stato), encoding="utf8")
    controllo("R7 posizione delle fonti di tipo sbagliato: stato non leggibile", c.leggi_stato(base) is None)
    stato["fonti_dir"] = str(src)
    file_stato.write_text(json.dumps(stato), encoding="utf8")

print(f"\nrevisione: {sum(esiti)}/{len(esiti)}")
sys.exit(0 if all(esiti) else 1)
