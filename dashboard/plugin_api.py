"""Backend della scheda Costellazione: rotte montate su /api/plugins/costellazione/.

Giorno zero. Tre rotte:
- GET  /stato   : il plugin e' vivo?
- POST /chiedi  : una domanda al modello **configurato in Hermes**, senza chiavi nostre
                  (prova dell'incognita A: ctx.llm.complete).
- GET  /app     : una pagina HTML servita dal backend (prova dell'incognita B: la pagina
                  della costellazione dentro la scheda).

Il contesto dell'host lo prende dal pacchetto del plugin, che lo conserva in `CTX`:
questo file viene caricato per percorso e non puo' importare relativamente da lì.
"""
from __future__ import annotations

import sys
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

router = APIRouter()
QUI = Path(__file__).resolve().parent
VERSIONE = "0.0.1"


def _ctx():
    """Il contesto dell'host conservato da __init__.register(ctx), trovato per percorso."""
    iniziale = str(QUI.parent / "__init__.py")
    for modulo in list(sys.modules.values()):
        if getattr(modulo, "__file__", None) and str(Path(modulo.__file__)) == iniziale:
            return getattr(modulo, "CTX", None)
    return None


class Domanda(BaseModel):
    domanda: str


@router.get("/stato")
def stato():
    return {"ok": True, "versione": VERSIONE, "fase": "giorno zero", "modello_host": _ctx() is not None}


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
        testo, info = api.cliente.completa(api.messaggi_chat(domanda, prepara["passaggi"]),
                                           int(api.opzione("SB_CHIEDI_MAX_TOKEN") or 900))
        return {
            "ok": True,
            "risposta": testo,
            "fonti": [{"n": p["n"], "titolo": p["titolo"], "id": p["id"], "percorso": p["percorso"]} for p in prepara["passaggi"]],
            "modello": info.get("modello"),
            "provider": info.get("provider"),
            "tempo_recupero": prepara["tempo_recupero"],
        }
    except Exception as e:  # mai un traceback verso il browser
        return {"ok": False, "errore": f"{type(e).__name__}: {getattr(e, 'messaggio', e)}"[:300]}


_NUCLEO_API = None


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
    """Una sola istanza del nucleo: cartella delle note e file .env dagli indicatori di Hermes."""
    global _NUCLEO_API
    if _NUCLEO_API is None:
        import os
        casa_hermes = Path(os.environ.get("HERMES_HOME") or Path.home() / ".hermes")
        radice = Path(os.environ.get("COSTELLAZIONE_RADICE") or Path.home() / "second-brain")
        _NUCLEO_API = _nucleo().Api(radice, casa_hermes / ".env")
        from costellazione_core.clienti import ClienteHermes

        _NUCLEO_API.cliente = ClienteHermes()      # costruttore di query e chat: il modello di Hermes
    return _NUCLEO_API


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
