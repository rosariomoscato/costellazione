"""Clienti del modello per il nucleo di Costellazione.

Un cliente ha un solo metodo: ``completa(messaggi, max_tokens, json_mode=False) -> (testo, info)``.
Il nucleo lo usa per il costruttore di query (``json_mode=True``) e per la chat. ``info`` e' un
dizionario con, quando ci sono: ``modello``, ``provider``, ``token_in``, ``token_out``, ``costo``.
"""
from __future__ import annotations


class ClienteHermes:
    """Il modello configurato in Hermes, senza chiavi nostre: cio' che ``ctx.llm`` usa sotto il cofano.

    Importa ``agent.auxiliary_client`` solo al momento della chiamata: fuori da Hermes questo modulo
    si importa lo stesso. Con l'isolamento ``host`` il backend del plugin gira in un processo separato
    senza ``ctx``: questa e' la strada per usare comunque il modello dell'utente.
    """

    def completa(self, messaggi, max_tokens, json_mode=False, scopo="chat"):
        """``scopo`` distingue le due chiamate del nucleo: ``"costruttore"`` (scrivere le sotto-query in
        JSON) e ``"chat"`` (la risposta con citazioni). Il costruttore va su un compito ausiliario di
        Hermes pensato per le riscritture di query: modello rapido, ragionamento spento, pochi secondi.
        La risposta resta sul modello principale dell'utente. ``task=None`` = modello principale."""
        from agent.auxiliary_client import call_llm

        percorso: dict = {}
        task = "memory_query_rewrite" if scopo == "costruttore" else None
        extra = {"response_format": {"type": "json_object"}} if json_mode else None
        try:
            r = call_llm(task=task, messages=messaggi, temperature=0.3, max_tokens=max_tokens,
                         timeout=120, route_info=percorso, extra_body=extra)
        except Exception:
            if not json_mode:
                raise
            r = call_llm(task=task, messages=messaggi, temperature=0.3, max_tokens=max_tokens,
                         timeout=120, route_info=percorso)   # modello che non accetta response_format
        scelte = getattr(r, "choices", None)
        testo = getattr(getattr(scelte[0], "message", None), "content", "") if scelte else ""
        uso = getattr(r, "usage", None)
        return testo, {
            "modello": getattr(r, "model", None) or percorso.get("model"),
            "provider": percorso.get("provider"),
            "token_in": getattr(uso, "prompt_tokens", None),
            "token_out": getattr(uso, "completion_tokens", None),
            "costo": getattr(uso, "cost", None),
        }


class ClienteFinto:
    """Per le prove: risposte fisse, nessuna rete."""

    def __init__(self, json_testo='{"lex": "effetto ELIZA test di Turing", "vec": "differenza tra ELIZA e Turing", "vicini": "", "hyde": ""}',
                 risposta="Secondo i passaggi, l'effetto ELIZA e' la tendenza a attribuire comprensione a un programma [1]."):
        self.json_testo = json_testo
        self.risposta = risposta
        self.chiamate = []

    def completa(self, messaggi, max_tokens, json_mode=False, scopo="chat"):
        self.chiamate.append({"json_mode": json_mode, "max_tokens": max_tokens, "scopo": scopo,
                              "ruoli": [m["role"] for m in messaggi]})
        if json_mode:
            return self.json_testo, {"modello": "finto", "provider": "prova"}
        return self.risposta, {"modello": "finto", "provider": "prova", "token_in": 10, "token_out": 5, "costo": 0.0}
