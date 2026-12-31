"""Nucleo di Costellazione: ricerca semantica e chat con citazioni sopra una knowledge base.

Estratto tale e quale da serve_static.py (il servizio del second brain di Ros) nella Fase 1 del
prodotto: stessa logica, stessi limiti, stesse protezioni. Le scelte che il servizio prende da
variabili d'ambiente e file .env restano qui; chi usa il nucleo costruisce ``Api(radice, env_file)``.

Cosa c'e' dentro:
- ``Api``: stato e operazioni (``stato``, ``riscalda``, ``cerca``, ``prepara_chat``, ``flusso_chat``);
- ``ErroreApi``: errore gia' pronto per il cliente (codice, messaggio, stato HTTP).
Il server HTTP, i file statici e le pagine NON stanno qui.
"""
from __future__ import annotations

import json
from concurrent.futures import Future
from contextvars import copy_context
import os
import re
import threading
import time
from collections import deque
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urlsplit
from urllib.request import Request, urlopen

# ---------- API della costellazione (ricerca semantica) ----------

class ErroreApi(Exception):
    """Errore gia' pronto per il cliente: codice breve, messaggio, stato HTTP."""

    def __init__(self, codice, messaggio, stato=503, http=None):
        super().__init__(messaggio)
        self.codice = codice
        self.messaggio = messaggio
        self.stato = stato
        self.http = http


PREDEFINITI = {
    "SB_QMD_URL": "http://localhost:8181/query",
    "SB_QMD_HEALTH": "http://localhost:8181/health",
    "SB_QMD_COLLEZIONE": "wiki",   # nome della collezione in QMD (il second brain di Ros usa "wiki"); separare con virgole
    # Variabili per il processo QMD quando il plugin lancia i comandi (per esempio "QMD_FORCE_CPU=1,LLAMA_LOG_LEVEL=error").
    "SB_QMD_AMBIENTE": "QMD_FORCE_CPU=1" if os.name == "nt" else "",   # su Windows il modello va sempre in CPU
    # Chat col modello di Hermes: sforzo di ragionamento per chiamata (none, low, medium…); vuoto = quello di Hermes
    "SB_RAGIONAMENTO": "",
    # Costruttore di query: modello economico, gratis nel piano gratuito di Vercel AI Gateway.
    "SB_RICERCA_BASE_URL": "https://ai-gateway.vercel.sh/v1",
    "SB_RICERCA_MODEL": "openai/gpt-5-nano,amazon/nova-lite",   # nell'ordine: il primo ha 5 richieste al minuto nel piano gratuito
    "SB_RICERCA_SFORZO": "minimal",
    "SB_RICERCA_HYDE": "0",       # 1: aggiunge il passaggio ipotetico (terza ricerca vettoriale, circa +2 s)
    "SB_RICERCHE_AL_MINUTO": "20",
    "SB_RISCALDAMENTI_AL_MINUTO": "6",
    "SB_HOST_CONSENTITI": "",   # host aggiuntivi, separati da virgole
    # Chat: stesso gateway gratuito della ricerca. Il primo modello risponde meglio, il secondo
    # entra quando il piano gratuito risponde 429 (limiti per modello).
    "SB_CHIEDI_BASE_URL": "https://ai-gateway.vercel.sh/v1",
    "SB_CHIEDI_MODEL": "google/gemini-2.5-flash,google/gemini-2.5-flash-lite",
    "SB_CHIEDI_CREDITI_URL": "https://ai-gateway.vercel.sh/v1/credits",
    "SB_CHIEDI_PASSAGGI": "6",         # passaggi messi nel prompt
    "SB_CHIEDI_CARATTERI": "1400",     # caratteri per passaggio
    "SB_CHIEDI_MAX_TOKEN": "900",
    "SB_CHIEDI_AL_MINUTO": "10",
}
MAX_DOMANDA = 300
MAX_CORPO = 4096
LIMITE_QMD = 16                # risultati chiesti a QMD, prima di scartare i file interni
PER_GRUPPO = 5                 # articoli e fonti restituiti alla pagina
ESCLUSI = re.compile(r"^(AGENTS\.md|LOG\.md|tools/|output/)|(^|/)indice[^/]*\.md$")
RIGA_VOCE = re.compile(r"^- \[\[([^|\]]+)(?:\|[^\]]*)?\]\]:\s*(.*)$")
RIGA_NOME_WIKI = re.compile(r"\[\[([^|\]/]+)/indice_wiki\|([^\]]+)\]\]")

ISTRUZIONI = (
    "Sei il costruttore di query di una knowledge base personale in italiano. Ricevi una domanda e "
    "l'elenco dei titoli degli articoli. Rispondi solo con un oggetto JSON, senza markdown, con "
    "esattamente quattro chiavi:\n"
    '"lex": da 2 a 5 termini di ricerca che nominano esattamente il concetto domandato (nomi propri, '
    "concetti del dominio), separati da spazi, senza virgolette;\n"
    '"vicini": fino a 4 titoli dell\'elenco, copiati parola per parola, strettamente collegati alla '
    "domanda; una stringa vuota se non ce ne sono;\n"
    '"vec": la domanda riformulata in una frase naturale che usa il vocabolario degli articoli;\n'
    '"hyde": un passaggio di 40-60 parole che potrebbe comparire nell\'articolo che risponde, '
    "in terza persona.\n"
    "Nomi propri e termini tecnici restano nella lingua originale."
)
ISTRUZIONI_SENZA_HYDE = (
    "Sei il costruttore di query di una knowledge base personale in italiano. Ricevi una domanda e "
    "l'elenco dei titoli degli articoli. Rispondi solo con un oggetto JSON, senza markdown, con "
    "esattamente tre chiavi:\n"
    '"lex": da 2 a 5 termini di ricerca che nominano esattamente il concetto domandato (nomi propri, '
    "concetti del dominio), separati da spazi, senza virgolette;\n"
    '"vicini": fino a 4 titoli dell\'elenco, copiati parola per parola, strettamente collegati alla '
    "domanda; una stringa vuota se non ce ne sono;\n"
    '"vec": la domanda riformulata in una frase naturale che usa il vocabolario degli articoli.\n'
    "Nomi propri e termini tecnici restano nella lingua originale."
)


ISTRUZIONI_CHAT = (
    "Sei il bibliotecario di questa knowledge base personale. Rispondi SOLO usando i passaggi forniti. "
    "Cita le fonti con [1], [2] secondo il numero dei passaggi, subito dopo l'affermazione che sostengono. "
    "Se i passaggi non bastano a rispondere, scrivi che la knowledge base non copre la domanda e indica "
    "cosa manca: non integrare con conoscenze tue. Non inventare titoli, date, nomi o citazioni. "
    "Se la domanda chiede un'azione che questa chat non può fare (creare o salvare file, PDF o documenti, "
    "inviare messaggi o email, modificare la knowledge base), non rifiutare e non dire che non è possibile: "
    "apri la risposta con la riga esatta «Questo tipo di azione viene completata in Hermes.» e poi scrivi "
    "comunque il contenuto richiesto, per esempio il testo della relazione, usando i passaggi. "
    "Massimo 8 righe, a meno che la domanda non chieda una relazione o un testo lungo: in quel caso scrivilo per intero. "
    "Testo semplice senza markdown: niente asterischi, cancelletti o elenchi puntati. Tono diretto, in italiano. "
    "Se la domanda non ha niente a che vedere con la knowledge base, dillo in una riga."
)


def _http(url, corpo=None, intestazioni=None, timeout=30):
    """POST (con corpo JSON) o GET (senza corpo); restituisce il JSON della risposta."""
    intest = {"Accept": "application/json"}
    intest.update(intestazioni or {})
    dati = None
    if corpo is not None:
        intest["Content-Type"] = "application/json"
        dati = json.dumps(corpo).encode("utf-8")
    req = Request(url, data=dati, headers=intest, method="POST" if dati is not None else "GET")
    nome = urlsplit(url).netloc
    try:
        with urlopen(req, timeout=timeout) as r:
            grezzo = r.read()
    except HTTPError as e:
        dettaglio = e.read()[:300].decode("utf-8", "replace").strip()
        raise ErroreApi("risposta_http", f"{nome} ha risposto {e.code}: {dettaglio}", 502, e.code) from e
    except (URLError, OSError, TimeoutError) as e:
        raise ErroreApi("rete", f"{nome} non raggiungibile ({e.__class__.__name__})", 503) from e
    try:
        return json.loads(grezzo.decode("utf-8"))
    except ValueError as e:
        raise ErroreApi("risposta_illeggibile", f"{nome} ha risposto senza JSON", 502) from e


def estrai_json(testo):
    """L'oggetto JSON dentro la risposta di un modello, anche fra recinzioni o con testo intorno."""
    s = str(testo or "").strip()
    inizio, fine = s.find("{"), s.rfind("}")
    if inizio < 0 or fine <= inizio:
        return None
    try:
        diz = json.loads(s[inizio:fine + 1])
    except ValueError:
        return None
    return diz if isinstance(diz, dict) else None


def pulisci_titolo(t):
    return re.sub(r"\\([_*\[\]])", r"\1", str(t or "")).strip()


def pulisci_snippet(s, massimo=240):
    """Lo snippet di QMD senza le intestazioni dei blocchi (@@) e i numeri di riga."""
    parti = []
    for riga in str(s or "").split("\n"):
        riga = riga.strip()
        if not riga or re.match(r"^\d+:\s*@@", riga):
            continue
        riga = re.sub(r"^\d+:\s?", "", riga).strip()
        if riga:
            parti.append(riga)
    testo = re.sub(r"\s+", " ", " ".join(parti)).strip()
    if re.match(r"^(-{3,}|tags:|fonti:|data_(creazione|aggiornamento):)", testo):
        return ""   # il frammento migliore sta nel frontmatter: niente da mostrare
    return testo[:massimo] + ("…" if len(testo) > massimo else "")


def _loopback(nome):
    return nome in ("127.0.0.1", "localhost", "::1")


# Anche se un SDK ignora il timeout, non accumulare thread a ogni nuova domanda.
_POSTI_QUERY = threading.BoundedSemaphore(2)


class Api:
    """Stato delle API della costellazione: segreti letti da .env, limiti, diagnostica in memoria."""

    def __init__(self, radice, env_file, configurazione=None):
        self.radice = Path(radice)
        self.env_file = Path(env_file)
        self.lock = threading.Lock()
        # Valori scelti esplicitamente dal chiamante (per esempio dal file di configurazione del
        # plugin, vedi config.py): vincono sull'ambiente e sul .env. Quando mancano, niente cambia.
        self.espliciti = {str(k): str(v) for k, v in (configurazione or {}).items() if v is not None}
        self.da_env = {}
        self.env_mtime = None
        self.istanti_ricerca = deque()
        self.istanti_riscaldamento = deque()
        self.istanti_chiedi = deque()
        self.contatori = {"ricerca": 0, "riscaldamento": 0, "chat": 0, "errori": 0}
        self.eventi = deque(maxlen=40)
        self._titoli = (None, "")
        self._credito = (0.0, None)
        # Strategia per parlare con il modello. None = comportamento storico: gateway configurato
        # via .env (SB_*_BASE_URL, SB_*_MODEL, chiave). Altrimenti un oggetto con il metodo
        # completa(messaggi, max_tokens, json_mode=False) -> (testo, info): per esempio il modello
        # di Hermes nel plugin, o un modello locale.
        self.cliente = None
        self.ricorda("avvio del servizio")

    # ----- diagnostica e segreti -----

    def ricorda(self, testo):
        with self.lock:
            self.eventi.append(time.strftime("%H:%M:%S") + " " + testo)

    def ricarica_env(self):
        try:
            mtime = self.env_file.stat().st_mtime_ns
        except OSError:
            with self.lock:
                self.da_env, self.env_mtime = {}, None
            return
        with self.lock:
            if mtime == self.env_mtime:
                return
        diz = {}
        try:
            for riga in self.env_file.read_text(encoding="utf-8", errors="replace").splitlines():
                riga = riga.strip()
                if not riga or riga.startswith("#") or "=" not in riga:
                    continue
                chiave, valore = riga.split("=", 1)
                diz[chiave.strip()] = valore.strip().strip('"').strip("'")
        except OSError:
            pass
        with self.lock:
            self.da_env, self.env_mtime = diz, mtime

    def valore(self, nome, predefinito=""):
        """Valore scelto esplicitamente, altrimenti dall'ambiente del processo, altrimenti da .env
        (ricaricato se il file cambia)."""
        if nome in self.espliciti:
            return self.espliciti[nome]
        v = os.environ.get(nome)
        if v:
            return v.strip().strip('"').strip("'")
        self.ricarica_env()
        with self.lock:
            v = self.da_env.get(nome)
        return v if v else predefinito

    def opzione(self, nome):
        return self.valore(nome, PREDEFINITI[nome])

    def chiave_ricerca(self):
        return self.valore("SB_RICERCA_API_KEY") or self.valore("AI_GATEWAY_API_KEY")

    # ----- consensi: host e origine -----

    def host_consentito(self, host):
        nome = (host or "").lower()
        if nome.startswith("["):
            nome = nome[1:nome.find("]")] if "]" in nome else nome
        elif nome.count(":") == 1:
            nome = nome.rsplit(":", 1)[0]
        extra = [x.strip().lower() for x in self.opzione("SB_HOST_CONSENTITI").split(",") if x.strip()]
        return _loopback(nome) or nome.endswith(".ts.net") or nome in extra

    def origine_consentita(self, origine):
        try:
            parti = urlsplit(origine)
            nome = (parti.hostname or "").lower()
            if parti.scheme == "http" and _loopback(nome):
                return True
            return parti.scheme == "https" and (nome.endswith(".ts.net") or nome in self._extra())
        except ValueError:
            return False

    def _extra(self):
        return [x.strip().lower() for x in self.opzione("SB_HOST_CONSENTITI").split(",") if x.strip()]

    # ----- limiti -----

    def ammesso(self, coda, massimo, finestra=60.0):
        ora = time.time()
        with self.lock:
            while coda and ora - coda[0] > finestra:
                coda.popleft()
            if len(coda) >= massimo:
                return False
            coda.append(ora)
            return True

    # ----- titoli degli articoli (vocabolario per il costruttore di query) -----

    def titoli(self):
        cartella = self.radice / "wiki"
        try:
            files = sorted(cartella.glob("*/indice_wiki.md"))
        except OSError:
            files = []
        if not files:
            return self._titoli_generici()        # cartella qualsiasi: niente struttura wiki/ e indice_wiki.md
        try:
            firma = tuple(p.stat().st_mtime_ns for p in files)
        except OSError:
            return self._titoli[1]
        if firma == self._titoli[0]:
            return self._titoli[1]
        nomi = {}
        try:
            for riga in (cartella / "indice.md").read_text(encoding="utf-8").splitlines():
                m = RIGA_NOME_WIKI.search(riga)
                if m:
                    nomi[m.group(1)] = m.group(2)
        except OSError:
            pass
        righe = []
        for p in files:
            titoli = []
            try:
                for riga in p.read_text(encoding="utf-8").splitlines():
                    m = RIGA_VOCE.match(riga.strip())
                    if m:
                        titoli.append(re.split(r"(?<=\.)\s", m.group(2).strip(), maxsplit=1)[0])
            except OSError:
                continue
            if titoli:
                righe.append(f"{nomi.get(p.parent.name, p.parent.name)}: " + " · ".join(titoli))
        elenco = "\n".join(righe)
        self._titoli = (firma, elenco)
        return elenco

    def _titoli_generici(self, massimo=600):
        """Vocabolario per il costruttore di query su una cartella qualsiasi di note Markdown.

        Ogni file e' un articolo: il titolo e' il primo ``# `` del file, altrimenti il nome del file; il gruppo
        e' la prima cartella del percorso (``note`` per i file in radice). I file interni (ESCLUSI), nascosti
        e ``node_modules`` non contano. Lo stesso elenco serve alla mappa della scheda.
        """
        radice = self.radice
        try:
            file_note = [p for p in sorted(radice.rglob("*.md"))
                         if not ESCLUSI.search(p.relative_to(radice).as_posix())
                         and not any(x.startswith(".") or x == "node_modules" for x in p.relative_to(radice).parts)]
        except OSError:
            return self._titoli[1]
        try:
            firma = tuple(p.stat().st_mtime_ns for p in file_note[:massimo])
        except OSError:
            return self._titoli[1]
        if firma == self._titoli[0]:
            return self._titoli[1]
        gruppi = {}
        for p in file_note[:massimo]:
            titolo = ""
            try:
                with open(p, encoding="utf-8", errors="replace") as fh:
                    for _ in range(40):
                        riga = fh.readline()
                        if not riga:
                            break
                        if riga.startswith("# "):
                            titolo = pulisci_titolo(riga[2:].strip())
                            break
            except OSError:
                continue
            if not titolo:
                titolo = pulisci_titolo(p.stem.replace("_", " "))
            parti = p.relative_to(radice).parts
            gruppo = parti[0] if len(parti) > 1 else "note"
            gruppi.setdefault(gruppo, []).append(titolo)
        elenco = "\n".join(f"{g}: " + " · ".join(t) for g, t in gruppi.items())
        self._titoli = (firma, elenco)
        return elenco

    # ----- costruttore di query -----

    @staticmethod
    def _chiama_modello(url, corpo, intestazioni):
        """Una chiamata al modello; se rifiuta i parametri facoltativi (400) si riprova senza."""
        try:
            return _http(url, corpo, intestazioni, timeout=15)
        except ErroreApi as e:
            if e.http != 400:
                raise
            semplice = {k: v for k, v in corpo.items() if k not in ("reasoning_effort", "response_format")}
            return _http(url, semplice, intestazioni, timeout=15)

    def costruisci(self, domanda):
        """Un solo budget di attesa per riscrittura, tentativi e avvio del client."""
        from .clienti import ATTESA_COSTRUTTORE
        fine = time.monotonic() + ATTESA_COSTRUTTORE
        if not _POSTI_QUERY.acquire(blocking=False):
            raise ErroreApi("costruttore_irraggiungibile", "riscritture già in corso")
        esito = Future()
        contesto = copy_context()

        def lavoro():
            try:
                esito.set_result(contesto.run(self._costruisci, domanda, fine))
            except Exception as errore:
                esito.set_exception(errore)
            finally:
                _POSTI_QUERY.release()

        try:
            threading.Thread(target=lavoro, daemon=True, name="costellazione-query").start()
        except RuntimeError as errore:
            _POSTI_QUERY.release()
            raise ErroreApi("costruttore_irraggiungibile", "riscrittura non avviata") from errore
        try:
            return esito.result(timeout=max(0, fine - time.monotonic()))
        except TimeoutError as errore:
            raise ErroreApi("costruttore_irraggiungibile", "tempo di riscrittura esaurito") from errore

    def _costruisci(self, domanda, fine):
        """{lex, vec, hyde} scritti da un modello economico che vede i titoli della wiki.

        I modelli si provano nell'ordine di SB_RICERCA_MODEL (separati da virgole): il piano gratuito
        del gateway limita openai/gpt-5-nano a 5 richieste al minuto, oltre si passa al successivo.
        """
        chiave = self.chiave_ricerca() or ""
        if not chiave and self.cliente is None:
            raise ErroreApi("chiave_mancante", "costruttore di query senza chiave")
        modelli = [x.strip() for x in self.opzione("SB_RICERCA_MODEL").split(",") if x.strip()] or [None]
        con_hyde = self.valore("SB_RICERCA_HYDE", "0") == "1"
        intestazioni = {"Authorization": "Bearer " + chiave}
        url = self.opzione("SB_RICERCA_BASE_URL").rstrip("/") + "/chat/completions"
        messaggi = [
            {"role": "system", "content": ISTRUZIONI if con_hyde else ISTRUZIONI_SENZA_HYDE},
            {"role": "user", "content": f"Domanda: {domanda}\n\nTitoli degli articoli:\n{self.titoli()}"},
        ]
        errori = []
        # Il client di Hermes sceglie già il modello e gestisce i propri tentativi.
        for modello in ([None] if self.cliente is not None else modelli):
            if time.monotonic() >= fine:
                break
            corpo = {
                "model": modello,
                "messages": messaggi,
                "max_tokens": 360 if con_hyde else 200,
                "reasoning_effort": self.opzione("SB_RICERCA_SFORZO"),
                "response_format": {"type": "json_object"},
            }
            try:
                if self.cliente is not None:
                    contenuto, info = self.cliente.completa(messaggi, 360 if con_hyde else 200, json_mode=True,
                                                            scopo="costruttore")
                else:
                    risposta = self._chiama_modello(url, corpo, intestazioni)
                    contenuto = ((risposta.get("choices") or [{}])[0].get("message") or {}).get("content")
                    uso = risposta.get("usage") or {}
                    info = {
                        "modello": modello,
                        "fornitore": urlsplit(url).netloc,
                        "token_in": uso.get("prompt_tokens"),
                        "token_out": uso.get("completion_tokens"),
                        "costo": uso.get("cost"),
                    }
            except ErroreApi as e:
                errori.append(f"{modello}: {e.messaggio}")
                continue
            diz = estrai_json(contenuto)
            if diz is None:
                errori.append(f"{modello}: nessun JSON nella risposta")
                continue
            sottoquery = {
                "lex": str(diz.get("lex") or "").replace('"', " ")[:300].strip(),
                "vec": re.sub(r"^\s*domanda(?:\s+\w+)?\s*:\s*", "", str(diz.get("vec") or ""), flags=re.I)[:400].strip(),
                "hyde": str(diz.get("hyde") or "")[:800].strip(),
                "vicini": " ".join(str(diz.get("vicini") or "").replace('"', " ").split())[:200],
            }
            if not (sottoquery["lex"] or sottoquery["vec"]):
                errori.append(f"{modello}: nessun termine")
                continue
            if not con_hyde:
                sottoquery["hyde"] = ""
            return sottoquery, info
        raise ErroreApi("costruttore_irraggiungibile", " | ".join(errori)[:300] or "nessun modello configurato")

    @staticmethod
    def riserva(domanda):
        """Senza modello: le parole della domanda come termini esatti e la domanda come parafrasi."""
        lessico = " ".join(p for p in re.sub(r"[^\w\s]", " ", domanda).split() if len(p) > 2)
        return {"lex": lessico[:300], "vec": domanda[:400], "hyde": "", "vicini": ""}, None

    # ----- QMD -----

    def qmd(self, sottoquery, limite=LIMITE_QMD, domanda=""):
        # L'ordine e' il peso: la prima sotto-query vale il doppio (i termini esatti del concetto domandato),
        # i titoli degli articoli collegati vengono dopo la parafrasi e costano solo una ricerca lessicale.
        voci = [{"type": "lex" if tipo == "vicini" else tipo, "query": sottoquery[tipo].strip()}
                for tipo in ("lex", "vec", "vicini", "hyde") if (sottoquery.get(tipo) or "").strip()]
        if not voci:
            raise ErroreApi("query_vuota", "nessuna sotto-query da passare al motore di ricerca", 400)
        # La domanda nella lingua di chi scrive si manda sempre come ricerca vettoriale, accanto alle
        # sotto-query costruite dal modello: quelle possono tradurla, e il modello di embedding di QMD
        # puo' non capire una lingua diversa dalla sua (visto il 31/12/2026 sul Bosgame: "maree" in
        # vettoriale dava zero risultati, "tides" li dava).
        domanda = (domanda or "").strip()[:400]
        if domanda and not any(v["type"] == "vec" and v["query"] == domanda for v in voci):
            voci.append({"type": "vec", "query": domanda})
        inizio = time.time()
        try:
            risposta = _http(self.opzione("SB_QMD_URL"),
                             {"searches": voci, "collections": self.opzione("SB_QMD_COLLEZIONE").split(","), "limit": limite, "rerank": False},
                             timeout=120)
        except ErroreApi as e:
            raise ErroreApi("qmd_irraggiungibile", "il motore di ricerca sul PC non risponde: " + e.messaggio,
                            503, e.http) from e
        return risposta.get("results") or [], round(time.time() - inizio, 2)

    @staticmethod
    def classifica(risultati):
        """Divide i risultati di QMD in articoli della wiki e note in raw/, scartando i file interni."""
        articoli, fonti = [], []
        for pos, r in enumerate(risultati, 1):
            percorso = str(r.get("file") or "")
            if percorso.startswith("qmd://"):
                percorso = percorso[len("qmd://"):]
                if "/" in percorso:                      # toglie il nome della collezione
                    percorso = percorso.split("/", 1)[1]
            percorso = unquote(percorso).replace("\\", "/")
            if not percorso.endswith(".md") or ESCLUSI.search(percorso):
                continue
            voce = {
                "pos": pos,
                "titolo": pulisci_titolo(r.get("title")),
                "percorso": percorso,
                "riga": r.get("line"),
                "snippets": pulisci_snippet(r.get("snippet")),
            }
            parti = percorso[:-3].split("/")
            if len(parti) == 3 and parti[0] == "wiki":
                voce["id"] = parti[1] + "/" + parti[2]
                voce["wiki"] = parti[1]
                articoli.append(voce)
            elif parti[0] == "raw":
                voce["id"] = percorso
                fonti.append(voce)
            elif parti[0] not in ("wiki", "raw"):
                # Cartella generica (il prodotto): ogni Markdown e' un articolo, il gruppo e' la sua cartella.
                voce["id"] = percorso[:-3]
                voce["wiki"] = parti[0] if len(parti) > 1 else ""
                articoli.append(voce)
        return articoli, fonti

    # ----- operazioni -----

    def cerca(self, domanda):
        inizio = time.time()
        try:
            sottoquery, info = self.costruisci(domanda)
        except ErroreApi as e:
            self.ricorda("costruttore di query saltato: " + e.messaggio[:200])
            sottoquery, info = self.riserva(domanda)
        risultati, tempo_qmd = self.qmd(sottoquery, domanda=domanda)
        articoli, fonti = self.classifica(risultati)
        return {
            "ok": True,
            "tempo": round(time.time() - inizio, 2),
            "qmd_tempo": tempo_qmd,
            "sottoquery": sottoquery,
            "costruttore": info,
            "articoli": articoli[:PER_GRUPPO],
            "fonti": fonti[:PER_GRUPPO],
        }

    # ----- chat sopra gli stessi passaggi -----

    def passaggi(self, articoli, fonti):
        """Legge dal disco i passaggi intorno alle righe trovate: e' il testo che vede il modello."""
        try:
            massimo_pezzi = int(self.opzione("SB_CHIEDI_PASSAGGI"))
            caratteri = int(self.opzione("SB_CHIEDI_CARATTERI"))
        except ValueError:
            massimo_pezzi, caratteri = 6, 1400
        voci, visti = [], set()
        for x in list(articoli) + list(fonti):
            if len(voci) >= massimo_pezzi:
                break
            percorso = (self.radice / str(x.get("percorso") or "")).resolve()
            if percorso in visti or not str(percorso).startswith(str(self.radice)):
                continue
            visti.add(percorso)
            try:
                righe = percorso.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            if not righe:
                continue
            try:
                centro = max(0, min(len(righe) - 1, int(x.get("riga") or 1) - 1))
            except (TypeError, ValueError):
                centro = 0
            sezione, inizio = "", max(0, centro - 10)
            for i in range(centro, -1, -1):
                if righe[i].lstrip().startswith("#"):
                    sezione = righe[i].lstrip("# ").strip()
                    inizio = i
                    break
            pezzo = "\n".join(righe[inizio:]).strip()[:caratteri]
            if len(pezzo) < 120:
                continue
            voci.append({
                "n": len(voci) + 1,
                "titolo": x.get("titolo") or percorso.stem,
                "sezione": sezione,
                "percorso": x.get("percorso"),
                "id": x.get("id"),
                "testo": pezzo,
            })
        return voci

    def prepara_chat(self, domanda):
        """Recupero identico a /api/cerca, piu' i passaggi interi pronti per il prompt."""
        inizio = time.time()
        try:
            sottoquery, info = self.costruisci(domanda)
        except ErroreApi as e:
            self.ricorda("chat: costruttore saltato: " + e.messaggio[:160])
            sottoquery, info = self.riserva(domanda)
        tempo_query = round(time.time() - inizio, 2)
        risultati, tempo_qmd = self.qmd(sottoquery, domanda=domanda)
        articoli, fonti = self.classifica(risultati)
        voci = self.passaggi(articoli, fonti)
        return {
            "domanda": domanda,
            "articoli": articoli[:PER_GRUPPO],
            "fonti": fonti[:PER_GRUPPO],
            "passaggi": voci,
            "sottoquery": sottoquery,
            "costruttore": info,
            "tempo_query": tempo_query,
            "tempo_recupero": round(time.time() - inizio, 2),
            "qmd_tempo": tempo_qmd,
        }

    @staticmethod
    def messaggi_chat(domanda, voci):
        elenco = []
        for v in voci:
            testa = f"[{v['n']}] {v['titolo']}"
            if v.get("sezione"):
                testa += " - " + v["sezione"]
            elenco.append(testa + "\n" + v["testo"])
        return [
            {"role": "system", "content": ISTRUZIONI_CHAT},
            {"role": "user", "content": "Domanda: " + domanda + "\n\nPassaggi:\n\n" + "\n\n".join(elenco)},
        ]

    def flusso_chat(self, messaggi, max_token):
        """Generatore: ('pezzo', testo) durante la risposta, ('fine', {modello, costo, token}) alla fine.

        I modelli si provano nell'ordine di SB_CHIEDI_MODEL: il piano gratuito del gateway limita
        ogni modello, e quando risponde 429 si passa al successivo senza interrompere la risposta.
        """
        chiave = self.chiave_ricerca()
        if not chiave and self.cliente is None:
            raise ErroreApi("chiave_mancante", "la chat ha bisogno della chiave del gateway nel file .env")
        if self.cliente is not None:
            flusso = getattr(self.cliente, "flusso", None)
            if flusso is not None:   # il cliente sa scrivere a pezzi (il modello di Hermes)
                yield from flusso(messaggi, max_token)
                return
            # Clienti senza flusso (il cliente finto delle prove): la risposta arriva in un pezzo.
            testo, info = self.cliente.completa(messaggi, max_token)
            yield ("pezzo", testo)
            fine = {"modello": info.get("modello"), "provider": info.get("provider"), "costo": info.get("costo"),
                    "token_in": info.get("token_in"), "token_out": info.get("token_out")}
            if info.get("via"):          # per il registro: da dove e' arrivata la risposta
                fine["via"] = info["via"]
            yield ("fine", fine)
            return
        url = self.opzione("SB_CHIEDI_BASE_URL").rstrip("/") + "/chat/completions"
        modelli = [x.strip() for x in self.opzione("SB_CHIEDI_MODEL").split(",") if x.strip()]
        errori = []
        for modello in modelli:
            for extra in ({"reasoning_effort": "minimal"}, {}):
                corpo = {"model": modello, "messages": messaggi, "max_tokens": max_token,
                         "stream": True, "stream_options": {"include_usage": True}}
                corpo.update(extra)
                richiesta = Request(url, data=json.dumps(corpo).encode("utf-8"), headers={
                    "Authorization": "Bearer " + chiave,
                    "Content-Type": "application/json",
                    "Accept": "text/event-stream",
                })
                try:
                    with urlopen(richiesta, timeout=180) as risposta:
                        uso = {}
                        for riga in risposta:
                            riga = riga.decode("utf-8", "replace").strip()
                            if not riga.startswith("data:"):
                                continue
                            dati = riga[5:].strip()
                            if dati == "[DONE]":
                                break
                            try:
                                evento = json.loads(dati)
                            except ValueError:
                                continue
                            if evento.get("usage"):
                                uso = evento["usage"]
                            scelta = (evento.get("choices") or [{}])[0]
                            pezzo = ((scelta.get("delta") or {}).get("content") or "")
                            if pezzo:
                                yield ("pezzo", pezzo)
                        yield ("fine", {"modello": modello, "costo": uso.get("cost"),
                                        "token_in": uso.get("prompt_tokens"),
                                        "token_out": uso.get("completion_tokens")})
                        return
                except HTTPError as e:
                    dettaglio = ""
                    try:
                        dettaglio = e.read()[:160].decode("utf-8", "replace")
                    except Exception:
                        pass
                    if e.code == 400 and extra:
                        continue                      # parametro non gradito: si riprova senza
                    errori.append(f"{modello} ({e.code}) {dettaglio}".strip())
                    break                             # 429, 402, 5xx: si passa al modello successivo
                except (URLError, TimeoutError, OSError) as e:
                    errori.append(f"{modello}: {e.__class__.__name__}")
                    break
        raise ErroreApi("chat_irraggiungibile", " | ".join(errori)[:300] or "nessun modello configurato")

    def credito(self):
        """Credito residuo del gateway (per la riga in fondo alla risposta), letto al massimo una volta al minuto."""
        adesso = time.time()
        with self.lock:
            istante, valore = self._credito
            if istante and adesso - istante < 60:
                return valore
        chiave = self.chiave_ricerca()
        risultato = None
        if chiave:
            try:
                risposta = _http(self.opzione("SB_CHIEDI_CREDITI_URL"), None,
                                 {"Authorization": "Bearer " + chiave}, timeout=8)
                saldo = risposta.get("balance")
                risultato = round(float(saldo), 2) if saldo is not None else None
            except (ErroreApi, TypeError, ValueError):
                risultato = None
        with self.lock:
            self._credito = (adesso, risultato)
        return risultato

    def riscalda(self):
        """Una ricerca vettoriale minima: dopo una pausa la prima ricerca su QMD e' lenta (4-7 s), cosi' la si anticipa."""
        inizio = time.time()
        self.qmd({"lex": "", "vec": "riscaldamento del motore di ricerca", "hyde": ""}, limite=1)
        return round(time.time() - inizio, 2)

    def stato(self):
        inizio = time.time()
        try:
            _http(self.opzione("SB_QMD_HEALTH"), timeout=4)
            qmd, tempo_qmd = "ok", round(time.time() - inizio, 2)
        except ErroreApi as e:
            qmd, tempo_qmd = "irraggiungibile (" + e.messaggio + ")", round(time.time() - inizio, 2)
        with self.lock:
            eventi = list(self.eventi)
            contatori = dict(self.contatori)
        return {
            "ok": True,
            "servizio": "second-brain",
            "qmd": qmd,
            "tempo_qmd": tempo_qmd,
            "costruttore": {
                "modello": self.opzione("SB_RICERCA_MODEL"),
                "fornitore": urlsplit(self.opzione("SB_RICERCA_BASE_URL")).netloc,
                "chiave": bool(self.chiave_ricerca()),
            },
            "chat": {
                "modelli": self.opzione("SB_CHIEDI_MODEL"),
                "fornitore": urlsplit(self.opzione("SB_CHIEDI_BASE_URL")).netloc,
                "pronta": bool(self.chiave_ricerca()),
            },
            "contatori": contatori,
            "ultimi_eventi": eventi,
        }
