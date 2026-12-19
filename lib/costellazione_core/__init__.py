"""Costellazione, nucleo: ricerca semantica e chat con citazioni sopra una knowledge base."""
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

__version__ = "0.0.1"
