"""Strumenti di Costellazione che l'agente puo' chiamare."""
from __future__ import annotations

import json

SCHEMA_STATO = {
    "name": "costellazione_stato",
    "description": (
        "Dice come e' messa Costellazione, il secondo cervello dell'utente: se c'e' una cartella "
        "di note indicizzata, quanti articoli contiene e se il motore di ricerca risponde."
    ),
    "parameters": {"type": "object", "properties": {}, "required": []},
}


def stato(*args, **kwargs) -> str:
    """Stato del plugin, sempre in JSON (l'agente legge meglio)."""
    return json.dumps(
        {"ok": True, "fase": "giorno zero", "versione": "0.0.1", "cartella": None, "articoli": 0},
        ensure_ascii=False,
    )


def register(ctx):
    ctx.register_tool(
        name="costellazione_stato",
        toolset="costellazione",
        schema=SCHEMA_STATO,
        handler=stato,
        requires_env=[],
        emoji="✨",
    )
