"""Clienti del modello per il nucleo di Costellazione.

Un cliente ha un metodo obbligatorio: ``completa(messaggi, max_tokens, json_mode=False) -> (testo, info)``.
Il nucleo lo usa per il costruttore di query (``json_mode=True``) e per la chat. ``info`` e' un
dizionario con, quando ci sono: ``modello``, ``provider``, ``token_in``, ``token_out``, ``costo``.
Facoltativo: ``flusso(messaggi, max_tokens)``, un generatore ``('pezzo', testo)``… ``('fine', info)`` per la
risposta a pezzi (lo ha ``ClienteHermes``); senza, la chat arriva in un pezzo solo.
"""
from __future__ import annotations

# Secondi senza testo dopo i quali si rinuncia al flusso e si risponde in blocco (la chiamata in blocco ha la
# catena di riserva di Hermes). Col ragionamento acceso il primo pezzo arriva in 15-25 s: 75 lascia ampio margine.
ATTESA_PRIMO_PEZZO = 75
# Secondi massimi per il costruttore di query: di norma risponde in 2. Se la connessione al gateway resta appesa,
# Hermes aspetta il timeout e riprova: con quello di Hermes (circa 120 s) la prima domanda di Ros e' arrivata a 288 s.
# Caduto lui, il nucleo cerca con la domanda cosi' com'e' (perde in precisione, non la risposta).
ATTESA_COSTRUTTORE = 20


class ClienteHermes:
    """Il modello configurato in Hermes, senza chiavi nostre: cio' che ``ctx.llm`` usa sotto il cofano.

    Importa ``agent.auxiliary_client`` solo al momento della chiamata: fuori da Hermes questo modulo
    si importa lo stesso. Con l'isolamento ``host`` il backend del plugin gira in un processo separato
    senza ``ctx``: questa e' la strada per usare comunque il modello dell'utente.

    ``ragionamento`` (facoltativo) e' lo sforzo di ragionamento chiesto per la chat: ``none``, ``low``,
    ``medium``… Il modello principale di Hermes puo' pensare a lungo prima della prima parola (con ``glm-5.4``
    a ``medium``: quindici secondi); con ``none`` risponde subito, ma va misurato che cosa si perde.
    """

    def __init__(self, ragionamento=None):
        self.ragionamento = (ragionamento or "").strip() or None

    def _sforzo(self):
        livello = self.ragionamento
        if not livello:
            try:
                from hermes_cli.config import load_config
                livello = load_config().get("agent", {}).get("reasoning_effort")
            except (ImportError, OSError, ValueError, AttributeError):
                return None  # fuori da Hermes, lascia decidere il trasporto
        return {"effort": livello} if isinstance(livello, str) and livello else None

    def completa(self, messaggi, max_tokens, json_mode=False, scopo="chat"):
        """``scopo`` distingue le due chiamate del nucleo: ``"costruttore"`` (scrivere le sotto-query in
        JSON) e ``"chat"`` (la risposta con citazioni). Il costruttore va su un compito ausiliario di
        Hermes pensato per le riscritture di query: modello rapido, ragionamento spento, pochi secondi.
        La risposta resta sul modello principale dell'utente. ``task=None`` = modello principale."""
        from agent.auxiliary_client import call_llm

        percorso: dict = {}
        task = "memory_query_rewrite" if scopo == "costruttore" else None
        extra = {"response_format": {"type": "json_object"}} if json_mode else None
        sforzo = self._sforzo() if scopo == "chat" else None   # il costruttore ha il suo compito ausiliario
        attesa = ATTESA_COSTRUTTORE if scopo == "costruttore" else 120
        try:
            try:
                r = call_llm(task=task, messages=messaggi, temperature=0.3, max_tokens=max_tokens,
                             timeout=attesa, route_info=percorso, extra_body=extra, reasoning_config=sforzo)
            except Exception as errore:
                if not json_mode or getattr(errore, "status_code", None) not in (400, 422):
                    raise
                r = call_llm(task=task, messages=messaggi, temperature=0.3, max_tokens=max_tokens,
                             timeout=attesa, route_info=percorso)   # modello che non accetta response_format
        except Exception as e:
            if scopo != "costruttore":
                raise
            # Un costruttore guasto non deve fermare la chat: il nucleo lo salta e cerca con la domanda com'e'.
            from .api import ErroreApi

            raise ErroreApi("costruttore_irraggiungibile", f"{type(e).__name__}: {getattr(e, 'messaggio', e)}"[:200]) from e
        scelte = getattr(r, "choices", None)
        testo = getattr(getattr(scelte[0], "message", None), "content", "") if scelte else ""
        return testo, self._info(getattr(r, "model", None), percorso, getattr(r, "usage", None))

    def flusso(self, messaggi, max_tokens):
        """La risposta a pezzi con il modello principale: ``('pezzo', testo)`` man mano, ``('fine', info)``.

        ``call_llm(stream=True)`` restituisce il flusso grezzo del modello, **senza** la catena di riserva di
        Hermes (quella sta nella chiamata in blocco). Se il flusso non si apre, o finisce senza dare testo, si
        ricade sulla risposta in blocco: si perde l'effetto a pezzi, non la risposta. Lo stesso se il testo non
        arriva entro ``ATTESA_PRIMO_PEZZO`` secondi: una connessione ferma non deve tenere la pagina in attesa per
        minuti. Se il flusso si interrompe dopo aver scritto, l'errore sale a chi ascolta: una risposta a meta'
        non deve sembrare intera.
        """
        import queue
        import threading
        import time

        from agent.auxiliary_client import call_llm

        percorso: dict = {}
        stato = {"modello": None, "uso": None}
        inizio = time.monotonic()
        try:
            flusso = call_llm(task=None, messages=messaggi, temperature=0.3, max_tokens=max_tokens, timeout=120,
                              route_info=percorso, stream=True, stream_options={"include_usage": True},
                              reasoning_config=self._sforzo())
        except Exception:
            yield from self._in_blocco(messaggi, max_tokens)
            return
        # Gli adattatori Responses possono restituire direttamente una completion, non un iteratore.
        scelte = getattr(flusso, "choices", None)
        messaggio = getattr(scelte[0], "message", None) if scelte else None
        if messaggio is not None:
            testo = getattr(messaggio, "content", None)
            if not testo:
                raise ValueError("Il modello non ha restituito testo")
            yield ("pezzo", testo)
            info = self._info(getattr(flusso, "model", None), percorso, getattr(flusso, "usage", None))
            yield ("fine", dict(info, via="completa"))
            return
        coda = queue.Queue()

        def leggi():
            # Il flusso si legge in un filo: cosi' qui si puo' decidere di non aspettare oltre
            try:
                for pezzo in flusso:
                    coda.put(pezzo)
            except Exception as e:  # lo riporta a chi aspetta
                coda.put(e)
            finally:
                coda.put(None)

        threading.Thread(target=leggi, daemon=True).start()
        scritto, guasto, finito = False, None, False
        try:
            while True:
                try:
                    pezzo = coda.get(timeout=1.0)
                except queue.Empty:
                    if not scritto and time.monotonic() - inizio > ATTESA_PRIMO_PEZZO:
                        guasto = TimeoutError(f"nessun testo dal modello in {ATTESA_PRIMO_PEZZO} s")
                        break
                    continue
                if pezzo is None:
                    finito = True
                    break
                if isinstance(pezzo, Exception):
                    guasto = pezzo
                    break
                scelte = getattr(pezzo, "choices", None)
                delta = getattr(getattr(scelte[0], "delta", None), "content", None) if scelte else None
                if delta:
                    scritto = True
                    yield ("pezzo", delta)
                modello = getattr(pezzo, "model", None)
                if modello and not stato["modello"]:   # il primo che arriva (l'ultimo pezzo, quello dei token, puo' variare)
                    stato["modello"] = modello
                uso = getattr(pezzo, "usage", None)
                if uso is not None:
                    stato["uso"] = uso
        finally:
            if not finito:
                # la richiesta resta aperta dal lato del modello: la si chiude (anche se il filo la sta leggendo)
                for bersaglio in (flusso, getattr(flusso, "response", None)):
                    chiudi = getattr(bersaglio, "close", None)
                    if callable(chiudi):
                        try:
                            chiudi()
                        except Exception:
                            pass
        if not scritto:
            yield from self._in_blocco(messaggi, max_tokens)
            return
        if guasto is not None:
            raise guasto
        yield ("fine", dict(self._info(stato["modello"] or percorso.get("model"), percorso, stato["uso"]), via="flusso"))

    def _in_blocco(self, messaggi, max_tokens):
        """La stessa risposta con la chiamata in blocco (catena di riserva di Hermes), in un pezzo solo."""
        testo, info = self.completa(messaggi, max_tokens)
        yield ("pezzo", testo)
        yield ("fine", dict({k: info.get(k) for k in ("modello", "provider", "token_in", "token_out", "costo")},
                             via="blocco"))

    @staticmethod
    def _info(modello, percorso, uso):
        return {
            "modello": modello or percorso.get("model"),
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