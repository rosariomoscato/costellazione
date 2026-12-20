"""Costellazione, nucleo: ricerca semantica e chat con citazioni sopra una knowledge base."""
from . import config  # noqa: F401  (configurazione esplicita: config.carica())
from . import mappa  # noqa: F401  (la costellazione: nodi e legami)
from . import avvio, pagina  # noqa: F401  (una sola istanza del nucleo per plugin e strumenti: avvio.crea_api())
from .api import (  # noqa: F401
    ESCLUSI,
    ISTRUZIONI,
    ISTRUZIONI_CHAT,
    ISTRUZIONI_SENZA_HYDE,
    LIMITE_QMD,
    PER_GRUPPO,
    PREDEFINITI,
    Api,
    ErroreApi,
    estrai_json,
    pulisci_snippet,
    pulisci_titolo,
)

__version__ = "0.1.0"
