"""Avvio del nucleo per il plugin: una sola istanza, dalla configurazione esplicita.

Strumenti (``tools.py``) e backend della scheda (``dashboard/plugin_api.py``) chiamano lo stesso
``crea_api()``:leggono ``costellazione.toml`` (vedi ``config.py``), poi l'ambiente, poi i valori di prima.
Il modello e' quello configurato in Hermes, senza chiavi nostre (``ClienteHermes``).
"""
from __future__ import annotations

import os
from pathlib import Path

from . import config
from .api import Api


def casa_hermes():
    return Path(os.environ.get("HERMES_HOME") or Path.home() / ".hermes")


def crea_api(con_modello_hermes=True, percorsoConfigurazione=None, casa=None):
    """Costruisce il nucleo. ``api.configurazione`` conserva cartella, sorgente e avvisi del file letto.

    ``casa`` e' la casa di Hermes: il plugin la passa dalla propria posizione (``HERMES_HOME/plugins/<nome>``),
    perche' la variabile d'ambiente HERMES_HOME nei processi figli non e' affidabile."""
    casa = Path(casa) if casa else casa_hermes()
    cfg = config.carica(percorsoConfigurazione or (casa / "costellazione.toml"))
    radice = Path(cfg.cartella or os.environ.get("COSTELLAZIONE_RADICE") or Path.home() / "second-brain")
    api = Api(radice, casa / ".env", configurazione=cfg.valori)
    api.configurazione = cfg
    api.casa = casa
    if con_modello_hermes:
        from .clienti import ClienteHermes

        api.cliente = ClienteHermes()
    return api


def conta_note(radice, limite=20000):
    """Quanti file Markdown ci sono nella cartella (senza quelle nascoste, .git, node_modules)."""
    radice = Path(radice)
    if not radice.is_dir():
        return 0
    n = 0
    for p in radice.rglob("*.md"):
        parti = p.relative_to(radice).parts
        if any(x.startswith(".") or x == "node_modules" for x in parti):
            continue
        n += 1
        if n >= limite:
            break
    return n


def stato_motore(api):
    """Il motore di ricerca (QMD) risponde? Stessa sonda dello stato del servizio."""
    import time

    from .api import ErroreApi, _http

    url = api.opzione("SB_QMD_HEALTH")
    inizio = time.time()
    try:
        corpo = _http(url, timeout=4)
    except ErroreApi as e:
        return {"ok": False, "url": api.opzione("SB_QMD_URL"), "errore": e.messaggio[:160]}
    return {"ok": True, "url": api.opzione("SB_QMD_URL"), "tempo": round(time.time() - inizio, 2),
            "versione": corpo.get("version") if isinstance(corpo, dict) else None}


# ----- installazione guidata: Node, QMD, indicizzazione -----

def node_info():
    """Node 22 o superiore: dal PATH, altrimenti dall'installazione WinGet (Windows)."""
    import shutil
    import subprocess

    nodo = shutil.which("node")
    if not nodo:
        base = Path(os.environ.get("LOCALAPPDATA") or "") / "Microsoft" / "WinGet" / "Packages"
        candidati = sorted(base.glob("OpenJS.NodeJS*/node-v*/node.exe")) if base.is_dir() else []
        nodo = str(candidati[-1]) if candidati else None
    if not nodo:
        return {"ok": False, "percorso": None, "versione": None}
    try:
        versione = subprocess.run([nodo, "--version"], capture_output=True, text=True, timeout=15).stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        versione = None
    principale = int(versione[1:].split(".")[0]) if versione and versione.startswith("v") and versione[1:].split(".")[0].isdigit() else 0
    return {"ok": principale >= 22, "percorso": nodo, "versione": versione}


def trova_qmd(casa=None):
    """Con quale comando chiamare il CLI di QMD: ``qmd`` se e' sul PATH, altrimenti l'installazione locale
    nella casa di Hermes (``tools/qmd``), con il suo Node. ``casa``: la casa di Hermes, se gia' nota."""
    import shutil

    sul_path = shutil.which("qmd")
    if sul_path:
        return {"ok": True, "comando": [sul_path], "origine": "PATH", "locale": False}
    script = (Path(casa) if casa else casa_hermes()) / "tools" / "qmd" / "node_modules" / "@tobilu" / "qmd" / "dist" / "cli" / "qmd.js"
    nodo = node_info()
    if nodo["percorso"] and script.is_file():
        return {"ok": True, "comando": [nodo["percorso"], str(script)], "origine": str(script), "locale": True}
    return {"ok": False, "comando": None, "origine": None, "locale": False}


def versione_qmd(qmd):
    """La versione del CLI di QMD (per esempio ``qmd 2.9.0``), oppure None."""
    import subprocess

    if not qmd["ok"]:
        return None
    try:
        r = subprocess.run(qmd["comando"] + ["--version"], capture_output=True, text=True, timeout=60)
        testo = (r.stdout or r.stderr).strip()
        return testo.splitlines()[-1] if testo else None
    except (OSError, subprocess.SubprocessError):
        return None


def ambiente_qmd(api):
    """Le variabili d'ambiente per i processi QMD lanciati dal plugin (SB_QMD_AMBIENTE: ``VAR=VAL,VAR=VAL``)."""
    env = dict(os.environ)
    for coppia in (api.opzione("SB_QMD_AMBIENTE") or "").split(","):
        if "=" in coppia:
            k, v = coppia.split("=", 1)
            env[k.strip()] = v.strip()
    env.setdefault("LLAMA_LOG_LEVEL", "error")
    return env


def cartella_valida(percorso):
    """La cartella delle note esiste, e' una cartella con almeno un Markdown?"""
    p = Path(str(percorso or "").strip().strip('"')).expanduser()
    if not p.is_absolute() or not p.is_dir():
        return False, "la cartella non esiste"
    if conta_note(p, limite=1) < 1:
        return False, "nella cartella non c'e' nessun file Markdown"
    return True, str(p)


def comandi_guida(cartella, collezione, qmd_ok, server_ok, node_ok, piattaforma="windows"):
    """I comandi da copiare, nell'ordine, solo quelli che servono."""
    comandi = []
    if not node_ok:
        comandi.append({"titolo": "1. Installa Node 22 (o superiore), poi riapri il terminale",
                        "comando": "winget install OpenJS.NodeJS.LTS" if piattaforma == "windows" else "curl -fsSL https://fnm.vercel.app/install | bash && fnm install 22"})
    if not qmd_ok:
        comandi.append({"titolo": "2. Installa QMD", "comando": "npm install -g @tobilu/qmd"})
        comandi.append({"titolo": "3. Aggiungi la cartella delle note come collezione",
                        "comando": f'qmd collection add "{cartella}" --name {collezione}'})
    comandi.append({"titolo": "4. Indicizza (lo puoi fare anche con il bottone qui sotto)", "comando": "qmd update && qmd embed"})
    if not server_ok:
        comandi.append({"titolo": "5. Avvia il motore (server HTTP sulla porta 8181)", "comando": "qmd mcp --http"})
    return comandi


def aggiorna_indice(qmd, env, riga=None, cartella_lavoro=None, timeout=3600):
    """``qmd update`` (e ``qmd embed`` se servono vettori), riga per riga. Ritorna ok, le ultime righe, il codice."""
    import subprocess

    def lancia(argomenti):
        processo = subprocess.Popen(qmd["comando"] + argomenti, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True, errors="replace", env=env, cwd=cartella_lavoro)
        righe = []
        for testo in processo.stdout:
            righe.append(testo.rstrip())
            if riga:
                riga(righe[-1])
        processo.wait(timeout=timeout)
        return righe, processo.returncode

    righe, codice = lancia(["update"])
    if codice == 0 and any("need vectors" in r or "qmd embed" in r for r in righe):
        if riga:
            riga("→ qmd embed: calcolo i vettori (può metterci qualche minuto)…")
        altre, codice = lancia(["embed"])
        righe += altre
    return {"ok": codice == 0, "codice": codice, "righe": righe[-60:]}
