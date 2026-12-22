"""L'indice di ricerca dopo un aggiornamento: attivazione oppure aggiornamento su conferma, mai vettori,
l'archivio ricorda la sua raccolta, gli annullamenti. Casa temporanea, nessuna rete: QMD e' un comando finto."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys
import threading
import tomllib

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root / "lib"), str(root / "dashboard")]
import plugin_api as p  # noqa: E402
from costellazione_core import avvio  # noqa: E402

crea = p._modulo_installato("creazione")
esiti = []


def controllo(nome, ok, dettaglio=""):
    esiti.append(bool(ok))
    print(f"{'OK ' if ok else 'NO '} {nome} {dettaglio if dettaglio else ''}")


QMD = {"ok": True, "comando": ["qmd-finto"], "origine": "finto", "locale": False}
installato_vero = p._modulo_installato


def installato(nome):
    """Il lavoro in background rilegge il modulo dal file: qui deve vedere lo stesso doppione di QMD del test."""
    return avvio if nome == "avvio" else installato_vero(nome)

COMANDI = []          # ogni comando QMD passato a subprocess.run: senza il nome dell'eseguibile
REGISTRATE = {"wiki"}  # le raccolte che il QMD finto conosce
LANCI = []            # i lavori in background avviati da qmd (subprocess.Popen)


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
    """Il lavoro di indicizzazione: due righe, la seconda dice che mancano vettori."""

    def __init__(self, cmd, **opzioni):
        LANCI.append(cmd[1:])
        self.returncode = 0
        self.stdout = iter(["Re-indexed 2 collections\n", "5 unique hashes need vectors\n"]) if cmd[1] == "update" else iter(["Done\n"])

    def wait(self, timeout=None):
        return 0


class Subito:
    """Il thread del lavoro in background, eseguito qui sul momento."""

    def __init__(self, target, kwargs=None, daemon=None):
        target(**(kwargs or {}))

    def start(self):
        pass


with TemporaryDirectory() as tmp, patch.object(avvio, "trova_qmd", return_value=QMD), patch.object(p, "_modulo_installato", installato), \
        patch("subprocess.run", run_finto), patch("subprocess.Popen", ProcessoFinto), patch.object(threading, "Thread", Subito):
    casa = Path(tmp)
    p._casa = lambda: casa
    p._NUCLEO_API = None
    cfg = casa / "costellazione.toml"
    src, dst = casa / "fonti", casa / "archivi"
    src.mkdir(), dst.mkdir()

    def fonte(nome, testo):
        (src / nome).write_text(testo, encoding="utf8")

    def anteprima():
        return p.prepara_brain(p.NuovoBrain(fonti=str(src), destinazione=str(dst)))

    def aggiorna():
        return p.aggiorna_brain(p.ConfermaBrain(gettone=anteprima()["gettone"]))

    fonte("a.txt", "Il concerto Aurora del 9 maggio al Teatro Blu inizia alle 15.")
    a = anteprima()
    b = p.crea_brain(p.ConfermaBrain(gettone=a["gettone"]))
    assert b["ok"], b
    base = Path(b["cartella"])
    wiki = base / "wiki" / "documenti"

    # 1. Archivio mai attivato
    fonte("b.txt", "La carbonara: guanciale, pecorino e uovo.")
    r1 = aggiorna()
    controllo("archivio mai attivato: dopo l'aggiornamento si puo' aggiungere a QMD",
              r1["ok"] and r1["indice"] == "attiva" and bool(r1.get("gettone_indice")), {k: r1.get(k) for k in ("indice", "errore")})
    n0 = len(COMANDI)
    controllo("la nuova rotta rifiuta un gettone inesistente", not p.indice_brain(p.ConfermaBrain(gettone="inesistente"))["ok"])
    controllo("l'aggiornamento, da solo, non tocca QMD", len(COMANDI) == n0 and not LANCI, COMANDI[n0:])
    att = p.attiva_brain(p.ConfermaBrain(gettone=r1["gettone_indice"]))
    nome = att.get("collezione")
    controllo("attivazione dall'aggiornamento: riesce e dà il nome della raccolta", att["ok"] and nome in REGISTRATE, att)
    stato = crea.leggi_stato(base)
    controllo("l'archivio ricorda la sua raccolta QMD", bool(stato) and stato.get("collezione") == nome, stato.get("collezione") if stato else None)
    toml = tomllib.loads(cfg.read_text(encoding="utf8"))
    controllo("la configurazione registra cartella e raccolta", toml.get("collezione") == nome and bool(toml.get("cartella")), toml)
    controllo("attivazione: una raccolta nuova, nessun update e nessun vettore",
              any(c[:2] == ["collection", "add"] for c in COMANDI[n0:]) and not any(c[0] in ("update", "embed") for c in COMANDI[n0:]), COMANDI[n0:])

    # 2. Archivio attivato: aggiornamento dell'indice su conferma
    n1 = len(COMANDI)
    fonte("c.txt", "La gricia: guanciale, pecorino e pepe.")
    r2 = aggiorna()
    controllo("archivio attivato: dopo l'aggiornamento si puo' aggiornare l'indice; la raccolta resta nello stato",
              r2["ok"] and r2["indice"] == "aggiorna" and bool(r2.get("gettone_indice")) and crea.leggi_stato(base)["collezione"] == nome,
              {k: r2.get(k) for k in ("indice", "errore")})
    controllo("l'aggiornamento, da solo, non tocca QMD", len(COMANDI) == n1 and not LANCI, COMANDI[n1:])
    p._INDICE.update(stato="ferma", righe=[], errore=None, secondi=None)
    i1 = p.indice_brain(p.ConfermaBrain(gettone=r2["gettone_indice"]))
    controllo("aggiornamento dell'indice: avviato in background, solo update, mai vettori",
              i1["ok"] and LANCI == [["update"]] and p._INDICE["stato"] == "pronta", (i1, LANCI, p._INDICE["stato"]))
    controllo("se mancano vettori lo dice senza calcolarlo: resta dalla dashboard", p._INDICE.get("vettori") is True, p._INDICE)
    controllo("il gettone dell'indice e' monouso", not p.indice_brain(p.ConfermaBrain(gettone=r2["gettone_indice"]))["ok"])

    # 3. Indice occupato: rifiutato, conferma conservata
    p._INDICE["stato"] = "in_corso"
    g = p._conserva(("indice-aggiorna", base, nome))
    r = p.indice_brain(p.ConfermaBrain(gettone=g))
    controllo("indice occupato: rifiutato e la conferma resta spendibile", not r["ok"] and "occupato" in r["errore"].lower() and g in p._importazioni, r)
    p._INDICE["stato"] = "ferma"

    # 4. Raccolta scomparsa: nessun update, si puo' attivare di nuovo
    REGISTRATE.discard(nome)
    LANCI.clear()
    g = p._conserva(("indice-aggiorna", base, nome))
    r = p.indice_brain(p.ConfermaBrain(gettone=g))
    controllo("raccolta scomparsa: niente update, errore chiaro e strada per attivare",
              not r["ok"] and r.get("attiva") and bool(r.get("gettone")) and not LANCI, r)
    att2 = p.attiva_brain(p.ConfermaBrain(gettone=r["gettone"]))
    controllo("dopo la raccolta scomparsa l'attivazione riesce e l'archivio ricorda la raccolta nuova",
              att2["ok"] and crea.leggi_stato(base)["collezione"] == att2["collezione"], att2)

    # 5. Annullamento: la configurazione non si salva dopo la raccolta creata
    n2 = len(COMANDI)
    prima = crea.leggi_stato(base)
    g = p._conserva(("indice", base, prima["ultimo"]))
    with patch.object(p, "_salva_radice", return_value={"ok": False, "errore": "Mappa in costruzione: riprova al termine."}):
        r = p.attiva_brain(p.ConfermaBrain(gettone=g))
    create = [c[2] for c in COMANDI[n2:] if c[:2] == ["collection", "add"]]
    controllo("configurazione non salvata: la raccolta appena creata viene rimossa, l'archivio resta com'era, la conferma resta valida",
              not r["ok"] and len(create) == 1 and create[0] not in REGISTRATE and crea.leggi_stato(base).get("collezione") == prima.get("collezione")
              and g in p._importazioni, (r, create, REGISTRATE))
    r = p.attiva_brain(p.ConfermaBrain(gettone=g))
    controllo("ripetuto dopo l'attesa, con la stessa conferma, riesce", r["ok"], r)

    # 6. Uno stato letto da disco non e' fidato: una raccolta di forma strana si ignora
    stato = crea.leggi_stato(base)
    stato["collezione"] = "wiki; del /"
    crea._scrivi_stato(base, stato)
    letto = crea.leggi_stato(base)
    controllo("raccolta di forma strana nello stato: ignorata, lo stato resta leggibile", bool(letto) and letto["collezione"] is None, letto and letto.get("collezione"))
    stato["collezione"] = att2["collezione"]
    crea._scrivi_stato(base, stato)

    # 7. Senza novita' non c'e' niente da indicizzare: nessuna conferma
    fonte("d.txt", "La cacio e pepe: tonnarelli e pecorino.")
    r3 = aggiorna()
    vuoto = anteprima()
    controllo("con novita' c'e' la conferma per l'indice, senza novita' no",
              r3["ok"] and bool(r3.get("gettone_indice")) and vuoto["numero"] == 0 and vuoto["gettone"] is None, (r3.get("indice"), vuoto["numero"]))

    # 8. L'ordine delle scritture: raccolta, poi l'archivio che la ricorda, poi la configurazione
    visto_al_salvataggio = []

    def salva_che_guarda(dettaglio, collezione=None):
        stato_ora = crea.leggi_stato(base)
        visto_al_salvataggio.append((stato_ora.get("collezione"), collezione))
        return {"ok": True, "file": "finto", "cartella": dettaglio}

    g = p._conserva(("indice", base, crea.leggi_stato(base)["ultimo"]))
    with patch.object(p, "_salva_radice", salva_che_guarda):
        r = p.attiva_brain(p.ConfermaBrain(gettone=g))
    controllo("ordine delle scritture: quando si salva la configurazione l'archivio ricorda gia' la raccolta nuova",
              r["ok"] and visto_al_salvataggio == [(r.get("collezione"), r.get("collezione"))], (r, visto_al_salvataggio))

    # 9. Lo stato dell'archivio non si scrive: la raccolta appena creata si toglie, la conferma resta spendibile
    n3 = len(COMANDI)
    g = p._conserva(("indice", base, crea.leggi_stato(base)["ultimo"]))
    with patch.object(crea, "segna_collezione", side_effect=OSError("disco pieno")):
        r = p.attiva_brain(p.ConfermaBrain(gettone=g))
    create = [c[2] for c in COMANDI[n3:] if c[:2] == ["collection", "add"]]
    controllo("lo stato dell'archivio non si scrive: la raccolta appena creata viene rimossa e la conferma resta spendibile",
              not r["ok"] and len(create) == 1 and create[0] not in REGISTRATE and g in p._importazioni, (r, create))

    # 10. Annullo incompleto: lo stato non si ripristina, quindi nessun nuovo tentativo e l'errore lo dice
    n4 = len(COMANDI)
    g = p._conserva(("indice", base, crea.leggi_stato(base)["ultimo"]))
    scritture = []
    scrivi_vero = crea._scrivi_stato

    def scrivi_che_falla(dove, stato_):
        scritture.append(1)
        if len(scritture) == 2:        # la prima è il ricordo della raccolta, la seconda il ripristino
            raise OSError("disco pieno")
        scrivi_vero(dove, stato_)

    with patch.object(p, "_salva_radice", return_value={"ok": False, "errore": "Mappa in costruzione: riprova al termine."}), \
            patch.object(crea, "_scrivi_stato", scrivi_che_falla):
        r = p.attiva_brain(p.ConfermaBrain(gettone=g))
    create = [c[2] for c in COMANDI[n4:] if c[:2] == ["collection", "add"]]
    controllo("annullo incompleto (lo stato non torna indietro): la raccolta e' rimossa, nessun nuovo tentativo, l'errore nomina lo stato",
              not r["ok"] and create[0] not in REGISTRATE and "stato dell'archivio" in r["errore"] and g not in p._importazioni, (r, create))

    # 11. Mentre QMD risponde parte un altro lavoro; QMD non risponde; l'elenco non confonde i prefissi
    def run_occupato(cmd, **opzioni):
        r = run_finto(cmd, **opzioni)
        if cmd[1:3] == ["collection", "list"]:
            p._INDICE["stato"] = "in_corso"
        return r

    p._INDICE["stato"] = "ferma"
    REGISTRATE.clear()
    REGISTRATE.update({"wiki", "brain-1", "brain-12"})
    g = p._conserva(("indice-aggiorna", base, "brain-12"))
    LANCI.clear()
    with patch("subprocess.run", run_occupato):
        r = p.indice_brain(p.ConfermaBrain(gettone=g))
    controllo("parte un altro lavoro mentre QMD risponde: rifiutato, la conferma resta spendibile, nessun lancio",
              not r["ok"] and g in p._importazioni and not LANCI, (r, LANCI))
    p._INDICE["stato"] = "ferma"

    def run_rotto(cmd, **opzioni):
        class Rotto:
            returncode = 1
            stdout = ""
            stderr = ""

        return Rotto()

    g = p._conserva(("indice-aggiorna", base, "brain-12"))
    with patch("subprocess.run", run_rotto):
        r = p.indice_brain(p.ConfermaBrain(gettone=g))
    controllo("QMD non risponde: non si diagnostica una raccolta scomparsa, la conferma resta spendibile",
              not r["ok"] and not r.get("attiva") and "non risponde" in r["errore"].lower() and g in p._importazioni, r)
    g = p._conserva(("indice-aggiorna", base, "brain"))
    LANCI.clear()
    r = p.indice_brain(p.ConfermaBrain(gettone=g))
    controllo("l'elenco non confonde un nome con un prefisso: 'brain' non e' una raccolta, si puo' solo attivare",
              not r["ok"] and r.get("attiva") and not LANCI, r)
    g = p._conserva(("indice-aggiorna", base, "brain-12"))
    r = p.indice_brain(p.ConfermaBrain(gettone=g))
    controllo("...e 'brain-12' si aggiorna", r["ok"] and LANCI == [["update"]], (r, LANCI))
    p._INDICE["stato"] = "ferma"

    # 12. Una fonte scomparsa che torna, senza altre novita': la raccolta resta nello stato
    fonte("e.txt", "L'amatriciana: guanciale, pomodoro e pecorino.")
    piano = crea.confronta(str(src), base)
    crea.aggiorna(base, piano)
    (src / "e.txt").unlink()
    crea.aggiorna(base, crea.confronta(str(src), base))
    (src / "e.txt").write_text("L'amatriciana: guanciale, pomodoro e pecorino.", encoding="utf8")
    crea.segna_collezione(base, "brain-tenuta")
    rapporto = crea.aggiorna(base, crea.confronta(str(src), base))
    stato = crea.leggi_stato(base)
    controllo("fonte tornata senza altre novita': la raccolta resta nello stato e la scomparsa si cancella",
              rapporto["nuove"] == 0 and stato["collezione"] == "brain-tenuta" and not stato["fonti"]["e.txt"].get("assente"),
              (rapporto, stato["collezione"], stato["fonti"]["e.txt"]))

    # 13. Dal pulsante della dashboard i vettori si calcolano, e l'informazione lo dice
    p._INDICE["vettori"] = True
    LANCI.clear()
    p.indicizza()
    controllo("dalla dashboard i vettori si calcolano e l'informazione sui vettori lo riflette",
              p._INDICE["stato"] == "pronta" and p._INDICE["vettori"] is False and LANCI[-2:] == [["update"], ["embed"]], (p._INDICE, LANCI))

    # 14. Rifiuti definitivi: la conferma non torna; QMD senza nessuna raccolta; QMD incomprensibile
    p._INDICE["stato"] = "ferma"
    REGISTRATE.update({"brain-1", "brain-12"})
    g = p._conserva(("indice-aggiorna", base, "brain-12"))
    p._importazioni[g] = (0.0, p._importazioni[g][1])          # scaduta
    r = p.indice_brain(p.ConfermaBrain(gettone=g))
    controllo("conferma scaduta per l'indice: rifiuto definitivo, detto in chiaro",
              not r["ok"] and r.get("definitiva") is True and "scaduta" in r["errore"].lower() and g not in p._importazioni, r)
    n5 = len(COMANDI)
    g = p._conserva(("indice", base, 99))                       # l'archivio non e' come la conferma lo ha lasciato
    r = p.attiva_brain(p.ConfermaBrain(gettone=g))
    controllo("archivio modificato prima dell'attivazione: rifiuto definitivo, nessun comando a QMD, la conferma non torna",
              not r["ok"] and r.get("definitiva") is True and len(COMANDI) == n5 and g not in p._importazioni, r)
    g = p._conserva(("indice-aggiorna", base, "brain-12"))
    LANCI.clear()
    REGISTRATE.clear()                                          # QMD senza nessuna raccolta
    r = p.indice_brain(p.ConfermaBrain(gettone=g))
    controllo("QMD senza nessuna raccolta: lo dice (non 'non risponde') e si puo' attivare",
              not r["ok"] and r.get("attiva") and "non c'e' piu'" in r["errore"] and not LANCI, r)

    class Strano:
        returncode = 0
        stdout = "qualcos'altro"
        stderr = ""

    g = p._conserva(("indice-aggiorna", base, "brain-12"))
    with patch("subprocess.run", lambda cmd, **kw: Strano()):
        r = p.indice_brain(p.ConfermaBrain(gettone=g))
    controllo("QMD risponde in modo inatteso: 'non risponde', nessuna conclusione sulla raccolta, la conferma resta spendibile",
              not r["ok"] and not r.get("attiva") and "non risponde" in r["errore"].lower() and g in p._importazioni, r)

print(f"\nindice: {sum(esiti)}/{len(esiti)}")
sys.exit(0 if all(esiti) else 1)
