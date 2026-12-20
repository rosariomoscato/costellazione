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


def crea_api(con_modello_hermes=True, percorsoConfigurazione=None):
    """Costruisce il nucleo. ``api.configurazione`` conserva cartella, sorgente e avvisi del file letto."""
    cfg = config.carica(percorsoConfigurazione)
    radice = Path(cfg.cartella or os.environ.get("COSTELLAZIONE_RADICE") or Path.home() / "second-brain")
    api = Api(radice, casa_hermes() / ".env", configurazione=cfg.valori)
    api.configurazione = cfg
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
