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


MESSAGGI = lambda domanda: [  # noqa: E731
    {"role": "system", "content": "Rispondi in italiano, in due frasi al massimo."},
    {"role": "user", "content": domanda},
]


@router.post("/chiedi")
def chiedi(d: Domanda):
    """Una domanda al modello configurato in Hermes, senza chiavi nostre. Due strade, stesso motore:
    ctx.llm quando il plugin e' caricato nello stesso processo; altrimenti (host isolato, dove il file
    API viene importato da solo) il motore ausiliario di Hermes, che e' cio' che ctx.llm usa sotto il cofano."""
    ctx = _ctx()
    try:
        if ctx is not None and getattr(ctx, "llm", None) is not None:
            r = ctx.llm.complete(messages=MESSAGGI(d.domanda), max_tokens=200, purpose="costellazione.chiedi")
            return {"ok": True, "via": "ctx.llm", "risposta": getattr(r, "text", ""),
                    "modello": getattr(r, "model", None), "provider": getattr(r, "provider", None)}
        from agent.auxiliary_client import call_llm

        percorso: dict = {}
        r = call_llm(task=None, messages=MESSAGGI(d.domanda), temperature=0.3, max_tokens=200,
                     timeout=90, route_info=percorso)
        scelte = getattr(r, "choices", None)
        testo = getattr(getattr(scelte[0], "message", None), "content", None) if scelte else None
        return {"ok": True, "via": "auxiliary_client", "risposta": testo,
                "modello": getattr(r, "model", None) or percorso.get("model"), "provider": percorso.get("provider")}
    except Exception as e:  # mai un traceback verso il browser
        return {"ok": False, "errore": f"chiamata al modello fallita: {type(e).__name__}: {e}"[:300]}


_NUCLEO_API = None


def _nucleo():
    """Il nucleo (costellazione_core) sta accanto a questo file, nella radice del plugin."""
    radice_plugin = str(QUI.parent)
    if radice_plugin not in sys.path:
        sys.path.insert(0, radice_plugin)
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
