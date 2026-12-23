"""Aggiornamento incrementale: solo cartelle temporanee, nessuna rete, nessun file personale."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import hashlib
import json
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "lib"))
from costellazione_core import creazione as c  # noqa: E402
from costellazione_core import pagina  # noqa: E402

esiti = []


def controllo(nome, ok, dettaglio=""):
    esiti.append(bool(ok))
    print(f"{'OK ' if ok else 'NO '} {nome} {dettaglio if dettaglio else ''}")


def albero(base):
    return {p.relative_to(base).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(Path(base).rglob("*")) if p.is_file()}


def errore(fn, *args):
    try:
        fn(*args)
        return ""
    except ValueError as e:
        return str(e)


class Cliente:
    """Risponde con un JSON prestabilito e ricorda le richieste ricevute."""
    def __init__(self, risposta):
        self.risposta, self.chiamate = risposta, []

    def completa(self, messaggi, max_tokens):
        self.chiamate.append(messaggi)
        return json.dumps(self.risposta), {"modello": "finto"}


SCHEDA = {"id": 1, "sintesi": "La gricia.", "concetti": ["guanciale"]}
TEMA = {"titolo": "La gricia a Roma", "testo": "Due fonti la descrivono.", "fonti": [1, -1], "divergenza": ""}

with TemporaryDirectory() as tmp:
    casa = Path(tmp)
    src, dst = casa / "fonti", casa / "archivi"
    src.mkdir(), dst.mkdir()

    def fonte(nome, testo):
        p = src / nome
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(testo, encoding="utf8")

    fonte("a.txt", "Il concerto Aurora del 9 maggio al Teatro Blu inizia alle 15.")
    fonte("b.md", "# Orari\nIl concerto Aurora del 9 maggio al Teatro Blu inizia alle 16.")
    fonte("c.txt", "La cucina romana: carbonara e amatriciana.")
    base, docs, _, _ = c.scansione(str(src), str(dst))
    c.crea(base, docs, fonti_dir=str(src))
    wiki = base / "wiki" / "documenti"
    stato = c.leggi_stato(base)
    controllo("a. stato dell'importazione", bool(stato) and stato["versione"] == 1 and len(stato["fonti"]) == 3
              and stato["ultimo"] == 3 and stato["fonti_dir"] == str(src),
              (len(stato["fonti"]), stato["ultimo"]) if stato else stato)

    prima = albero(base)
    piano = c.confronta(str(src), base)
    vuoto = c.aggiorna(base, piano)
    controllo("b. nessuna modifica: tutto invariato e nessuna scrittura",
              not piano["nuove"] and not piano["modificate"] and piano["invariate"] == 3 and not piano["assenti"]
              and albero(base) == prima and vuoto["nuove"] == 0, (piano["invariate"], piano["firma"][:8]))
    with patch.object(c, "compila") as finto:
        c.aggiorna(base, piano)
    controllo("b. a vuoto il nucleo non chiama la compilazione", not finto.called)

    vecchie = {n: (wiki / f"doc-{n:03}.md").read_bytes() for n in (2, 3)}
    fonte("a.txt", "Il concerto Aurora del 9 maggio al Teatro Blu inizia alle 15. Rinnovato.")
    fonte("d.txt", "La cucina romana: la gricia e la cacio e pepe.")
    fonte("sub/e.md", "# Amatriciana\nLa cucina romana: la amatriciana con guanciale.")
    piano = c.confronta(str(src), base)
    controllo("c. confronto: 2 nuove, 1 modificata, 2 invariate",
              len(piano["nuove"]) == 2 and [(m["scheda"], m["manuale"]) for m in piano["modificate"]] == [("doc-001", False)]
              and piano["invariate"] == 2 and not piano["assenti"])
    esito = c.aggiorna(base, piano)
    controllo("c. aggiornamento rapido: numeri progressivi, scheda riscritta, fonti copiate",
              esito == dict(nuove=2, modificate=1, manuali=0, invariate=2, assenti=0, temi=0)
              and "Rinnovato" in (wiki / "doc-001.md").read_text(encoding="utf8")
              and "gricia" in (wiki / "doc-004.md").read_text(encoding="utf8")
              and "guanciale" in (wiki / "doc-005.md").read_text(encoding="utf8")
              and c.leggi_stato(base)["ultimo"] == 5
              and "Rinnovato" in (base / "raw" / "a.txt").read_text(encoding="utf8")
              and (base / "raw" / "sub" / "e.md").is_file(), esito)
    controllo("c. le schede non coinvolte restano byte per byte",
              all((wiki / f"doc-{n:03}.md").read_bytes() == v for n, v in vecchie.items()))

    manuale = (wiki / "doc-002.md").read_text(encoding="utf8") + "\nNota scritta a mano.\n"
    (wiki / "doc-002.md").write_text(manuale, encoding="utf8")
    fonte("b.md", "# Orari\nIl concerto Aurora del 9 maggio al Teatro Blu inizia alle 16:30.")
    piano = c.confronta(str(src), base)
    esito = c.aggiorna(base, piano)
    controllo("d. scheda cambiata a mano: riconosciuta e lasciata intatta, fonte aggiornata",
              piano["manuali"] == 1 and piano["modificate"][0]["manuale"] and esito["manuali"] == 1
              and (wiki / "doc-002.md").read_text(encoding="utf8") == manuale
              and "16:30" in (base / "raw" / "b.md").read_text(encoding="utf8")
              and c.leggi_stato(base)["fonti"]["b.md"]["manuale"] is True)

    (src / "c.txt").unlink()
    prima_e = albero(base)
    piano = c.confronta(str(src), base)
    esito = c.aggiorna(base, piano)
    controllo("e. fonte scomparsa: segnalata, nulla viene cancellato né riscritto",
              piano["assenti"] == ["c.txt"] and esito["assenti"] == 1 and albero(base) == prima_e
              and (base / "raw" / "c.txt").is_file() and (wiki / "doc-003.md").is_file())

    fonte("f.txt", "La pasta alla gricia: guanciale, pecorino e pepe.")
    piano = c.confronta(str(src), base)
    esistenti = c.contesto_esistenti(base, piano, piano["stato"])
    controllo("g. contesto: articoli esistenti pertinenti, con rif negativi e senza duplicati",
              bool(esistenti) and esistenti[0]["rif"] == -1 and all(e["rif"] < 0 for e in esistenti)
              and "gricia" in esistenti[0]["estratto"]
              and len({e["scheda"] for e in esistenti}) == len(esistenti),
              [(e["rif"], e["scheda"], e["titolo"]) for e in esistenti])
    buono = Cliente({"schede": [SCHEDA], "temi": [TEMA]})
    analisi = c.compila(piano["nuove"], buono, esistenti=esistenti)
    controllo("g. compilazione con articoli esistenti: il tema cita 1 e -1",
              analisi[1] and analisi[1][0][2] == [1, -1] and "esistenti" in buono.chiamate[0][1]["content"]
              and len(buono.chiamate) == 1)
    for nome, fonti_tema in [("riferimento inesistente", [1, -9]), ("tema senza fonti nuove", [-1])]:
        cliente = Cliente({"schede": [SCHEDA], "temi": [dict(TEMA, fonti=fonti_tema)]})
        msg = errore(c.compila, piano["nuove"], cliente, esistenti)
        controllo(f"g. {nome}: compilazione rifiutata", "riferimenti" in msg, msg)

    stato_prima = albero(base)
    esito = c.aggiorna(base, piano, analisi, esistenti=esistenti)
    s6 = (wiki / "doc-006.md").read_text(encoding="utf8")
    s7 = (wiki / "doc-007.md").read_text(encoding="utf8")
    fronte = s7.split("---")[1]
    controllo("g. aggiornamento intelligente: sintesi nella scheda e tema collegato all'articolo esistente",
              "Sintesi AI" in s6 and f"[[{esistenti[0]['scheda']}|" in s7 and "raw/f.txt" in fronte
              and fronte.count('"raw/') == 1 and esito["nuove"] == 1 and esito["temi"] == 1
              and c.leggi_stato(base)["ultimo"] == 7, esito)
    controllo("g. scritte solo le schede nuove e lo stato",
              set(albero(base)) - set(stato_prima) == {"wiki/documenti/doc-006.md", "wiki/documenti/doc-007.md", "raw/f.txt"}
              and all(albero(base)[k] == v for k, v in stato_prima.items() if k != ".costellazione/importazione.json"))

    piano = c.confronta(str(src), base)
    controllo("h. dopo l'aggiornamento tutto invariato e la scomparsa resta segnalata",
              not piano["nuove"] and not piano["modificate"] and piano["invariate"] == 5 and piano["assenti"] == ["c.txt"],
              (len(piano["nuove"]), len(piano["modificate"]), piano["invariate"], piano["assenti"]))
    vista = pagina.dati(None, base)
    controllo("vista: sette stelle, legami del tema, nessuna cartella nascosta",
              len(vista["nodi"]) == 7 and any("doc-007" in "".join(a) for a in vista["archi"])
              and not any(".costellazione" in n["id"] for n in vista["nodi"]), (len(vista["nodi"]), len(vista["archi"])))
    controllo("f. una firma non più valida blocca l'aggiornamento",
              "Fonti cambiate" in errore(lambda: (fonte("a.txt", "Cambiata di nuovo."),
                                                 c.aggiorna(base, dict(piano, nuove=[], modificate=[])))))
    fonte("a.txt", "Il concerto Aurora del 9 maggio al Teatro Blu inizia alle 15. Rinnovato.")
    c.aggiorna(base, c.confronta(str(src), base))

    for blocco in range(2):                      # due passate da 60: il limite di 100 vale per ogni aggiornamento
        for i in range(60):
            fonte(f"masse/{blocco * 60 + i:03}.txt", f"Documento di massa numero {i}: testo invariato.")
        c.aggiorna(base, c.confronta(str(src), base))
    fonte("masse/120.txt", "Un solo documento nuovo fra molti.")
    piano = c.confronta(str(src), base)
    controllo("i. i limiti valgono solo su nuove e modificate, non sulle fonti invariate",
              len(piano["nuove"]) == 1 and piano["invariate"] == 125 and c.aggiorna(base, piano)["nuove"] == 1,
              (len(piano["nuove"]), piano["invariate"]))
    for i in range(101):
        fonte(f"masse/{200 + i}.txt", f"Nuovo documento {i}.")
    msg = errore(c.confronta, str(src), base)
    controllo("i. troppe fonti da elaborare vengono rifiutate", "massimo 100" in msg, msg)

    fasullo = casa / "fasullo" / "Second Brain"
    (fasullo / "wiki").mkdir(parents=True)
    (fasullo / "x.md").write_text("x", encoding="utf8")
    altre = casa / "altre"
    altre.mkdir()
    (altre / "z.txt").write_text("Altro", encoding="utf8")
    for nome, fonti2, base2, atteso in [
            ("f. cartella senza archivio", str(src), casa / "inesistente", "Costellazione"),
            ("f. archivio non creato da Costellazione", str(src), fasullo, "Costellazione"),
            ("f. cartella delle fonti diversa", str(altre), base, "fonti di questo archivio")]:
        msg = errore(c.confronta, fonti2, base2)
        controllo(nome, atteso in msg, msg)

    # Accettazione: 500 fonti già importate, tre aggiunte, poi nessuna variazione.
    src, dst = casa / "scala-fonti", casa / "scala-archivi"
    src.mkdir(), dst.mkdir()
    for i in range(100):
        fonte(f"scala/{i}.txt", f"Archivio: documento {i}.")
    base, docs, _, _ = c.scansione(str(src), str(dst))
    c.crea(base, docs, fonti_dir=str(src))
    wiki = base / "wiki" / "documenti"
    for inizio in range(100, 500, 100):
        for i in range(inizio, inizio + 100):
            fonte(f"scala/{i}.txt", f"Archivio: documento {i}.")
        c.aggiorna(base, c.confronta(str(src), base))
    schede = albero(wiki)
    for i in range(3):
        fonte(f"nuove/{i}.txt", f"Nuova fonte {i}.")
    piano = c.confronta(str(src), base)
    rapporto = c.aggiorna(base, piano)
    dopo = albero(wiki)
    controllo("scala: solo tre schede aggiunte, le 500 esistenti identiche",
              piano["invariate"] == len(schede) == 500 and len(piano["nuove"]) == rapporto["nuove"] == 3
              and len(dopo) == 503 and schede.items() <= dopo.items(),
              (piano["invariate"], len(schede), rapporto["nuove"], len(dopo)))
    snapshot = albero(base)
    with patch.object(c, "compila") as compilatore:
        piano = c.confronta(str(src), base)
        rapporto = c.aggiorna(base, piano)
    controllo("scala: 503 invariate, nessun duplicato, nessuna compilazione",
              piano["invariate"] == 503 and rapporto["nuove"] == 0
              and not compilatore.called and albero(base) == snapshot)

print(f"\nincrementale: {sum(esiti)}/{len(esiti)}")
sys.exit(0 if all(esiti) else 1)