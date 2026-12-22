"""La risposta a pezzi della chat (streaming) con il modello di Hermes.

Senza rete: ``agent.auxiliary_client`` e' sostituito da un modulo finto con un ``call_llm`` programmabile.
Uso: python tests/flusso.py
"""
import os
import sys
import tempfile
import time
import types
from pathlib import Path

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent / "lib"))   # solo lib/: la radice ha tools.py, che oscurerebbe il pacchetto tools di Hermes

import costellazione_core as nucleo  # noqa: E402
from costellazione_core.clienti import ClienteFinto, ClienteHermes  # noqa: E402

esiti = []


def controllo(nome, ok, dettaglio=""):
    esiti.append(bool(ok))
    print(f"{'OK ' if ok else 'NO '} {nome} {dettaglio}")


class Oggetto:
    """Un pezzo o una risposta del modello, come li dà l'SDK (attributi)."""

    def __init__(self, **campi):
        for k, v in campi.items():
            setattr(self, k, v)


def pezzo(testo, modello="glm-prova", uso=None):
    delta = Oggetto(content=testo) if testo is not None else None
    scelte = [Oggetto(delta=delta)] if testo is not None else []
    return Oggetto(choices=scelte, model=modello, usage=uso)


def installa_call_llm(comportamento):
    """Mette in sys.modules un ``agent.auxiliary_client`` finto: ``comportamento(stream=False, stream=True)``."""
    modulo = types.ModuleType("agent.auxiliary_client")
    modulo.call_llm = comportamento
    pacchetto = types.ModuleType("agent")
    pacchetto.__path__ = []   # pacchetto: l'import del sottomodolo non cerca su disco
    sys.modules["agent"] = pacchetto
    sys.modules["agent.auxiliary_client"] = modulo


def rimuovi_call_llm():
    sys.modules.pop("agent", None)
    sys.modules.pop("agent.auxiliary_client", None)


USO = Oggetto(prompt_tokens=120, completion_tokens=45, cost=None)
MESSAGGI = [{"role": "user", "content": "che cosa dice alfa?"}]

with tempfile.TemporaryDirectory() as cartella:
    radice = Path(cartella)
    (radice / "wiki" / "g1").mkdir(parents=True)
    (radice / "wiki" / "g1" / "alfa.md").write_text("# Alfa\n\nProva.\n", encoding="utf-8")
    env = radice / ".env"
    env.write_text("", encoding="utf-8")
    for k in list(os.environ):
        if k.startswith("SB_"):
            del os.environ[k]
    api = nucleo.Api(radice, env)

    # ----- un cliente che sa scrivere a pezzi: la chat inoltra i pezzi nell'ordine -----
    class ClienteAFrammenti(ClienteFinto):
        def flusso(self, messaggi, max_tokens):
            for t in ("Prima ", "parte. ", "Seconda parte."):
                yield ("pezzo", t)
            yield ("fine", {"modello": "a-frammenti", "provider": "prova", "token_in": 3, "token_out": 4, "costo": None})

    api.cliente = ClienteAFrammenti()
    flusso = list(api.flusso_chat(MESSAGGI, 200))
    controllo("cliente con flusso: i pezzi nell'ordine, poi fine",
              [t for t, _ in flusso] == ["pezzo", "pezzo", "pezzo", "fine"]
              and "".join(d for t, d in flusso if t == "pezzo") == "Prima parte. Seconda parte.", f"| {flusso}")

    # ----- ClienteHermes.flusso, con call_llm finto -----

    # 1) il flusso funziona: pezzi, modello, conteggio dei token dall'ultimo pezzo
    chiamate = []

    def call_llm_1(**kw):
        chiamate.append(kw)
        if kw.get("stream"):
            return iter([pezzo("Secondo ", modello="glm-5.4"), pezzo("i passaggi"), pezzo(None, uso=USO)])
        raise AssertionError("la chiamata in blocco non doveva servire")

    installa_call_llm(call_llm_1)
    api.cliente = ClienteHermes()
    flusso = list(api.flusso_chat(MESSAGGI, 300))
    controllo("flusso di Hermes: pezzi nell'ordine e fine con modello e token",
              [t for t, _ in flusso] == ["pezzo", "pezzo", "fine"]
              and flusso[2][1] == {"modello": "glm-5.4", "provider": None, "token_in": 120, "token_out": 45, "costo": None, "via": "flusso"},
              f"| {flusso}")
    controllo("flusso di Hermes: la chiamata e' in streaming, sul modello principale",
              chiamate[0].get("stream") is True and chiamate[0].get("task") is None
              and chiamate[0].get("stream_options") == {"include_usage": True} and chiamate[0].get("max_tokens") == 300,
              f"| {sorted(chiamate[0])}")

    # 2) il flusso non si apre: si ricade sulla chiamata in blocco
    def call_llm_2(**kw):
        if kw.get("stream"):
            raise RuntimeError("connessione rifiutata")
        return Oggetto(model="glm-di-riserva", choices=[Oggetto(message=Oggetto(content="Risposta in blocco."))], usage=USO)

    installa_call_llm(call_llm_2)
    api.cliente = ClienteHermes()
    flusso = list(api.flusso_chat(MESSAGGI, 300))
    controllo("il flusso non si apre: risposta in blocco dalla catena di riserva di Hermes",
              flusso == [("pezzo", "Risposta in blocco."),
                         ("fine", {"modello": "glm-di-riserva", "provider": None, "token_in": 120,
                                   "token_out": 45, "costo": None, "via": "blocco"})], f"| {flusso}")

    # 3) il flusso finisce senza testo (tutto nel ragionamento): risposta in blocco
    installa_call_llm(lambda **kw: iter([pezzo(None, uso=USO)]) if kw.get("stream")
                      else Oggetto(model="glm-blocco", choices=[Oggetto(message=Oggetto(content="Testo vero."))], usage=USO))
    api.cliente = ClienteHermes()
    flusso = list(api.flusso_chat(MESSAGGI, 300))
    controllo("il flusso finisce senza testo: risposta in blocco",
              flusso == [("pezzo", "Testo vero."),
                         ("fine", {"modello": "glm-blocco", "provider": None, "token_in": 120,
                                   "token_out": 45, "costo": None, "via": "blocco"})], f"| {flusso}")

    # 4) il flusso si interrompe dopo aver scritto: l'errore sale (una risposta a meta' non sembra intera)
    def flusso_interrotto():
        yield pezzo("Meta' della ")
        raise ConnectionResetError("connessione caduta")

    installa_call_llm(lambda **kw: flusso_interrotto() if kw.get("stream")
                      else Oggetto(model="x", choices=[Oggetto(message=Oggetto(content=""))], usage=USO))
    api.cliente = ClienteHermes()
    try:
        elenco = list(api.flusso_chat(MESSAGGI, 300))
        controllo("il flusso si interrompe dopo aver scritto: l'errore sale", False, f"| nessun errore: {elenco}")
    except ConnectionResetError:
        controllo("il flusso si interrompe dopo aver scritto: l'errore sale", True)

    # 5) il cliente finto resta a un pezzo solo (le prove di prima non cambiano)
    rimuovi_call_llm()
    api.cliente = ClienteFinto()
    flusso = list(api.flusso_chat(MESSAGGI, 300))
    controllo("il cliente senza flusso: la risposta arriva in un pezzo, come prima",
              [t for t, _ in flusso] == ["pezzo", "fine"] and flusso[0][1].startswith("Secondo i passaggi"), f"| {[t for t, _ in flusso]}")

    # 6) lo sforzo di ragionamento: solo se configurato (none, low…), solo per la chat, mai per il costruttore
    viste = []

    def call_llm_6(**kw):
        viste.append(kw)
        if kw.get("stream"):
            return iter([pezzo("Risposta ", modello="glm-5.4"), pezzo("breve.", modello="glm-5.4", uso=USO)])
        return Oggetto(model="glm-5.4", choices=[Oggetto(message=Oggetto(content='{"lex": "x", "vec": "y"}'))], usage=USO)

    installa_call_llm(call_llm_6)
    api.cliente = ClienteHermes(ragionamento=" none ")
    list(api.flusso_chat(MESSAGGI, 300))
    api.cliente.completa(MESSAGGI, 50, json_mode=True, scopo="costruttore")
    api.cliente.completa(MESSAGGI, 300, scopo="chat")
    controllo("ragionamento configurato (none): chiesto alla chat, in flusso e in blocco",
              viste[0].get("reasoning_config") == {"effort": "none"} and viste[2].get("reasoning_config") == {"effort": "none"},
              f"| {[c.get('reasoning_config') for c in viste]}")
    controllo("ragionamento configurato: il costruttore di query non ne sa nulla", viste[1].get("reasoning_config") is None)
    viste.clear()
    api.cliente = ClienteHermes()
    from unittest.mock import patch
    with patch.dict(sys.modules, {"hermes_cli.config": Oggetto(load_config=lambda: {})}):
        list(api.flusso_chat(MESSAGGI, 300))
    controllo("nessun livello configurato nel plugin o in Hermes: nessuno sforzo esplicito",
              viste[0].get("reasoning_config") is None)

    # 7) la riga ``ragionamento`` del file di configurazione arriva al cliente
    (radice / "costellazione.toml").write_text(f'cartella = "{radice.as_posix()}"\nragionamento = "low"\n', encoding="utf-8")
    rimuovi_call_llm()
    salva = dict(os.environ)
    os.environ.pop("SB_RAGIONAMENTO", None)
    try:
        api2 = nucleo.avvio.crea_api(con_modello_hermes=True, casa=radice)
    finally:
        os.environ.clear()
        os.environ.update(salva)
    controllo("file di configurazione: ``ragionamento = \"low\"`` arriva al cliente del modello",
              api2.cliente.ragionamento == "low" and api2.configurazione.valori.get("SB_RAGIONAMENTO") == "low",
              f"| {api2.cliente.ragionamento!r} {api2.configurazione.avvisi}")

    # 8) il registro sa da dove arriva la risposta: "via flusso" quando il flusso funziona
    installa_call_llm(lambda **kw: iter([pezzo("Testo ", modello="glm-5.4"), pezzo("vero.", modello="glm-5.4", uso=USO)]) if kw.get("stream")
                      else Oggetto(model="glm-5.4", choices=[Oggetto(message=Oggetto(content="x"))], usage=USO))
    api.cliente = ClienteHermes()
    flusso = list(api.flusso_chat(MESSAGGI, 300))
    controllo("il registro sa da dove arriva la risposta: via flusso", flusso[-1][0] == "fine" and flusso[-1][1].get("via") == "flusso",
              f"| {flusso[-1]}")

    # 9) il flusso che non dà testo entro ATTESA_PRIMO_PEZZO: si rinuncia, lo si chiude e si risponde in blocco
    from costellazione_core import clienti as modulo_clienti

    class FlussoMuto:
        """Un flusso che non manda nulla: la connessione e' ferma."""

        def __init__(self):
            self.chiuso = False

        def __iter__(self):
            return self

        def __next__(self):
            time.sleep(5)
            raise StopIteration

        def close(self):
            self.chiuso = True

    muto = FlussoMuto()
    installa_call_llm(lambda **kw: muto if kw.get("stream")
                      else Oggetto(model="glm-blocco", choices=[Oggetto(message=Oggetto(content="Arrivata in blocco."))], usage=USO))
    salva_attesa = modulo_clienti.ATTESA_PRIMO_PEZZO
    modulo_clienti.ATTESA_PRIMO_PEZZO = 1.0
    api.cliente = ClienteHermes()
    t0 = time.time()
    flusso = list(api.flusso_chat(MESSAGGI, 300))
    durata = time.time() - t0
    modulo_clienti.ATTESA_PRIMO_PEZZO = salva_attesa
    controllo("il flusso resta muto: dopo l'attesa massima risponde in blocco, chiude il flusso e lo dice al registro",
              flusso[0] == ("pezzo", "Arrivata in blocco.") and flusso[1][1].get("via") == "blocco"
              and 1.0 <= durata < 4.5 and muto.chiuso, f"| {durata:.1f} s, chiuso={muto.chiuso}")
    controllo("l'attesa massima predefinita lascia il tempo di pensare al modello (75 s)", salva_attesa == 75)

    # 10) l'interruttore Veloce / Ragionata: la funzione di configurazione
    from costellazione_core import config as modulo_config

    file_cfg = radice / "preferenze.toml"
    ok, esito = modulo_config.imposta_ragionamento(" NONE ", percorso=file_cfg)
    controllo("Veloce: la riga si scrive nel file (in minuscolo)", ok and file_cfg.read_text(encoding="utf-8") == 'ragionamento = "none"\n',
              f"| {ok} {esito}")
    file_cfg.write_text("passaggi = 4\n", encoding="utf-8")
    modulo_config.imposta_ragionamento("none", percorso=file_cfg)
    modulo_config.imposta_ragionamento("", percorso=file_cfg)
    controllo("Ragionata: la riga si toglie e le altre restano", file_cfg.read_text(encoding="utf-8") == "passaggi = 4\n",
              f"| {file_cfg.read_text(encoding='utf-8')!r}")
    ok, esito = modulo_config.imposta_ragionamento("molto", percorso=file_cfg)
    controllo("un valore fuori scala viene rifiutato, senza toccare il file",
              ok is False and "non valido" in esito and file_cfg.read_text(encoding="utf-8") == "passaggi = 4\n", f"| {ok} {esito}")
    (radice / "solo.toml").unlink(missing_ok=True)
    ok, esito = modulo_config.imposta_ragionamento("", percorso=radice / "solo.toml")
    controllo("Ragionata senza file: niente da scrivere, il file non nasce", ok and not (radice / "solo.toml").exists())

    # 11) il costruttore di query: tempo massimo corto, e un suo guasto non ferma la ricerca
    viste.clear()

    def call_llm_11(**kw):
        viste.append(kw)
        if kw.get("task") == "memory_query_rewrite":       # il costruttore
            raise RuntimeError("Request timed out")
        return Oggetto(model="glm-5.4", choices=[Oggetto(message=Oggetto(content="x"))], usage=USO)

    installa_call_llm(call_llm_11)
    api.cliente = ClienteHermes()
    from costellazione_core.api import ErroreApi
    try:
        api.costruisci("che cosa dice alfa?")
        costruito = "nessun errore"
    except ErroreApi as e:
        costruito = e.codice
    except Exception as e:
        costruito = f"altro: {type(e).__name__}"
    controllo("costruttore guasto: errore che il nucleo sa gestire (lo salta), non un errore qualsiasi",
              costruito == "costruttore_irraggiungibile", f"| {costruito}")
    controllo("Hermes seleziona il modello: un guasto di trasporto non ripete la stessa richiesta",
              len(viste) == 1 and viste[0].get("timeout") == 20, f"| {[c.get('timeout') for c in viste]}")
    viste.clear()
    api.cliente.completa(MESSAGGI, 300, scopo="chat")
    controllo("la chat tiene il suo tempo (120 s)", viste[0].get("timeout") == 120, f"| {viste[0].get('timeout')}")

    # Alcuni adattatori assemblano la risposta prima di restituirla, anche con stream=True.
    viste.clear()
    def completo(**kw):
        viste.append(kw)
        return Oggetto(model="test", choices=[Oggetto(message=Oggetto(content="gia pronta"))], usage=USO)
    installa_call_llm(completo)
    eventi = list(api.cliente.flusso(MESSAGGI, 300))
    controllo("risposta completa su richiesta stream: niente seconda generazione",
              len(viste) == 1 and eventi[0] == ("pezzo", "gia pronta") and eventi[-1][1]["via"] == "completa",
              f"| chiamate {len(viste)}")

    from unittest.mock import patch
    with patch.dict(sys.modules, {"hermes_cli.config": Oggetto(load_config=lambda: {"agent": {"reasoning_effort": "medium"}})}):
        viste.clear()
        list(ClienteHermes().flusso(MESSAGGI, 300))
        controllo("Ragionata inoltra il livello di Hermes anche quando il trasporto non lo eredita",
                  viste[0].get("reasoning_config") == {"effort": "medium"})
        controllo("Veloce prevale su Hermes", ClienteHermes("none")._sforzo() == {"effort": "none"})

    import threading, time
    stop = threading.Event()
    viste.clear()
    def lento(**kw):
        viste.append(kw)
        stop.wait(1)
        raise TimeoutError()
    installa_call_llm(lento)
    with patch.object(modulo_clienti, "ATTESA_COSTRUTTORE", 0.06), patch.object(api, "qmd", return_value=([], 0)) as qmd:
        inizio = time.monotonic()
        risultato = api.prepara_chat("cos'è alfa?")
        durata = time.monotonic() - inizio
        stop.set()
        controllo("riserva diretta entro un unico budget anche con SDK bloccato",
                  durata < .45 and qmd.call_args.args[0]["vec"] == "cos'è alfa?" and risultato["costruttore"] is None,
                  f"| {durata:.2f} s")

# ----- l'evento della pagina grande: i pezzi passano appena arrivano, con l'attesa in mezzo -----
# (in tests/pagina.py; qui basta il nucleo)

print(f"\nflusso: {sum(esiti)}/{len(esiti)}")
sys.exit(0 if all(esiti) else 1)