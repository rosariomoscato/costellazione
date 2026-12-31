"""Costellazione: plugin di Hermes.

Il tuo Second Brain per documenti e note, come plugin: ricerca semantica, mappa a
costellazione e chat con citazioni. Registra gli strumenti e tiene da parte il contesto
dell'host per il backend della scheda.
"""
from __future__ import annotations

__version__ = "0.1.0"

# Il contesto dell'host (strumenti, modelli tramite ctx.llm, ...). Lo tiene qui anche il
# backend della scheda (dashboard/plugin_api.py), che viene caricato per percorso e non
# puo' importare relativamente da questo pacchetto.
CTX = None


def register(ctx):
    """Chiamato da Hermes al caricamento: registra gli strumenti del plugin."""
    global CTX
    CTX = ctx
    from . import tools

    tools.register(ctx)
