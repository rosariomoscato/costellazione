"""Backend della scheda Costellazione: rotte montate su /api/plugins/costellazione/.

- GET  /stato   : il plugin e' vivo? Da dove viene la configurazione?
- POST /cerca   : ricerca semantica con il nucleo di Costellazione.
- POST /chiedi  : una domanda al modello **configurato in Hermes**, senza chiavi nostre: recupero
                  col nucleo, risposta con citazioni [n], fonti restituite insieme alla risposta.
- GET  /app     : una pagina HTML servita dal backend (prova del giorno zero, tenuta come esempio).

Il contesto dell'host lo prende dal pacchetto del plugin, che lo conserva in `CTX`:
questo file viene caricato per percorso e non puo' importare relativamente da lì.
"""
from __future__ import annotations

import base64
import hashlib
import json
import importlib.util
from functools import lru_cache
import os
import re
import sys
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import unquote, urlsplit

from fastapi import APIRouter
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse
from pydantic import BaseModel

router = APIRouter()
QUI = Path(__file__).resolve().parent
VERSIONE = "0.1.0"


def _ctx():
    """Il contesto dell'host conservato da __init__.register(ctx), trovato per percorso."""
    iniziale = str(QUI.parent / "__init__.py")
    for modulo in list(sys.modules.values()):
        if getattr(modulo, "__file__", None) and str(Path(modulo.__file__)) == iniziale:
            return getattr(modulo, "CTX", None)
    return None


class Domanda(BaseModel):
    domanda: str


class Ragionamento(BaseModel):
    ragionamento: str = ""   # "none" = Veloce; "" = l'impostazione di Hermes (Ragionata)


def _primo_avvio(api):
    return (not getattr(api.configurazione, 'cartella', None)
            and not os.environ.get('COSTELLAZIONE_RADICE')
            and not os.path.lexists(_file_configurazione())
            and not os.path.lexists(api.radice))


@router.post("/impostazioni/demo")
def prova_demo():
    """Solo una nuova installazione locale. Nessuna destinazione fornita dal client."""
    global _NUCLEO_API
    import json
    import tempfile
    import shutil

    with _PAGINA_SERRATURA, _MAPPA_SERRATURA:
        if _MAPPA['stato'] == 'in_corso' or not _primo_avvio(_api_nucleo()):
            return dict(ok=False, errore='Demo non disponibile / Demo unavailable')
        origine = QUI.parent / 'demo' / 'astronomy'
        copia = None
        try:
            note = list(origine.glob('*/*.md'))
            if not note or any(n.resolve().parent.parent != origine or not n.is_file() for n in note):
                return dict(ok=False, errore='Demo incompleta / Incomplete sample data')
            copia = Path(tempfile.mkdtemp(prefix='astronomy-', dir=_casa()))
            for nota in note:
                dest = copia / nota.relative_to(origine)
                dest.parent.mkdir(exist_ok=True)
                shutil.copyfile(nota, dest)
            # Pubblica solo dopo la chiusura, senza sostituire un TOML creato nel frattempo.
            with tempfile.TemporaryDirectory(dir=_casa(), ignore_cleanup_errors=True) as tmp:
                pronto = Path(tmp) / 'demo.toml'
                with pronto.open('x', encoding='utf-8') as f:
                    f.write('cartella = ' + json.dumps(copia.as_posix(), ensure_ascii=False) + '\ncollezione = "astronomy"\n')
                    f.flush()
                    os.fsync(f.fileno())
                if os.name == 'nt':
                    pronto.rename(_file_configurazione())
                else:
                    os.link(pronto, _file_configurazione())
        except OSError as exc:
            if copia is not None:
                shutil.rmtree(copia, ignore_errors=True)
            return dict(ok=False, errore=str(exc))
        _NUCLEO_API = None
        _PAGINA.update(firma=None, html=None)
        _MAPPA.update(stato='ferma', dati=None, errore=None, fatto=0, totale=0)
        return dict(ok=True, cartella=str(copia))


@router.get("/stato")
def stato():
    api = _api_nucleo()
    cfg = api.configurazione
    return {
        "ok": True, "versione": VERSIONE, "fase": "1", "modello_host": _ctx() is not None,
        "configurazione": {
            "cartella": str(api.radice), "sorgente": cfg.sorgente, "file": cfg.percorso,
            "avvisi": cfg.avvisi, "primo_avvio": _primo_avvio(api),
            "collezione": api.opzione("SB_QMD_COLLEZIONE"),
            "qmd_url": api.opzione("SB_QMD_URL"),
            "passaggi": api.opzione("SB_CHIEDI_PASSAGGI"),
            "max_token": api.opzione("SB_CHIEDI_MAX_TOKEN"),
        },
    }


@router.post("/chiedi")
def chiedi(d: Domanda):
    """La chat del second brain dentro il plugin: recupero con il nucleo (stesso della costellazione),
    risposta con citazioni [n] dal modello di Hermes, e le fonti restituite insieme alla risposta."""
    try:
        api = _api_nucleo()
        domanda = d.domanda.strip()[:300]
        prepara = api.prepara_chat(domanda)
        if not prepara["passaggi"]:
            return {"ok": True, "risposta": "La knowledge base non copre questa domanda.", "fonti": [],
                    "modello": None, "provider": None, "tempo_recupero": prepara["tempo_recupero"]}
        pezzi, info = [], {}
        inizio = time.time()
        for tipo, dato in api.flusso_chat(api.messaggi_chat(domanda, prepara["passaggi"]),
                                          int(api.opzione("SB_CHIEDI_MAX_TOKEN") or 900)):
            if tipo == "pezzo":
                pezzi.append(dato)
            else:
                info = dato or {}
        _nucleo().pagina.annota(api, f"scheda · recupero {prepara['tempo_recupero']} s · totale {time.time() - inizio:.1f} s"
                                  f" · via {info.get('via')} · modello {info.get('modello')} · {len(''.join(pezzi))} caratteri")
        return {
            "ok": True,
            "risposta": "".join(pezzi),
            "fonti": [{"n": p["n"], "titolo": p["titolo"], "id": p["id"], "percorso": p["percorso"]} for p in prepara["passaggi"]],
            "modello": info.get("modello"),
            "provider": info.get("provider"),
            "tempo_recupero": prepara["tempo_recupero"],
        }
    except Exception as e:  # mai un traceback verso il browser
        return {"ok": False, "errore": f"{type(e).__name__}: {getattr(e, 'messaggio', e)}"[:300]}


_NUCLEO_API = None


def _casa():
    """La casa di Hermes, dalla posizione del plugin installato (``HERMES_HOME/plugins/costellazione/dashboard``).
    Non dalla variabile d'ambiente: nei processi figli dell'host puo' mancare o puntare altrove (visto il
    20/12/2026: una dashboard isolata con un HERMES_HOME temporaneo ha scritto il file di configurazione nella
    casa vera)."""
    return QUI.parents[2]


def _file_configurazione():
    return _casa() / "costellazione.toml"


def _nucleo():
    """Il nucleo (costellazione_core) sta in ``lib/``, accanto a questo file.

    In percorso si mette **solo** ``lib/``: la radice del plugin contiene ``tools.py``, che messa in
    ``sys.path`` oscurerebbe il pacchetto ``tools`` di Hermes e romperebbe i suoi import."""
    radice_lib = str(QUI.parent / "lib")
    if radice_lib not in sys.path:
        sys.path.insert(0, radice_lib)
    import costellazione_core

    return costellazione_core


def _api_nucleo():
    """Una sola istanza del nucleo, dal modulo di avvio condiviso con gli strumenti (``avvio.crea_api``):
    file ``costellazione.toml`` nella casa di Hermes, altrimenti l'ambiente, altrimenti ``~/second-brain``;
    segreti nel ``.env`` di Hermes; modello quello configurato in Hermes. La scheda ha un bottone
    "Rileggi la configurazione" che butta questa istanza."""
    global _NUCLEO_API
    if _NUCLEO_API is None:
        _NUCLEO_API = _nucleo().avvio.crea_api(casa=_casa())
    return _NUCLEO_API


@router.post("/ricarica")
def ricarica():
    """Butta l'istanza del nucleo: la chiamata successiva rilegge la configurazione."""
    global _NUCLEO_API
    _NUCLEO_API = None
    return stato()


class Ricerca(BaseModel):
    domanda: str


@router.post("/cerca")
def cerca(r: Ricerca):
    """Ricerca semantica con il nucleo di Costellazione (stessa del servizio del second brain)."""
    try:
        return _api_nucleo().cerca(r.domanda.strip()[:300])
    except Exception as e:  # mai un traceback verso il browser
        return {"ok": False, "errore": f"{type(e).__name__}: {getattr(e, 'messaggio', e)}"[:300]}


PAGINA = """<!doctype html>
<html lang="it"><head><meta charset="utf-8"><title>Costellazione</title>
<style>
  body{margin:0;background:#070b18;color:#dfe6ff;font:15px/1.5 system-ui,sans-serif}
  header{padding:14px 18px;border-bottom:1px solid #1d2748}
  h1{margin:0;font-size:17px;font-weight:600;letter-spacing:.02em}
  p{margin:4px 0 0;color:#8f9cc4;font-size:13px}
  canvas{display:block;width:100%;height:260px}
</style></head>
<body>
<header><h1>Costellazione</h1><p>Pagina servita dal backend del plugin (prova del giorno zero)</p></header>
<canvas id="cielo"></canvas>
<script>
  const c=document.getElementById('cielo'),g=c.getContext('2d');
  function disegna(){
    const dpr=window.devicePixelRatio||1,w=c.clientWidth,h=260;
    c.width=w*dpr;c.height=h*dpr;g.setTransform(dpr,0,0,dpr,0,0);
    const stelle=[[.12,.30],[.30,.62],[.48,.22],[.62,.55],[.80,.28],[.90,.66],[.40,.78]];
    g.strokeStyle='rgba(120,150,255,.55)';g.lineWidth=1;
    for(let i=0;i<stelle.length-1;i++){g.beginPath();g.moveTo(stelle[i][0]*w,stelle[i][1]*h);g.lineTo(stelle[i+1][0]*w,stelle[i+1][1]*h);g.stroke();}
    for(const [x,y] of stelle){g.beginPath();g.fillStyle='#fff';g.arc(x*w,y*h,3.2,0,6.283);g.fill();}
    requestAnimationFrame(disegna);
  }
  disegna();
</script>
</body></html>
"""


@router.get("/app")
def app():
    return HTMLResponse(PAGINA)


# ----- la costellazione: costruita in background, conservata finché le note non cambiano -----

_MAPPA = {"stato": "ferma", "fatto": 0, "totale": 0, "dati": None, "errore": None}
_MAPPA_SERRATURA = threading.Lock()


def _file_mappa():
    return _casa() / "cache" / "costellazione-mappa.json"


def _avvia_mappa(ricomincia=False):
    """Avvia la costruzione se serve. Prima guarda il risultato conservato: se la firma della cartella e'
    la stessa, lo riutilizza (la costruzione costa una ricerca per nota)."""
    api = _api_nucleo()
    mappa_mod = _nucleo().mappa
    with _MAPPA_SERRATURA:
        if _MAPPA["stato"] == "in_corso" and not ricomincia:
            return
    note = mappa_mod.elenco_note(api.radice)
    firma = mappa_mod.firma_cartella(api.radice, note)
    if not ricomincia and (_MAPPA["dati"] or {}).get("firma") == firma:
        return
    if not ricomincia:
        try:
            conservato = json.loads(_file_mappa().read_text(encoding="utf-8"))
            if conservato.get("firma") == firma and conservato.get("radice_cache") == str(api.radice):
                with _MAPPA_SERRATURA:
                    if api is not _NUCLEO_API:
                        return
                    conservato.pop("radice_cache", None)
                    _MAPPA.update(stato="pronta", dati=conservato, errore=None, fatto=len(note), totale=len(note))
                return
        except (OSError, ValueError):
            pass
    with _MAPPA_SERRATURA:
        if api is not _NUCLEO_API:
            return
        _MAPPA.update(stato="in_corso", fatto=0, totale=len(note), dati=None, errore=None)
    threading.Thread(target=_costruisci_mappa, args=(api, firma), daemon=True).start()


def _costruisci_mappa(api, firma):
    mappa_mod = _nucleo().mappa
    try:
        def progresso(fatto, totale):
            with _MAPPA_SERRATURA:
                _MAPPA.update(fatto=fatto, totale=totale)

        dati = mappa_mod.costellazione(api, api.radice, progresso=progresso)
        dati["firma"] = firma
        try:
            _file_mappa().parent.mkdir(parents=True, exist_ok=True)
            _file_mappa().write_text(json.dumps(dict(dati, radice_cache=str(api.radice)), ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass
        with _MAPPA_SERRATURA:
            _MAPPA.update(stato="pronta", dati=dati, fatto=len(dati["nodi"]), totale=len(dati["nodi"]))
    except Exception as e:
        with _MAPPA_SERRATURA:
            _MAPPA.update(stato="errore", errore=f"{type(e).__name__}: {getattr(e, 'messaggio', e)}"[:300])


@router.get("/mappa")
def mappa():
    """La costellazione: subito se e' pronta, altrimenti l'avanzamento (la scheda ripete la richiesta)."""
    try:
        _avvia_mappa()
    except Exception as e:
        return {"ok": False, "stato": "errore", "errore": f"{type(e).__name__}: {getattr(e, 'messaggio', e)}"[:300]}
    with _MAPPA_SERRATURA:
        if _MAPPA["dati"]:
            return {"ok": True, "stato": "pronta", **_MAPPA["dati"]}
        return {"ok": True, "stato": _MAPPA["stato"], "fatto": _MAPPA["fatto"], "totale": _MAPPA["totale"],
                "errore": _MAPPA["errore"]}


@router.post("/mappa/riavvia")
def mappa_riavvia():
    _avvia_mappa(ricomincia=True)
    return {"ok": True}


@router.get("/nota")
def nota(percorso: str = ""):
    """Il testo di una nota (solo dentro la cartella configurata, fino a 6000 caratteri)."""
    try:
        api = _api_nucleo()
        relativo = unquote(percorso).replace("\\", "/").strip("/")
        radice = Path(api.radice).resolve()
        bersaglio = (radice / relativo).resolve()
        if radice not in bersaglio.parents or bersaglio.suffix.lower() != ".md":
            return {"ok": False, "errore": "percorso fuori dalla cartella delle note"}
        testo = bersaglio.read_text(encoding="utf-8", errors="replace")[:6000]
        return {"ok": True, "percorso": relativo, "testo": testo}
    except Exception as e:
        return {"ok": False, "errore": f"{type(e).__name__}: {getattr(e, 'messaggio', e)}"[:300]}


# ----- installazione guidata: controlli, comandi da copiare, cartella, indicizzazione -----

class Cartella(BaseModel):
    cartella: str


class NuovoBrain(BaseModel):
    fonti: str
    destinazione: str


class ConfermaBrain(BaseModel):
    gettone: str
    intelligente: bool = False  # il gettone vincola anche il testo estratto


_importazioni = {}
_lock_import = threading.Lock()


def _conserva(dati):
    import secrets
    import time
    with _lock_import:
        while len(_importazioni) >= 16:
            _importazioni.pop(next(iter(_importazioni)))
        chiave = secrets.token_urlsafe(24)
        _importazioni[chiave] = (time.monotonic()+600, dati)
        return chiave


def _consuma(chiave, tipo):
    with _lock_import:
        fine, dati = _importazioni.pop(chiave, (0, ()))
    if not dati or fine < time.monotonic() or dati[0] != tipo:
        raise ValueError('Conferma scaduta: ripeti la selezione')
    return fine, dati[1:]


def _reinserisci(gettone, fine, dati):
    """Una conferma consumata per un ostacolo passeggero (indice occupato, mappa in costruzione) torna spendibile."""
    with _lock_import:
        if fine > time.monotonic() and len(_importazioni) < 16:
            _importazioni[gettone] = (fine, dati)


def _piano_aggiornamento(creazione, c, base):
    """L'anteprima per un archivio già creato: che cosa c'e' da aggiungere o riscrivere. Ritorna (risposta, firma)."""
    if creazione.leggi_stato(base) is None:
        raise ValueError("La destinazione contiene già una cartella Second Brain non creata da Costellazione: "
                         "scegli un'altra destinazione")
    piano = creazione.confronta(c.fonti, base)
    docs = piano['nuove'] + [m['doc'] for m in piano['modificate']]
    esistenti = creazione.contesto_esistenti(base, piano, piano['stato']) if docs else []
    risposta = dict(ok=True, modo='aggiorna', cartella=str(base), numero=len(docs), nuove=len(piano['nuove']),
                    modificate=len(piano['modificate']), manuali=piano['manuali'], invariate=piano['invariate'],
                    assenti=piano['assenti'], esclusi=sum(piano['esclusi'].values()), motivi=piano['esclusi'],
                    stima=creazione.preventivo(docs, esistenti) if docs else dict(disponibile=False, caratteri=0),
                    gettone=None)
    return risposta, piano['firma']


@router.post('/brain/anteprima')
def prepara_brain(c: NuovoBrain):
    """Una nuova importazione, oppure l'aggiornamento se la destinazione contiene già un archivio di Costellazione."""
    creazione = _modulo_installato("creazione")
    try:
        if not Path(c.fonti).is_absolute() or not Path(c.destinazione).is_absolute():
            raise ValueError('Servono due percorsi assoluti')
        esistente = Path(c.destinazione).resolve() / 'Second Brain'
        if esistente.exists():
            risposta, firma = _piano_aggiornamento(creazione, c, esistente)
            if risposta['numero']:
                risposta['gettone'] = _conserva(('aggiorna', c, firma))
            return risposta
        base, docs, motivi, firma = creazione.scansione(c.fonti, c.destinazione)
        return dict(ok=True, cartella=str(base), numero=len(docs), esclusi=sum(motivi.values()),
                    motivi=motivi, stima=creazione.preventivo(docs), gettone=_conserva(('crea', c, firma)))
    except (OSError, ValueError) as e:
        return dict(ok=False, errore=str(e)[:250])


@router.post('/brain/aggiorna')
def aggiorna_brain(c: ConfermaBrain):
    """Aggiorna un archivio creato da Costellazione: solo le fonti nuove o cambiate, mai cancellazioni.
    L'indice di ricerca non viene toccato: la risposta dice se, dopo, si puo' aggiornare o attivare, su conferma."""
    creazione = _modulo_installato("creazione")
    try:
        fine, (scelta, firma) = _consuma(c.gettone, 'aggiorna')
        base = Path(scelta.destinazione).resolve() / 'Second Brain'
        piano = creazione.confronta(scelta.fonti, base)
        if piano['firma'] != firma:
            raise ValueError('Fonti cambiate: ripeti l’anteprima')
        docs = piano['nuove'] + [m['doc'] for m in piano['modificate']]
        attiva = _api_nucleo().radice.resolve() == base
        with _MAPPA_SERRATURA:      # prima di pagare una chiamata al modello
            if attiva and _MAPPA['stato'] == 'in_corso':
                with _lock_import:   # la conferma resta valida: si puo' riprovare al termine
                    if fine > time.monotonic() and len(_importazioni) < 16:
                        _importazioni[c.gettone] = (fine, ('aggiorna', scelta, firma))
                raise ValueError('Mappa in costruzione: riprova al termine.')
        analisi = esistenti = None
        if c.intelligente:
            esistenti = creazione.contesto_esistenti(base, piano, piano['stato'])
            if not creazione.preventivo(docs, esistenti)['disponibile']:
                raise ValueError('Troppe fonti per la modalità intelligente: scegli Rapida')
            analisi = creazione.compila(docs, _api_nucleo().cliente, esistenti=esistenti)
        esito = creazione.aggiorna(base, piano, analisi, esistenti=esistenti)
        stato = creazione.leggi_stato(base) or {}
        indice = gettone_indice = None       # dopo un aggiornamento l'indice di ricerca si tocca solo su conferma
        if esito['nuove'] or esito['modificate'] or esito['temi']:
            if stato.get('collezione'):
                indice, gettone_indice = 'aggiorna', _conserva(('indice-aggiorna', base, stato['collezione']))
            else:
                indice, gettone_indice = 'attiva', _conserva(('indice', base, int(stato.get('ultimo') or 0)))
        with _PAGINA_SERRATURA:
            _PAGINA.update(firma=None, html=None)
        if attiva:
            with _MAPPA_SERRATURA:      # se nel frattempo e' partita una costruzione, sara' quella a rifarsi
                if _MAPPA['stato'] != 'in_corso':
                    _MAPPA.update(stato='ferma', dati=None, errore=None, fatto=0, totale=0)
        uso = analisi[2] if analisi else {}
        _sincronizza_statica(base)   # pagina statica gia' esportata in QUESTO archivio: si riscrive, mai far fallire
        return dict(ok=True, cartella=str(base), modo='aggiorna', **esito, indice=indice, gettone_indice=gettone_indice,
                    modello=uso.get('modello'), provider=uso.get('provider'),
                    token_in=uso.get('token_in'), token_out=uso.get('token_out'))
    except (OSError, ValueError) as e:
        return dict(ok=False, errore=str(e)[:250])


@router.post('/brain/crea')
def crea_brain(c: ConfermaBrain):
    creazione = _modulo_installato("creazione")
    try:
        _, (scelta, firma) = _consuma(c.gettone, 'crea')
        base, docs, _, ora = creazione.scansione(scelta.fonti, scelta.destinazione)
        if ora != firma:
            raise ValueError('Fonti cambiate: ripeti la selezione')
        analisi = creazione.compila(docs, _api_nucleo().cliente) if c.intelligente else None
        creazione.crea(base, docs, analisi, fonti_dir=str(scelta.fonti))
        temi = len(analisi[1]) if analisi else 0
        uso = analisi[2] if analisi else {}
        _sincronizza_statica(base)   # aggiorna la pagina statica di QUESTO archivio solo se era gia' esportata (opt-in)
        return dict(ok=True, cartella=str(base), numero=len(docs), temi=temi,
                    modello=uso.get('modello'), provider=uso.get('provider'),
                    token_in=uso.get('token_in'), token_out=uso.get('token_out'),
                    gettone=_conserva(('indice', base, len(docs)+temi)))
    except (OSError, ValueError) as e:
        return dict(ok=False, errore=str(e)[:250])


@router.post('/brain/attiva')
def attiva_brain(c: ConfermaBrain):
    """Solo su ulteriore conferma: nuova collezione, mai update/embed globale."""
    with _INDICE_SERRATURA:
        indice_occupato = _INDICE['stato'] == 'in_corso'
    if indice_occupato:
        return dict(ok=False, errore='QMD occupato: riprova al termine.')
    with _MAPPA_SERRATURA:
        mappa_occupata = _MAPPA['stato'] == 'in_corso'
    if mappa_occupata:
        return dict(ok=False, errore='Mappa in costruzione: riprova al termine.')
    return _attiva_indice(c.gettone)      # senza serrature tenute: _salva_radice ricontrolla la mappa


def _rimuovi_collezione(qmd, opzioni, nome):
    import subprocess
    try:
        subprocess.run(qmd['comando'] + ['collection', 'remove', nome], **opzioni)
        return True
    except (OSError, ValueError, subprocess.SubprocessError):
        return False


def _attiva_indice(gettone):
    """In ordine: la raccolta in QMD, poi l'archivio che la ricorda, poi la configurazione. Se un passo fallisce
    i precedenti si annullano. Un rifiuto definitivo (conferma scaduta, archivio non piu' come la conferma lo ha
    lasciato) e' detto come tale e la conferma non torna spendibile."""
    import secrets
    import subprocess
    avvio = _nucleo().avvio
    creazione = _modulo_installato("creazione")
    qmd = avvio.trova_qmd(_casa())      # prima di consumare: un QMD assente non deve spendere la conferma
    if not qmd['ok']:
        return dict(ok=False, errore='QMD non installato. Archivio conservato.')
    try:
        fine, (base, numero) = _consuma(gettone, 'indice')
    except ValueError as e:
        return dict(ok=False, errore=str(e)[:250], definitiva=True)
    dati = ('indice', base, numero)
    try:
        wiki = base/'wiki'/'documenti'
        if wiki.resolve(strict=True) != wiki or len(list(wiki.glob('*.md'))) != numero:
            raise ValueError('Archivio modificato')
        for i in range(numero):
            doc = wiki/f'doc-{i+1:03}.md'
            if doc.resolve(strict=True) != doc or not doc.is_file():
                raise ValueError('Articolo non valido')
    except (OSError, ValueError) as e:      # l'archivio non e' come la conferma lo ha lasciato: ritentare non serve
        return dict(ok=False, errore='Attivazione non completata. Archivio conservato. '+type(e).__name__, definitiva=True)
    nome = opzioni = None
    try:
        nome = 'brain-'+secrets.token_hex(6)
        cmd = qmd['comando']+['collection','add',str(base),'--name',nome,'--mask','wiki/documenti/*.md']
        opzioni = dict(env=avvio.ambiente_qmd(_api_nucleo()), cwd=_casa(),
                       capture_output=True, timeout=90, check=True)
        subprocess.run(cmd, **opzioni)
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        _reinserisci(gettone, fine, dati)
        return dict(ok=False, errore='Attivazione non completata. Archivio conservato. '+type(e).__name__)
    try:
        precedente = creazione.segna_collezione(base, nome)
    except (OSError, ValueError) as e:
        tolta = _rimuovi_collezione(qmd, opzioni, nome)      # se non si toglie, non si fa ritentare: si segnala
        if tolta:
            _reinserisci(gettone, fine, dati)
        return dict(ok=False, errore='Attivazione non completata. Archivio conservato. '+type(e).__name__
                    + ('' if tolta else f' Verifica manualmente la rimozione della collezione QMD {nome}.'))
    # La mappa può essere partita durante l'add. Se la configurazione non si salva, si torna indietro.
    try:
        esito = _salva_radice(str(base), nome)
    except Exception:
        esito = dict(ok=False, errore='Configurazione non salvata. Archivio conservato.')
    if esito['ok']:
        return dict(esito, collezione=nome)
    tolta = _rimuovi_collezione(qmd, opzioni, nome)
    verificare = '' if tolta else f' Verifica manualmente la rimozione della collezione QMD {nome}.'
    if tolta:
        try:
            creazione.ripristina_stato(base, precedente)
        except OSError:
            tolta, verificare = False, f" Verifica manualmente lo stato dell'archivio (raccolta {nome})."
    if tolta:                      # solo a annullo completo la conferma torna spendibile
        _reinserisci(gettone, fine, dati)
    return dict(ok=False, errore=esito.get('errore', 'Attivazione fallita. Archivio conservato.')+verificare)


class Collezione(BaseModel):
    collezione: str


_INDICE = {"stato": "ferma", "righe": [], "errore": None, "secondi": None, "vettori": None}
_INDICE_SERRATURA = threading.Lock()
_VERSIONI_QMD = {}


def _impostazioni():
    api = _api_nucleo()
    avvio = _nucleo().avvio
    nodo, qmd = avvio.node_info(), avvio.trova_qmd(casa=_casa())
    chiave = tuple(qmd["comando"] or [])
    if qmd["ok"] and chiave not in _VERSIONI_QMD:
        _VERSIONI_QMD[chiave] = avvio.versione_qmd(qmd)      # costa un avvio di Node: si legge una volta sola
    motore = avvio.stato_motore(api)
    motore["url"] = str(motore.get("url") or "").replace("http://", "").replace("https://", "", 1)
    with _INDICE_SERRATURA:
        indice = dict(_INDICE)
    return {
        "ok": True,
        "node": {"ok": nodo["ok"], "versione": nodo["versione"], "percorso": nodo["percorso"]},
        "qmd": {"ok": qmd["ok"], "versione": _VERSIONI_QMD.get(chiave), "origine": qmd["origine"]},
        "motore": motore,
        "collezione": api.opzione("SB_QMD_COLLEZIONE").split(",")[0].strip(),
        "ragionamento": getattr(api.cliente, "ragionamento", None) or "",
        "cartella": str(api.radice),
        "note": avvio.conta_note(api.radice),
        "file_configurazione": api.configurazione.percorso,
        "sorgente": api.configurazione.sorgente,
        "comandi": avvio.comandi_guida(str(api.radice), api.opzione("SB_QMD_COLLEZIONE").split(",")[0].strip(),
                                       qmd["ok"], motore["ok"], nodo["ok"]),
        "indice": indice,
    }


@router.get("/impostazioni")
def impostazioni():
    try:
        return _impostazioni()
    except Exception as e:
        return {"ok": False, "errore": f"{type(e).__name__}: {getattr(e, 'messaggio', e)}"[:300]}


@router.post("/impostazioni/cartella")
def imposta_cartella(c: Cartella):
    """Sceglie la cartella delle note: la controlla, la scrive nel file di configurazione (le altre chiavi
    restano) e butta l'istanza del nucleo, che alla prossima chiamata si rilegge."""
    global _NUCLEO_API
    avvio = _nucleo().avvio
    valida, dettaglio = avvio.cartella_valida(c.cartella)
    if not valida:
        return {"ok": False, "errore": dettaglio}
    radice = Path(dettaglio).resolve()
    if (radice.name.casefold() in ('raw', 'wiki') and
            all((radice.parent / n).is_dir() for n in ('raw', 'wiki'))):
        return dict(ok=False, errore=f'Seleziona la cartella superiore / Choose parent: {radice.parent}')
    return _salva_radice(dettaglio)


def _salva_radice(dettaglio, collezione=None):
    global _NUCLEO_API
    with _PAGINA_SERRATURA, _MAPPA_SERRATURA:
        if _MAPPA["stato"] == "in_corso":
            return {"ok": False, "errore": "Mappa in costruzione: riprova al termine."}
        # Compatibile anche con un gateway che conserva in memoria il vecchio writer TOML.
        valori = {"cartella": Path(dettaglio).as_posix()}
        if collezione:
            valori["collezione"] = collezione
        percorso = _nucleo().config.scrivi(valori, percorso=_file_configurazione())
        _NUCLEO_API = None
        _PAGINA.update(firma=None, html=None)
        _MAPPA.update(stato="ferma", dati=None, errore=None, fatto=0, totale=0)
    _sincronizza_statica()   # la radice attiva e' cambiata: la pagina statica gia' esportata si riscrive con i dati nuovi
    return {"ok": True, "file": str(percorso), "cartella": dettaglio}


@router.post("/impostazioni/collezione")
def imposta_collezione(c: Collezione):
    global _NUCLEO_API
    import re

    nome = c.collezione.strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", nome):
        return {"ok": False, "errore": "nome della collezione non valido: lettere, numeri, - e _"}
    percorso = _nucleo().config.scrivi({"collezione": nome}, percorso=_file_configurazione())
    _NUCLEO_API = None
    return {"ok": True, "file": str(percorso), "collezione": nome}


@router.get("/preferenze")
def preferenze():
    """Le preferenze della chat, in fretta (``/impostazioni`` interroga anche Node e QMD, e puo' essere lenta)."""
    try:
        api = _api_nucleo()
        return {"ok": True, "ragionamento": getattr(api.cliente, "ragionamento", None) or ""}
    except Exception as e:
        return {"ok": False, "errore": f"{type(e).__name__}: {getattr(e, 'messaggio', e)}"[:300]}


@router.post("/preferenze/ragionamento")
def imposta_ragionamento(r: Ragionamento):
    """L'interruttore della chat: "Veloce" (ragionamento spento, ``none``) o "Ragionata" (stringa vuota: vale
    l'impostazione di Hermes). La scelta si scrive nel file di configurazione, le altre righe restano, e la
    prossima chiamata rilegge il nucleo: vale per la scheda, per la pagina grande e per gli strumenti dell'agente."""
    global _NUCLEO_API
    ok, esito = _nucleo().config.imposta_ragionamento(r.ragionamento, percorso=_file_configurazione())
    if not ok:
        return {"ok": False, "errore": esito}
    _NUCLEO_API = None
    return {"ok": True, "ragionamento": (r.ragionamento or "").strip().lower(), "file": str(_file_configurazione())}


@router.post("/indicizza")
def indicizza():
    """Aggiorna l'indice (e i vettori, se servono) in background: l'output arriva riga per riga da /indicizza."""
    with _INDICE_SERRATURA:
        if _INDICE["stato"] == "in_corso":
            return {"ok": True, "stato": "in_corso"}
        _INDICE.update(stato="in_corso", righe=[], errore=None, secondi=None, vettori=None)
    threading.Thread(target=_indice_lavoro, daemon=True).start()
    return {"ok": True, "stato": "in_corso"}


def _indice_lavoro(vettori=True):
    try:
        api = _api_nucleo()
        avvio = _modulo_installato("avvio")     # dal file: il gateway ricarica dashboard/ ma non lib/
        qmd = avvio.trova_qmd(casa=_casa())
        if not qmd["ok"]:
            raise RuntimeError("QMD non trovato: installalo con i comandi qui sopra, poi ripremi Indicizza")

        def riga(testo):
            with _INDICE_SERRATURA:
                _INDICE["righe"] = (_INDICE["righe"] + [testo])[-80:]

        esito = avvio.aggiorna_indice(qmd, avvio.ambiente_qmd(api), riga=riga,
                                      cartella_lavoro=(_casa() / "tools" / "qmd") if qmd["locale"] else None, vettori=vettori)
        with _INDICE_SERRATURA:
            _INDICE.update(stato="pronta" if esito["ok"] else "errore",
                           errore=None if esito["ok"] else f"qmd e' terminato con codice {esito['codice']}",
                           secondi=esito.get("secondi"), vettori=esito.get("vettori"))
        if esito["ok"]:
            _sincronizza_statica()   # indice completato ok: la pagina statica gia' esportata si riscrive
    except Exception as e:
        with _INDICE_SERRATURA:
            _INDICE.update(stato="errore", errore=f"{type(e).__name__}: {getattr(e, 'messaggio', e)}"[:300])


@router.post("/brain/indice")
def indice_brain(c: ConfermaBrain):
    """Su conferma esplicita aggiorna l'indice di ricerca di un archivio attivato: solo ``qmd update`` (tutte le
    raccolte registrate), mai i vettori. Lavoro in background: l'esito arriva da ``GET /indicizza``."""
    import re
    import subprocess
    with _INDICE_SERRATURA:
        occupato = _INDICE["stato"] == "in_corso"
    if occupato:
        return dict(ok=False, errore="Indice occupato: riprova al termine.")
    try:
        fine, (base, nome) = _consuma(c.gettone, "indice-aggiorna")
    except ValueError as e:
        return dict(ok=False, errore=str(e)[:250], definitiva=True)      # scaduta: ritentare non serve
    dati = ("indice-aggiorna", base, nome)
    avvio = _nucleo().avvio
    qmd = avvio.trova_qmd(_casa())
    if not qmd["ok"]:
        _reinserisci(c.gettone, fine, dati)
        return dict(ok=False, errore="QMD non installato: indice non aggiornato.")
    try:
        r = subprocess.run(qmd["comando"] + ["collection", "list"], capture_output=True, text=True, errors="replace",
                           timeout=60, check=False, env=avvio.ambiente_qmd(_api_nucleo()), cwd=_casa())
        elenco = (r.stdout or "") + (r.stderr or "")
    except (OSError, subprocess.SubprocessError):
        _reinserisci(c.gettone, fine, dati)
        return dict(ok=False, errore="QMD non risponde: indice non aggiornato. Riprova.")
    letto = r.returncode == 0 and ("Collections" in elenco or "No collections found" in elenco)
    if not letto:      # elenco non letto: sulla raccolta non si conclude nulla
        _reinserisci(c.gettone, fine, dati)
        return dict(ok=False, errore="QMD non risponde: indice non aggiornato. Riprova.")
    if not re.search(r"(?m)^\s*" + re.escape(nome) + r"\s*\(", elenco):      # la raccolta dell'archivio non c'e' piu'
        stato = _modulo_installato("creazione").leggi_stato(base) or {}
        return dict(ok=False, errore="La raccolta QMD di questo archivio non c'e' piu': aggiungila di nuovo.", attiva=True,
                    gettone=_conserva(("indice", base, int(stato.get("ultimo") or 0))))
    with _INDICE_SERRATURA:
        if _INDICE["stato"] == "in_corso":        # partito mentre QMD rispondeva
            _reinserisci(c.gettone, fine, dati)
            return dict(ok=False, errore="Indice occupato: riprova al termine.")
        _INDICE.update(stato="in_corso", righe=[], errore=None, secondi=None, vettori=None)
    threading.Thread(target=_indice_lavoro, kwargs={"vettori": False}, daemon=True).start()
    return dict(ok=True, stato="in_corso")


_SPIA_SERRATURA = threading.Lock()
_SPIA = {"chiave": None, "scadenza": 0, "vettori": None}


def _leggi_spia(api):
    """Una sonda per configurazione, anche in caso di errore. Mai bloccare i lavori."""
    import sqlite3
    import subprocess

    if api.configurazione.sorgente not in ("file", "ambiente") or not api.radice.is_dir():
        return None
    avvio = _nucleo().avvio
    try:
        env = avvio.ambiente_qmd(api)
    except (OSError, ValueError):
        return None
    home = env.get("USERPROFILE" if sys.platform == "win32" else "HOME") or Path.home()
    cache = Path(env.get("XDG_CACHE_HOME") or Path(home) / ".cache")
    indice = Path(env.get("INDEX_PATH") or cache / "qmd" / "index.sqlite")
    if not indice.is_absolute() or not indice.is_file():
        return None  # non far creare un indice vuoto al CLI
    with _SPIA_SERRATURA:
        try:
            wal = indice.with_name(indice.name + "-wal")
            chiave = (api, api.radice, api.opzione("SB_QMD_COLLEZIONE"), api.opzione("SB_QMD_AMBIENTE"),
                      indice, indice.stat().st_mtime_ns, wal.stat().st_mtime_ns if wal.is_file() else None)
        except OSError:
            return None
        if chiave == _SPIA["chiave"] and time.monotonic() < _SPIA["scadenza"]:
            return _SPIA["vettori"]
        try:
            vettori = _spia_qmd(api, env, indice)
        except (OSError, ValueError, sqlite3.Error, subprocess.SubprocessError):
            vettori = None
        _SPIA.update(chiave=chiave, scadenza=time.monotonic() + 60, vettori=vettori)
        return vettori


def _spia_qmd(api, env, indice):
    import subprocess

    qmd = _nucleo().avvio.trova_qmd(casa=_casa())
    if not qmd["ok"]:
        return None
    r = subprocess.run(qmd["comando"] + ["status"], capture_output=True, text=True,
                       encoding="utf-8", timeout=6, check=False, env={**env, "INDEX_PATH": str(indice)})
    if r.returncode != 0:
        return None
    testo = re.sub(r"\x1b\[[0-9;]*m", "", r.stdout)
    documenti, separatore, raccolte = testo.partition("\nCollections\n")
    percorsi = re.findall(r"(?m)^Index: (.+)$", documenti)
    if len(percorsi) != 1 or Path(percorsi[0]) != indice:
        return None
    if not separatore or not re.search(r"(?m)^QMD Status$", documenti):
        return None
    contatori = re.search(r"(?m)^Documents\n  Total: +([1-9]\d*) files indexed\n  Vectors: +(\d+) embedded$", documenti)
    if not contatori:
        return None
    conteggi = {}
    for nome in api.opzione("SB_QMD_COLLEZIONE").split(","):
        if not re.fullmatch(r"[\w.-]+", nome):
            return None
        n = re.escape(nome)
        blocchi = re.findall(rf"(?m)^  {n} \(qmd://{n}/\)\n    Pattern: +.+\n    Files: +([1-9]\d*) \(updated .+\)$", raccolte)
        if len(blocchi) != 1 or int(blocchi[0]) > int(contatori[1]):
            return None
        conteggi[nome] = int(blocchi[0])
    # QMD omette Pending a zero. Il totale e' globale, non della raccolta.
    pendenti = re.search(r"(?m)^  Pending: +[1-9]\d* need embedding(?: \(run 'qmd embed'\))?$", documenti)
    if "Pending" in documenti and not pendenti:
        return None
    mancanti = _verifica_raccolte(indice, api.radice, conteggi)
    if mancanti is None or mancanti:
        return mancanti
    if pendenti:
        return True if sum(conteggi.values()) == int(contatori[1]) else None
    return False if int(contatori[2]) > 0 else None


def _verifica_raccolte(indice, radice, conteggi):
    """Il CLI non mostra il percorso. Verificalo e conta solo gli hash attivi, senza leggere le note."""
    import sqlite3
    from contextlib import closing

    fine = time.monotonic() + 1
    with closing(sqlite3.connect(indice.as_uri() + "?mode=ro", uri=True, timeout=0.25)) as db:
        db.set_progress_handler(lambda: time.monotonic() >= fine, 1000)
        db.execute("BEGIN")
        mancanti = False
        for nome, attesi in conteggi.items():
            record = db.execute("SELECT path FROM store_collections WHERE name = ?", (nome,)).fetchone()
            if not record or not isinstance(record[0], str) or not Path(record[0]).is_absolute():
                return None
            percorso = Path(record[0]).resolve(strict=True)
            if percorso not in (radice.resolve(), (radice / "wiki").resolve()):
                return None
            totale, incompleti = db.execute("""
                SELECT COUNT(*), SUM(NOT EXISTS (
                    SELECT 1 FROM content_vectors v WHERE v.hash = d.hash
                    GROUP BY v.hash
                    HAVING COUNT(*) = MAX(v.total_chunks)
                       AND MIN(v.total_chunks) = MAX(v.total_chunks)
                       AND COUNT(v.total_chunks) = COUNT(*)
                       AND COUNT(DISTINCT v.seq) = COUNT(*)
                       AND MIN(v.seq) = 0 AND MAX(v.seq) = COUNT(*) - 1
                       AND MIN(typeof(v.seq) = 'integer') = 1
                )) FROM documents d WHERE d.collection = ? AND d.active = 1
            """, (nome,)).fetchone()
            if totale != attesi:
                return None
            mancanti |= bool(incompleti)
        return mancanti


@router.get("/indicizza")
def stato_indice():
    with _INDICE_SERRATURA:
        if _INDICE["stato"] != "ferma":
            return {"ok": True, **_INDICE}
    api = _api_nucleo()
    vettori = _leggi_spia(api)
    with _INDICE_SERRATURA:
        esito = {"ok": True, **_INDICE}
        if _INDICE["stato"] == "ferma" and api is _NUCLEO_API and vettori is not None:
            # La diagnosi non certifica il completamento di un lavoro interrotto.
            esito["vettori"] = vettori
        return esito


# ----- diagnosi del motore: CPU o GPU, documenti da ricalcolare, stima del tempo (letta da ``qmd doctor``) -----

_DIAGNOSI = {"quando": 0.0, "dati": None}
_DIAGNOSI_SERRATURA = threading.Lock()


@router.get("/diagnosi")
def diagnosi():
    """``qmd doctor`` carica il modello per il controllo e impiega anche un paio di minuti: il risultato si conserva dieci minuti."""
    import time

    with _DIAGNOSI_SERRATURA:
        if _DIAGNOSI["dati"] and time.time() - _DIAGNOSI["quando"] < 600:
            return _DIAGNOSI["dati"]
    api = _api_nucleo()
    nucleo = _nucleo()
    esito = {"ok": True, "diagnosi": nucleo.avvio.diagnosi(_nucleo().avvio.trova_qmd(_casa()), nucleo.avvio.ambiente_qmd(api))}
    with _DIAGNOSI_SERRATURA:
        _DIAGNOSI.update(quando=time.time(), dati=esito)
    return esito


# ----- la pagina grande della costellazione: il modello del second brain, con i dati del plugin -----

_PAGINA = {"firma": None, "html": None}
_PAGINA_SERRATURA = threading.Lock()
_RISCALDO = {"quando": 0.0, "principale": False}
_RISCALDO_SERRATURA = threading.Lock()


def _pagina_installata():
    return _modulo_installato("pagina")


@lru_cache(maxsize=2)
def _modulo_installato(nome):
    """Una vista per montaggio: Hermes ricarica dashboard/ ma non i moduli condivisi in lib/.
    Non ricaricare in-place il modulo usato dagli strumenti o dalle richieste già in corso.
    """
    _nucleo()  # rende disponibile il pacchetto per gli import relativi
    percorso = QUI.parent / "lib" / "costellazione_core" / (nome + ".py")
    spec = importlib.util.spec_from_file_location("costellazione_core._" + nome, percorso)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def _pagina_html():
    """Il modello (``dashboard/pagina/costellazione-modello.html``) con i dati della cartella configurata.
    Si ricostruisce solo quando cambiano numero o data delle note (la stessa firma della mappa).
    La firma comprende anche la data di modifica del modello, cosi' un modello aggiornato si riflette senza riavvio del gateway."""
    nucleo = _nucleo()
    api = _api_nucleo()
    note = nucleo.mappa.elenco_note(api.radice)
    firma = nucleo.mappa.firma_cartella(api.radice, note)
    firma = (str(api.radice), firma, (QUI / "pagina" / "costellazione-modello.html").stat().st_mtime_ns)
    with _PAGINA_SERRATURA:
        if _PAGINA["firma"] == firma and _PAGINA["html"]:
            return _PAGINA["html"]
    modello = (QUI / "pagina" / "costellazione-modello.html").read_text(encoding="utf-8")
    vista = _pagina_installata()
    testo = vista.html(modello, vista.dati(api, api.radice))
    with _PAGINA_SERRATURA:
        _PAGINA.update(firma=firma, html=testo)
    return testo


_STATICA_SERRATURA = threading.Lock()   # il file della pagina statica: scrittura atomica, un lettore non vede mai metà


def _percorso_statico(base=None):
    return (Path(base) if base else Path(_api_nucleo().radice)) / "output" / "costellazione.html"


def _pagina_statica(base=None):
    """La pagina statica esportabile: stesso modello e stessi dati del backend, senza ADATTATORE (``adattatore=False``),
    cosi' si apre da disco o da un servizio qualsiasi senza il bridge di window.parent. ``base`` e' l'archivio
    (default: la radice attiva): puo' essere un archivio diverso da quello attivo."""
    api = _api_nucleo()
    radice = Path(base) if base else api.radice
    modello = (QUI / "pagina" / "costellazione-modello.html").read_text(encoding="utf-8")
    vista = _pagina_installata()
    return vista.html(modello, vista.dati(api, radice), adattatore=False)


def _scrivi_atomico(percorso, dati):
    """File temporaneo nella stessa cartella, poi sostituzione: chi legge la pagina non vede mai un contenuto a meta'."""
    percorso = Path(percorso)
    percorso.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(percorso.parent), prefix=percorso.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(dati)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, percorso)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _sincronizza_statica(base=None):
    """Riscrive la pagina statica esportata *in quell'archivio* (default: la radice attiva), ma solo se esiste gia'
    (opt-in: mai creare file nuovi da soli). Non solleva mai: al massimo una riga nel registro del plugin."""
    try:
        percorso = _percorso_statico(base)
        if not percorso.is_file():
            return None
        with _STATICA_SERRATURA:
            dati = _pagina_statica(base).encode("utf-8")
            _scrivi_atomico(percorso, dati)
        return {"ok": True, "percorso": str(percorso), "bytes": len(dati)}
    except Exception as e:
        try:
            _pagina_installata().annota(_api_nucleo(), f"pagina statica non aggiornata: {type(e).__name__}: {e}"[:200])
        except Exception:
            pass
        return None


@router.post("/pagina/esporta")
def pagina_esporta():
    """Esporta la pagina statica in ``<radice>/output/costellazione.html`` (creando ``output/`` se serve)."""
    try:
        with _STATICA_SERRATURA:
            dati = _pagina_statica().encode("utf-8")
            percorso = _percorso_statico()
            _scrivi_atomico(percorso, dati)
        return {"ok": True, "percorso": str(percorso), "bytes": len(dati)}
    except Exception as e:  # mai un traceback verso il browser
        return {"ok": False, "errore": f"{type(e).__name__}: {getattr(e, 'messaggio', e)}"[:300]}


@router.get("/pagina")
def pagina():
    return HTMLResponse(_pagina_html())


@router.get("/pagina/stato")
def pagina_stato():
    """La pagina chiede se il servizio c'e': dentro il plugin c'e' sempre."""
    return {"ok": True}


@router.post("/pagina/riscalda")
def pagina_riscalda():
    """Scalda il motore per la prima domanda: in un processo nuovo la prima chiamata ha un avvio a freddo, e quella
    al **modello principale** e' la piu' lenta (misura di Ros: 84 s la prima domanda, 15 la seconda). Risponde subito e
    lavora in due fili (una chiamata ausiliaria alla volta per tipo): modello principale (una micro-chiamata, una volta
    per processo) e costruttore delle query + QMD (non ripete entro mezzo minuto)."""
    import time

    with _RISCALDO_SERRATURA:
        recente = time.time() - _RISCALDO["quando"] < 30
        _RISCALDO["quando"] = time.time()
        principale = not _RISCALDO["principale"]
        _RISCALDO["principale"] = True

    def principale_filo():
        try:
            api = _api_nucleo()
            if api.cliente is not None:       # il modello di Hermes; col gateway la chiamata sarebbe a pagamento
                api.cliente.completa([{"role": "user", "content": "Rispondi solo: ok"}], 8)
        except Exception:
            pass

    def motore_filo():
        try:
            api = _api_nucleo()
            try:
                api.costruisci("riscaldamento del motore di ricerca")
            except Exception:
                pass
            api.qmd({"lex": "riscaldamento", "vec": "riscaldamento del motore"})
        except Exception:
            pass

    from contextvars import copy_context
    if principale:
        threading.Thread(target=copy_context().run, args=(principale_filo,), daemon=True).start()
    if not recente:
        threading.Thread(target=copy_context().run, args=(motore_filo,), daemon=True).start()
    return {"ok": True}


def _file_note(percorso: str):
    radice = Path(_api_nucleo().radice).resolve()
    try:
        p = (radice / percorso.replace("\\", "/")).resolve()
        if radice in p.parents and p.is_file():
            return p
    except (OSError, ValueError, RuntimeError):
        pass
    return None


# ctx.rest trasporta soltanto JSON e bufferizza l'intera risposta.
MAX_FILE_DESKTOP = 4 * 1024 * 1024


class FileDesktop(BaseModel):
    percorso: str


@router.post("/pagina/file-json")
def pagina_file_json(richiesta: FileDesktop):
    relativo = richiesta.percorso.replace("\\", "/")
    if relativo.startswith("/") or ":" in relativo or ".." in relativo.split("/"):
        return {"ok": False, "errore": "file"}
    p = _file_note(relativo)
    if p is None:
        return {"ok": False, "errore": "file"}
    try:
        with p.open("rb") as f:
            dati = f.read(MAX_FILE_DESKTOP + 1)
    except OSError:
        return {"ok": False, "errore": "file"}
    if len(dati) > MAX_FILE_DESKTOP:
        return {"ok": False, "errore": "dimensione"}
    return {"ok": True, "dimensione": len(dati), "sha256": hashlib.sha256(dati).hexdigest(),
            "base64": base64.b64encode(dati).decode("ascii")}


@router.get("/pagina/file")
def pagina_file(percorso: str = ""):
    """Un file della cartella delle note (fonti, immagini): la dashboard chiede la sessione, un ``<img>`` no."""
    p = _file_note(unquote(percorso))
    if p is None:
        return {"ok": False, "errore": "file non trovato nella cartella delle note"}
    return FileResponse(str(p))


@router.post("/pagina/cerca")
def pagina_cerca(r: Ricerca):
    """Stessa ricerca di ``/cerca``; la pagina legge ``snippet`` (singolare) e ``tempo``."""
    esito = cerca(r)
    if esito.get("ok"):
        for voce in (esito.get("articoli") or []) + (esito.get("fonti") or []):
            if not voce.get("snippet") and voce.get("snippets"):
                voce["snippet"] = str(voce["snippets"]).strip()[:220]
    return esito


def _pagina_eventi(d: Domanda):
    """Il flusso della chat per la pagina: lo stesso per il flusso SSE (``/pagina/chiedi``) e per la lista
    (``/pagina/domanda``). Recupero, modello e cornice sono quelli di ``pagina.eventi_chat``."""
    api = _api_nucleo()
    massetto = int(api.opzione("SB_CHIEDI_MAX_TOKEN") or 900)
    return _pagina_installata().eventi_chat(api, d.domanda, massetto)


@router.post("/pagina/chiedi")
def pagina_chiedi(d: Domanda):
    """La chat come flusso di eventi (passaggi, pezzo…, fine), nel formato che legge la pagina."""
    return StreamingResponse(_pagina_eventi(d), media_type="text/event-stream",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


def _evento_dict(blocco):
    """Da un blocco del flusso (``event: tipo`` + ``data: JSON``, vedi ``pagina.cornice``) a ``{"tipo": ..., campi}``."""
    testa, _, resto = blocco.partition("\n")
    dato = resto.strip()
    try:
        campi = json.loads(dato[5:].strip()) if dato.startswith("data:") else {}
    except ValueError:
        campi = {"errore": dato}
    evento = {"tipo": testa.removeprefix("event:").strip()}
    evento.update(campi if isinstance(campi, dict) else {"dato": campi})
    return evento


@router.post("/pagina/domanda")
def pagina_domanda(d: Domanda):
    """La stessa chat di ``/pagina/chiedi`` in un colpo solo, per l'app Desktop: ``ctx.rest`` bufferizza e non
    legge un flusso a pezzi, quindi gli eventi arrivano in una lista (``{"tipo": ..., ...campi}``), nell'ordine
    in cui sarebbero arrivati; il bridge del plugin li ricornifica in un unico blocco SSE per la pagina."""
    try:
        return {"ok": True, "eventi": [_evento_dict(blocco) for blocco in _pagina_eventi(d)]}
    except Exception as e:  # mai un traceback verso il browser
        return {"ok": False, "errore": f"{type(e).__name__}: {getattr(e, 'messaggio', e)}"[:300]}


@router.get("/pagina/integra")
def pagina_integra():
    """La pagina grande gia' pronta (lo stesso HTML di ``/pagina``) in JSON, per l'app Desktop: ``ctx.rest``
    restituisce JSON, non HTML, e il plugin la monta in un iframe ``srcdoc`` come fa la scheda web.
    Include ``pagina_url`` (indirizzo della pagina statica esportata, o None) per il link nel browser."""
    try:
        api = _api_nucleo()
        if _primo_avvio(api):
            return {"ok": True, "primo_avvio": True}
        url = (api.valore("SB_PAGINA_URL", "") or "").strip() or None
        if not url:
            url = _pagina_url_dal_file()
        if url and not _url_pagina_valida(url):
            url = None
        return {"ok": True, "html": _pagina_html(), "pagina_url": url}
    except Exception as e:
        return {"ok": False, "errore": f"{type(e).__name__}: {getattr(e, 'messaggio', e)}"[:300]}


class PaginaUrl(BaseModel):
    pagina_url: str = ""


def _url_pagina_valida(url: str) -> bool:
    """L'indirizzo della pagina statica: http o https con un nome di macchina (o un IP), senza spazi, caratteri
    di controllo o punteggiatura da attributo HTML; niente javascript:, data: o simili. Vera validazione,
    non un prefisso: la usa anche il Desktop (``new URL``) prima di farne un link."""
    if not url or len(url) > 2048 or any(c.isspace() or ord(c) < 32 or c in '<>"`\\\'{}' for c in url):
        return False
    try:
        parti = urlsplit(url)
        ospite = parti.hostname or ""
        parti.port  # una porta non numerica solleva ValueError
    except ValueError:
        return False
    if parti.scheme not in ("http", "https") or not ospite or parti.username is not None or parti.password is not None:
        return False
    return bool(re.fullmatch(r"[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?|[0-9A-Fa-f:]+", ospite))


def _pagina_url_dal_file():
    """``pagina_url`` letta direttamente dal file di configurazione: un gateway aggiornato a caldo puo' avere in
    memoria il modulo ``config`` di prima, senza la chiave; il file vale subito."""
    try:
        import tomllib
        with open(_file_configurazione(), "rb") as f:
            valore = str(tomllib.load(f).get("pagina_url") or "").strip()
        return valore if valore and _url_pagina_valida(valore) else None
    except Exception:
        return None


@router.post("/impostazioni/pagina")
def imposta_pagina(c: PaginaUrl):
    """Scrive ``pagina_url`` nel file di configurazione (le altre chiavi restano); vuota = spenta (off)."""
    global _NUCLEO_API
    try:
        url = (c.pagina_url or "").strip()
        if url and not _url_pagina_valida(url):
            return {"ok": False, "errore": "pagina_url: serve un indirizzo http:// o https:// con il nome della macchina"}
        percorso = _nucleo().config.scrivi({"pagina_url": url}, percorso=_file_configurazione())
        _NUCLEO_API = None
        return {"ok": True, "pagina_url": url or None, "file": str(percorso)}
    except Exception as e:
        return {"ok": False, "errore": f"{type(e).__name__}: {getattr(e, 'messaggio', e)}"[:300]}
