"""Strumenti di Costellazione che l'agente puo' chiamare.

Ogni strumento risponde con JSON (l'agente lo legge meglio). Gli errori diventano ``{"ok": false, "errore": ...}``
mai un traceback. Il nucleo sta in ``lib/costellazione_core`` e si raggiunge con una sola istanza
(letta dalla configurazione esplicita, vedi ``lib/costellazione_core/avvio.py``).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

QUI = Path(__file__).resolve().parent

SCHEMA_STATO = {
    "name": "costellazione_stato",
    "description": (
        "Dice com'e' messa Costellazione, il secondo cervello dell'utente: quale cartella di note sta "
        "leggendo, quante note ci sono, se il motore di ricerca (QMD) risponde e se tutto e' pronto per "
        "cercare e chiedere. Da chiamare prima di cercare, se non si sa se e' configurato."
    ),
    "parameters": {"type": "object", "properties": {}, "required": []},
}

SCHEMA_CERCA = {
    "name": "costellazione_cerca",
    "description": (
        "Cerca per significato nelle note dell'utente (il suo Second Brain indicizzato da Costellazione) e "
        "restituisce gli articoli pertinenti con titolo, percorso e frammento. Da usare quando la domanda "
        "riguarda il materiale personale dell'utente: appunti, documenti, articoli scritti da lui."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "domanda": {"type": "string", "description": "che cosa cercare, in linguaggio naturale"},
            "limite": {"type": "integer", "description": "quanti articoli al massimo restituire (predefinito 6)", "minimum": 1, "maximum": 20},
        },
        "required": ["domanda"],
    },
}

SCHEMA_CHIEDI = {
    "name": "costellazione_chiedi",
    "description": (
        "Domanda al Second Brain dell'utente: cerca le note pertinenti e risponde SOLO con cio' che sta nelle "
        "note, con citazioni [n] e l'elenco delle fonti. Da preferire a costellazione_cerca quando serve una "
        "risposta scritta con le fonti, non un elenco di articoli."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "domanda": {"type": "string", "description": "la domanda, in linguaggio naturale"},
        },
        "required": ["domanda"],
    },
}

VERSIONE = "0.1.0"
_API = None


def _api():
    global _API
    if _API is None:
        radice_lib = str(QUI / "lib")   # solo lib/: la radice del plugin ha tools.py, che oscurerebbe quello di Hermes
        if radice_lib not in sys.path:
            sys.path.insert(0, radice_lib)
        from costellazione_core import avvio

        # La casa di Hermes dalla posizione del plugin installato (HERMES_HOME/plugins/costellazione); nei test
        # dal repository si cade sull'ambiente.
        casa = QUI.parents[1] if (QUI.parents[1] / "plugins").is_dir() else None
        _API = avvio.crea_api(casa=casa)
    return _API


def _errore(e):
    return json.dumps({"ok": False, "errore": f"{type(e).__name__}: {getattr(e, 'messaggio', e)}"[:300]}, ensure_ascii=False)


def _argomenti(args, kwargs):
    """Contratto dei plugin: Hermes chiama ``handler(args)`` con ``args`` = dizionario degli argomenti in
    prima posizione (i campi extra del dispatcher vengono filtrati in base alla firma). Si accetta anche la
    forma con parole chiave, per chi chiama lo strumento dal codice."""
    a = dict(args[0]) if args and isinstance(args[0], dict) else {}
    for k in ("domanda", "limite"):
        if k in kwargs:
            a.setdefault(k, kwargs[k])
    return a


def _senza_schema(url):
    return str(url or "").replace("http://", "").replace("https://", "", 1)   # niente indirizzi interni nell'output: il guardiano di Hermes li segnala


def stato(*args, **kwargs) -> str:
    """Configurazione, numero di note e salute del motore di ricerca."""
    try:
        api = _api()
        from costellazione_core.avvio import conta_note, stato_motore

        motore = stato_motore(api)
        motore["url"] = _senza_schema(motore.get("url"))
        if not motore.get("versione"):
            motore.pop("versione", None)      # la sonda di salute di QMD non dice la versione: niente campi vuoti
        note = conta_note(api.radice)
        cfg = api.configurazione
        pronta = bool(note) and motore["ok"]
        return json.dumps({
            "ok": True, "versione": VERSIONE, "pronta": pronta,
            "configurazione": {"cartella": str(api.radice), "sorgente": cfg.sorgente, "file": cfg.percorso, "avvisi": cfg.avvisi},
            "note": note, "motore": motore,
        }, ensure_ascii=False)
    except Exception as e:
        return _errore(e)


def cerca(*args, **kwargs) -> str:
    """Ricerca per significato: articoli e fonti pertinenti, in JSON."""
    try:
        a = _argomenti(args, kwargs)
        domanda = str(a.get("domanda") or "").strip()[:300]
        if not domanda:
            return json.dumps({"ok": False, "errore": "domanda mancante"}, ensure_ascii=False)
        api = _api()
        r = api.cerca(domanda)
        limite = int(a.get("limite") or 6)
        return json.dumps({
            "ok": True, "tempo": r.get("tempo"), "sottoquery": r.get("sottoquery"),
            "articoli": r.get("articoli", [])[:limite],
        }, ensure_ascii=False)
    except Exception as e:
        return _errore(e)


def chiedi(*args, **kwargs) -> str:
    """Domanda con risposta citata: recupero col nucleo, risposta dal modello di Hermes."""
    try:
        a = _argomenti(args, kwargs)
        domanda = str(a.get("domanda") or "").strip()[:300]
        if not domanda:
            return json.dumps({"ok": False, "errore": "domanda mancante"}, ensure_ascii=False)
        api = _api()
        prepara = api.prepara_chat(domanda)
        fonti = [{"n": p["n"], "titolo": p["titolo"], "id": p["id"], "percorso": p["percorso"]} for p in prepara["passaggi"]]
        if not fonti:
            return json.dumps({"ok": True, "risposta": "La knowledge base non copre questa domanda.", "fonti": []}, ensure_ascii=False)
        testo, info = _risposta(api, domanda, prepara)
        return json.dumps({
            "ok": True, "risposta": testo, "fonti": fonti, "modello": info.get("modello"),
            "tempo_recupero": prepara["tempo_recupero"],
        }, ensure_ascii=False)
    except Exception as e:
        return _errore(e)


def _risposta(api, domanda, prepara):
    """La risposta della chat col percorso del nucleo che vale per tutti i client (Hermes, gateway, locale)."""
    pezzi, info = [], {}
    for tipo, dato in api.flusso_chat(api.messaggi_chat(domanda, prepara["passaggi"]),
                                      int(api.opzione("SB_CHIEDI_MAX_TOKEN") or 900)):
        if tipo == "pezzo":
            pezzi.append(dato)
        else:
            info = dato or {}
    return "".join(pezzi), info


def register(ctx):
    for nome, schema, handler, emoji in (
        ("costellazione_stato", SCHEMA_STATO, stato, "✨"),
        ("costellazione_cerca", SCHEMA_CERCA, cerca, "🔎"),
        ("costellazione_chiedi", SCHEMA_CHIEDI, chiedi, "💬"),
    ):
        ctx.register_tool(name=nome, toolset="costellazione", schema=schema, handler=handler, requires_env=[], emoji=emoji)
