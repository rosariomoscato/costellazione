"""La pagina statica esportabile e il link in Costellazione Desktop: esporta, opt-in, sincronizzazione
dopo aggiornamento e indice, pagina_url in /pagina/integra e /impostazioni/pagina.
Casa temporanea, nessuna rete: QMD e' un comando finto (come tests/indice.py).
Uso: python tests/statica.py
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys
import threading
import tomllib

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root / "lib"), str(root / "dashboard")]
import plugin_api as p  # noqa: E402
from costellazione_core import avvio, config  # noqa: E402

crea = p._modulo_installato("creazione")
esiti = []


def controllo(nome, ok, dettaglio=""):
    esiti.append(bool(ok))
    print(f"{'OK ' if ok else 'NO '} {nome} {dettaglio if dettaglio else ''}")


QMD = {"ok": True, "comando": ["qmd-finto"], "origine": "finto", "locale": False}
installato_vero = p._modulo_installato


def installato(nome):
    return avvio if nome == "avvio" else installato_vero(nome)


COMANDI = []
REGISTRATE = {"wiki"}
LANCI = []


def run_finto(cmd, **opzioni):
    COMANDI.append(cmd[1:])
    parti = cmd[1:]

    class Risposta:
        returncode = 0
        stdout = ""
        stderr = ""

    r = Risposta()
    if parti[:2] == ["collection", "add"]:
        REGISTRATE.add(parti[parti.index("--name") + 1])
    elif parti[:2] == ["collection", "remove"]:
        REGISTRATE.discard(parti[2])
    elif parti[:2] == ["collection", "list"]:
        r.stdout = ("No collections found. Run 'qmd collection add .' to create one.\n" if not REGISTRATE else
                    "Collections ({}):\n".format(len(REGISTRATE)) + "".join(f"\n{n} (qmd://{n}/)\n  Files: 3\n" for n in sorted(REGISTRATE)))
    return r


class ProcessoFinto:
    def __init__(self, cmd, **opzioni):
        LANCI.append(cmd[1:])
        self.returncode = 0
        self.stdout = iter(["Re-indexed 2 collections\n", "0 unique hashes need vectors\n"]) if cmd[1] == "update" else iter(["Done\n"])

    def wait(self, timeout=None):
        return 0


class Subito:
    def __init__(self, target, kwargs=None, daemon=None):
        target(**(kwargs or {}))

    def start(self):
        pass


with TemporaryDirectory() as tmp, patch.object(avvio, "trova_qmd", return_value=QMD), \
        patch.object(p, "_modulo_installato", installato), patch("subprocess.run", run_finto), \
        patch("subprocess.Popen", ProcessoFinto), patch.object(threading, "Thread", Subito):
    casa = Path(tmp)
    p._casa = lambda: casa
    p._NUCLEO_API = None
    p._PAGINA.update(firma=None, html=None)
    p._MAPPA.update(stato="ferma", fatto=0, totale=0, dati=None, errore=None)
    cfg = casa / "costellazione.toml"
    note = casa / "note"
    (note / "wiki" / "g1").mkdir(parents=True)
    (note / "wiki" / "g1" / "alfa.md").write_text(
        "---\ndescription: Alfa di prova\n---\n\n# Alfa\n\nTesto di alfa abbastanza lungo per la descrizione.\n",
        encoding="utf-8")
    cfg.write_text(f'cartella = "{note.as_posix()}"\ncollezione = "wiki"\n', encoding="utf-8")

    # ----- 1. pagina_url: configurazione, /pagina/integra, /impostazioni/pagina -----
    controllo("config: senza riga pagina_url il valore del nucleo e' assente",
              "SB_PAGINA_URL" not in config.carica(cfg).valori, config.carica(cfg).valori.get("SB_PAGINA_URL"))
    integra = p.pagina_integra()
    controllo("integra: senza pagina_url il campo e' None", integra.get("ok") and integra.get("pagina_url") is None,
              integra.get("pagina_url", "assente"))
    r = p.imposta_pagina(p.PaginaUrl(pagina_url="  http://localhost:8180/costellazione.html "))
    toml = tomllib.loads(cfg.read_text(encoding="utf-8"))
    controllo("impostazioni/pagina: scrive pagina_url nel TOML mantenendo le altre chiavi",
              r.get("ok") is True and toml.get("pagina_url") == "http://localhost:8180/costellazione.html"
              and toml.get("cartella") == note.as_posix() and toml.get("collezione") == "wiki", r)
    controllo("config: legge pagina_url dal TOML nel valore del nucleo",
              config.carica(cfg).valori.get("SB_PAGINA_URL") == "http://localhost:8180/costellazione.html",
              config.carica(cfg).valori.get("SB_PAGINA_URL"))
    p._NUCLEO_API = None
    integra = p.pagina_integra()
    controllo("integra: con pagina_url configurato lo restituisce",
              integra.get("ok") and integra.get("pagina_url") == "http://localhost:8180/costellazione.html",
              integra.get("pagina_url"))
    r = p.imposta_pagina(p.PaginaUrl(pagina_url=""))
    p._NUCLEO_API = None
    controllo("impostazioni/pagina: vuota = spento (off)",
              r.get("ok") is True and r.get("pagina_url") is None and p.pagina_integra().get("pagina_url") is None, r)
    p._NUCLEO_API = None
    r = p.imposta_pagina(p.PaginaUrl(pagina_url="javascript:alert(1)"))
    controllo("impostazioni/pagina: rifiuta un indirizzo che non sia http o https",
              r.get("ok") is False and "http" in (r.get("errore") or ""), r.get("errore"))
    cattivi = ["javascript:alert(1)", "data:text/html,x", "vbscript:x", "http://x\" onmouseover=\"alert(1)",
               "http://x<junk>", "http://:8180", "http://x\n", "file:///C:/x", "https://", "ftp://x/y", "http://u:p@x/"]
    controllo("pagina_url: rifiuta schemi diversi, caratteri da attributo HTML, ospite vuoto, credenziali",
              all(not p._url_pagina_valida(u) for u in cattivi), [u for u in cattivi if p._url_pagina_valida(u)])
    buoni = ["https://e4.tailedf65a.ts.net/secondbrain/output/costellazione.html", "HTTP://localhost:8180/x.html",
             "http://127.0.0.1:8765/output/costellazione.html"]
    controllo("pagina_url: accetta http/https con macchina, porta e percorso",
              all(p._url_pagina_valida(u) for u in buoni), [u for u in buoni if not p._url_pagina_valida(u)])
    p.imposta_pagina(p.PaginaUrl(pagina_url="https://esempio.test/x.html"))
    controllo("impostazioni/pagina: la rotta butta la cache del nucleo da sola (senza azzerarla a mano)",
              p.pagina_integra().get("pagina_url") == "https://esempio.test/x.html")
    controllo("pagina_url: letta direttamente dal file (per un gateway aggiornato a caldo)",
              p._pagina_url_dal_file() == "https://esempio.test/x.html")
    p.imposta_pagina(p.PaginaUrl(pagina_url=""))
    controllo("pagina_url: dal file, vuota = nessun link", p._pagina_url_dal_file() is None)
    cfg.write_text(f'cartella = "{note.as_posix()}"\ncollezione = "wiki"\npagina_url = "javascript:alert(1)"\n', encoding="utf-8")
    p._NUCLEO_API = None
    integra = p.pagina_integra()
    controllo("integra: un pagina_url non valido nel file non diventa un link",
              integra.get("ok") and integra.get("pagina_url") is None, integra.get("pagina_url"))
    cfg.write_text(f'cartella = "{note.as_posix()}"\ncollezione = "wiki"\n', encoding="utf-8")
    p._NUCLEO_API = None

    # ----- 2. /pagina/esporta -----
    percorso = note / "output" / "costellazione.html"
    controllo("esporta: prima non esiste nulla in output/", not (note / "output").exists())
    e = p.pagina_esporta()
    controllo("esporta: crea output/ e scrive costellazione.html, risponde con percorso e bytes",
              e.get("ok") is True and Path(e.get("percorso", "")).resolve() == percorso.resolve() and percorso.is_file()
              and e.get("bytes") == percorso.stat().st_size and e.get("bytes", 0) > 1000, e)
    statica = percorso.read_text(encoding="utf-8")
    controllo("esporta: e' la pagina senza adattatore, con i dati della cartella e senza @@DATI@@",
              statica == p._pagina_statica() and "authedFetch" not in statica
              and "__COSTELLAZIONE_TRASPORTO__" not in statica and "__COST_FILE" not in statica
              and "<title>Costellazione</title>" in statica and "Alfa" in statica and "@@DATI@@" not in statica)

    # ----- 3. opt-in: _sincronizza_statica riscrive solo se il file esiste gia' -----
    percorso.write_text("vecchio contenuto", encoding="utf-8")
    s = p._sincronizza_statica()
    controllo("sincronizza: con il file presente lo riscrive uguale alla pagina statica",
              isinstance(s, dict) and s.get("ok") is True and s.get("percorso") == e.get("percorso")
              and percorso.read_text(encoding="utf-8") == p._pagina_statica(), s)
    percorso.unlink()
    s = p._sincronizza_statica()
    controllo("sincronizza: opt-in, senza file esportato non ne crea uno nuovo", s is None and not percorso.exists(), s)

    # ----- 4. creazione e aggiornamento dell'archivio -----
    src, dst = casa / "fonti", casa / "archivi"
    src.mkdir(), dst.mkdir()
    (src / "a.txt").write_text("Il concerto Aurora del 9 maggio al Teatro Blu inizia alle 15.", encoding="utf8")
    a = p.prepara_brain(p.NuovoBrain(fonti=str(src), destinazione=str(dst)))
    b = p.crea_brain(p.ConfermaBrain(gettone=a["gettone"]))
    base = Path(b["cartella"])
    controllo("creazione riuscita: non crea la pagina statica nella cartella attiva se non esisteva (opt-in)",
              b.get("ok") is True and not (note / "output" / "costellazione.html").exists(), b.get("errore"))
    p._salva_radice(str(base))
    p._NUCLEO_API = None
    statica_base = base / "output" / "costellazione.html"
    e2 = p.pagina_esporta()
    controllo("esporta sull'archivio attivo: la pagina statica sta in <radice>/output/costellazione.html",
              e2.get("ok") is True and Path(e2.get("percorso", "")).resolve() == statica_base.resolve()
              and statica_base.is_file(), e2)
    prima = statica_base.read_text(encoding="utf-8")

    (src / "b.txt").write_text("La carbonara: guanciale, pecorino e uovo.", encoding="utf8")
    anteprima = p.prepara_brain(p.NuovoBrain(fonti=str(src), destinazione=str(dst)))
    r1 = p.aggiorna_brain(p.ConfermaBrain(gettone=anteprima["gettone"]))
    dopo = statica_base.read_text(encoding="utf-8")
    controllo("aggiornamento riuscito: la pagina statica gia' esportata viene riscritta con i dati nuovi",
              r1.get("ok") is True and dopo != prima and '"titolo":"b"' in dopo and dopo == p._pagina_statica(),
              {"ok": r1.get("ok"), "errore": r1.get("errore")})

    # ----- 5. indice completato ok: la pagina statica si aggiorna -----
    att = p.attiva_brain(p.ConfermaBrain(gettone=r1["gettone_indice"]))
    controllo("attivazione dell'archivio per l'indice", att.get("ok") is True, att.get("errore"))
    (src / "c.txt").write_text("La gricia: guanciale, pecorino e pepe.", encoding="utf8")
    anteprima = p.prepara_brain(p.NuovoBrain(fonti=str(src), destinazione=str(dst)))
    r2 = p.aggiorna_brain(p.ConfermaBrain(gettone=anteprima["gettone"]))
    controllo("secondo aggiornamento: c'e' la conferma per l'indice", r2.get("ok") is True and bool(r2.get("gettone_indice")),
              {k: r2.get(k) for k in ("indice", "errore")})
    statica_base.write_text("vecchio contenuto", encoding="utf-8")
    p._INDICE.update(stato="ferma", righe=[], errore=None, secondi=None, vettori=None)
    i1 = p.indice_brain(p.ConfermaBrain(gettone=r2["gettone_indice"]))
    controllo("indice completato ok: la pagina statica esportata viene riscritta",
              i1.get("ok") is True and p._INDICE["stato"] == "pronta"
              and statica_base.read_text(encoding="utf-8") == p._pagina_statica(), (i1, p._INDICE["stato"]))

    # ----- 6. _sincronizza_statica non fa mai fallire creazione, aggiornamento e indice -----
    with patch.object(p, "_pagina_statica", side_effect=RuntimeError("boom")):
        s = p._sincronizza_statica()
        controllo("sincronizza: un errore costruendo la pagina non si propaga", s is None, s)
        p._INDICE.update(stato="ferma", righe=[], errore=None, secondi=None, vettori=None)
        p._indice_lavoro(vettori=False)
        controllo("indice: un errore della pagina statica non fa fallire l'indice completato ok",
                  p._INDICE["stato"] == "pronta", p._INDICE)
        (src / "d.txt").write_text("La cacio e pepe: tonnarelli e pecorino.", encoding="utf8")
        anteprima = p.prepara_brain(p.NuovoBrain(fonti=str(src), destinazione=str(dst)))
        r3 = p.aggiorna_brain(p.ConfermaBrain(gettone=anteprima["gettone"]))
        controllo("aggiornamento: un errore della pagina statica non lo fa fallire", r3.get("ok") is True, r3.get("errore"))
        dst2 = casa / "archivi2"
        dst2.mkdir()
        (note / "output").mkdir(parents=True, exist_ok=True)
        (note / "output" / "costellazione.html").write_text("vecchio", encoding="utf-8")
        a2 = p.prepara_brain(p.NuovoBrain(fonti=str(src), destinazione=str(dst2)))
        b2 = p.crea_brain(p.ConfermaBrain(gettone=a2["gettone"]))
        controllo("creazione: un errore della pagina statica non la fa fallire", b2.get("ok") is True, b2.get("errore"))

    # ----- 7. archivio NON attivo: la statica si aggiorna in quell'archivio, non in quello attivo -----
    base2 = Path(b2["cartella"])
    statica2 = base2 / "output" / "costellazione.html"
    statica2.parent.mkdir(parents=True, exist_ok=True)
    statica2.write_text("vecchio", encoding="utf-8")
    p._NUCLEO_API = None
    attiva = p._api_nucleo().radice
    statica_attiva = attiva / "output" / "costellazione.html"
    prima_attiva = statica_attiva.read_text(encoding="utf-8") if statica_attiva.is_file() else None
    (src / "e.txt").write_text("L'amatriciana: guanciale, pomodoro e pecorino.", encoding="utf8")
    ap = p.prepara_brain(p.NuovoBrain(fonti=str(src), destinazione=str(dst2)))
    ag = p.aggiorna_brain(p.ConfermaBrain(gettone=ap["gettone"]))
    controllo("aggiornamento di un archivio non attivo: la statica di QUEL archivio si riscrive",
              ag.get("ok") is True and statica2.read_text(encoding="utf-8") == p._pagina_statica(base2), ag.get("errore"))
    controllo("aggiornamento di un archivio non attivo: la statica dell'archivio attivo resta com'era",
              (statica_attiva.read_text(encoding="utf-8") if statica_attiva.is_file() else None) == prima_attiva)

    # ----- 8. cambio di archivio attivo: la statica esportata del nuovo attivo si riscrive -----
    statica2.write_text("vecchio2", encoding="utf-8")
    sw = p._salva_radice(str(base2))
    p._NUCLEO_API = None
    controllo("cambio di archivio attivo: la statica esportata del nuovo attivo si riscrive",
              sw.get("ok") is True and statica2.read_text(encoding="utf-8") == p._pagina_statica(), sw.get("errore"))

    # ----- 9. scrittura atomica: un errore a meta' lascia intatta la pagina precedente -----
    prima_bytes = statica2.read_bytes()
    with patch.object(p.os, "replace", side_effect=OSError("disco pieno")):
        e3 = p.pagina_esporta()
    controllo("esporta: un errore di scrittura risponde ok:false e lascia intatta la pagina precedente",
              e3.get("ok") is False and statica2.read_bytes() == prima_bytes, str(e3)[:120])
    controllo("esporta: nessun file .tmp lasciato in output/",
              not list((base2 / "output").glob("costellazione.html.*.tmp")))
    testo_statica = statica2.read_text(encoding="utf-8")
    controllo("statica: ricerca e chat chiamano percorsi relativi (../api/...) come il servizio che la pubblica",
              "'../api/cerca'" in testo_statica and "'../api/chiedi'" in testo_statica)

print(f"\nstatica: {sum(esiti)}/{len(esiti)}")
sys.exit(0 if all(esiti) else 1)
