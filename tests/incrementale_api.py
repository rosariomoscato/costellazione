"""Aggiornamento incrementale dalle rotte del plugin: casa temporanea, nessuna rete, modello finto."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root / "lib"), str(root / "dashboard")]
import plugin_api as p  # noqa: E402

crea = p._modulo_installato("creazione")
esiti = []


def controllo(nome, ok, dettaglio=""):
    esiti.append(bool(ok))
    print(f"{'OK ' if ok else 'NO '} {nome} {dettaglio if dettaglio else ''}")


with TemporaryDirectory() as tmp:
    casa = Path(tmp)
    p._casa = lambda: casa
    p._NUCLEO_API = None
    cfg = casa / "costellazione.toml"
    src, dst = casa / "fonti", casa / "archivi"
    src.mkdir(), dst.mkdir()

    def fonte(nome, testo):
        (src / nome).write_text(testo, encoding="utf8")

    def anteprima(d=dst):
        return p.prepara_brain(p.NuovoBrain(fonti=str(src), destinazione=str(d)))

    fonte("a.txt", "Il concerto Aurora del 9 maggio al Teatro Blu inizia alle 15.")     # sara' doc-001
    fonte("b.md", "# Orari\nIl concerto Aurora del 9 maggio al Teatro Blu inizia alle 16.")  # sara' doc-002
    fonte("c.txt", "La carbonara: guanciale, pecorino e uovo.")   # restera' invariata: doc-003

    a = anteprima()
    controllo("prima importazione: modalità creazione", a["ok"] and not a.get("modo"), a.get("errore"))
    b = p.crea_brain(p.ConfermaBrain(gettone=a["gettone"]))
    assert b["ok"], b
    base = Path(b["cartella"])
    wiki = base / "wiki" / "documenti"
    toml = cfg.read_bytes() if cfg.exists() else None
    controllo("numerazione deterministica: a e b nelle prime due schede",
              "raw/a.txt" in (wiki / "doc-001.md").read_text(encoding="utf8") and "raw/b.md" in (wiki / "doc-002.md").read_text(encoding="utf8"))

    vuoto = anteprima()
    controllo("archivio invariato: modalità aggiornamento, niente da fare, nessun gettone",
              vuoto["ok"] and vuoto["modo"] == "aggiorna" and vuoto["numero"] == 0 and vuoto["invariate"] == 3
              and vuoto["gettone"] is None, {k: vuoto.get(k) for k in ("modo", "numero", "invariate", "gettone", "errore")})
    controllo("senza gettone valido l'aggiornamento non scrive", not p.aggiorna_brain(p.ConfermaBrain(gettone="inesistente"))["ok"])

    fonte("d.txt", "La cucina romana: la gricia e la cacio e pepe.")
    (wiki / "doc-001.md").write_text("# Toccata a mano\n", encoding="utf8")
    fonte("a.txt", "Il concerto Aurora del 9 maggio al Teatro Blu inizia alle 15. Rinnovato.")
    fonte("b.md", "# Orari\nIl concerto Aurora del 9 maggio al Teatro Blu inizia alle 16:30.")
    piano = anteprima()
    controllo("anteprima di aggiornamento: nuove, modificate, manuali e stima con articoli esistenti",
              piano["ok"] and piano["modo"] == "aggiorna" and piano["numero"] == 3 and piano["nuove"] == 1
              and piano["modificate"] == 2 and piano["manuali"] == 1 and piano["invariate"] == 1
              and not piano["assenti"] and piano["stima"]["disponibile"] and piano["stima"]["esistenti"] >= 1,
              {k: piano.get(k) for k in ("modo", "numero", "nuove", "modificate", "manuali", "errore")})
    fonte("quattro.txt", "Un'altra fonte comparsa dopo l'anteprima.")
    cambiato = p.aggiorna_brain(p.ConfermaBrain(gettone=piano["gettone"]))
    controllo("fonti cambiate dopo l'anteprima: aggiornamento rifiutato, nulla scritto",
              not cambiato["ok"] and "Fonti cambiate" in cambiato["errore"] and not (base / "raw" / "quattro.txt").exists(),
              cambiato)
    (src / "quattro.txt").unlink()
    piano = anteprima()
    p._PAGINA.update(firma="vecchia", html="<html>vecchio</html>")
    finta = ({1: ("Sintesi c.", ["concetto"]), 2: ("Sintesi a.", ["concetto"]), 3: ("Sintesi b.", ["concetto"])}, [],
             {"modello": "finto", "provider": "prova", "token_in": 10, "token_out": 5})
    with patch.object(crea, "compila", return_value=finta) as finto:
        fatto = p.aggiorna_brain(p.ConfermaBrain(gettone=piano["gettone"], intelligente=True))
    controllo("aggiornamento intelligente: una chiamata al modello con gli articoli esistenti, modello e consumo riportati",
              fatto["ok"] and fatto["nuove"] == 1 and fatto["modificate"] == 2 and fatto["manuali"] == 1
              and fatto["temi"] == 0 and fatto["modello"] == "finto" and fatto["token_in"] == 10
              and finto.call_count == 1 and bool(finto.call_args.kwargs.get("esistenti")),
              {k: fatto.get(k) for k in ("nuove", "modificate", "manuali", "modello", "errore")})
    controllo("sul disco: scheda nuova con sintesi, modificata riscritta, manuale intatta, fonti aggiornate",
              "Sintesi AI" in (wiki / "doc-004.md").read_text(encoding="utf8")
              and "16:30" in (wiki / "doc-002.md").read_text(encoding="utf8") and "Sintesi AI" in (wiki / "doc-002.md").read_text(encoding="utf8")
              and (wiki / "doc-001.md").read_text(encoding="utf8") == "# Toccata a mano\n"
              and "Rinnovato" in (base / "raw" / "a.txt").read_text(encoding="utf8")
              and "16:30" in (base / "raw" / "b.md").read_text(encoding="utf8"),
              [(wiki / f"doc-{n:03}.md").read_text(encoding="utf8")[:40] for n in (1, 2, 3)])
    controllo("gettone monouso", not p.aggiorna_brain(p.ConfermaBrain(gettone=piano["gettone"]))["ok"])
    fonte("quattro.txt", "Un'altra fonte comparsa dopo l'anteprima.")
    dopo = anteprima()
    controllo("dopo l'aggiornamento: resta una sola nuova e la scheda manuale non è più fra le modifiche",
              dopo["numero"] == 1 and dopo["nuove"] == 1 and dopo["modificate"] == 0 and dopo["invariate"] == 4,
              (dopo["nuove"], dopo["modificate"], dopo["invariate"]))
    controllo("cache della pagina invalidata, configurazione e indice non toccati",
              p._PAGINA["html"] is None and (cfg.read_bytes() if cfg.exists() else None) == toml)

    (src / "a.txt").unlink()
    via = anteprima()
    svanita = p.aggiorna_brain(p.ConfermaBrain(gettone=via["gettone"]))
    controllo("fonte scomparsa: segnalata, la sua scheda resta, l'altra nuova viene aggiunta",
              svanita["ok"] and svanita["assenti"] == 1 and svanita["nuove"] == 1 and svanita["invariate"] == 3
              and (base / "raw" / "a.txt").is_file() and (wiki / "doc-001.md").is_file()
              and (wiki / "doc-005.md").is_file(), svanita)
    fasullo = casa / "fasullo" / "Second Brain"
    (fasullo / "wiki").mkdir(parents=True)
    (fasullo / "x.md").write_text("x", encoding="utf8")
    strano = anteprima(casa / "fasullo")
    controllo("cartella Second Brain non creata da Costellazione: errore chiaro, nessuna scrittura",
              not strano["ok"] and "Costellazione" in strano["errore"] and not (fasullo / ".costellazione").exists(), strano)

print(f"\nincrementale_api: {sum(esiti)}/{len(esiti)}")
sys.exit(0 if all(esiti) else 1)