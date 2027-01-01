"""La pagina grande della costellazione: i dati da una cartella qualsiasi, l'HTML, il flusso della chat.

Senza rete: QMD e' sostituito da una funzione finta, il modello da ``ClienteFinto``.
Uso: python tests/pagina.py
"""
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent / "lib"))   # solo lib/: la radice ha tools.py, che oscurerebbe il pacchetto tools di Hermes

import costellazione_core as nucleo  # noqa: E402
from costellazione_core import api as modulo_api  # noqa: E402
from costellazione_core.clienti import ClienteFinto  # noqa: E402

esiti = []


def controllo(nome, ok, dettaglio=""):
    esiti.append(bool(ok))
    print(f"{'OK ' if ok else 'NO '} {nome} {dettaglio}")


def eventi(blocchi):
    """Da una lista di blocchi ``event:``/``data:`` ai nomi degli eventi e ai loro dati."""
    uscita = []
    for b in blocchi:
        nome, dati = "messaggio", []
        for riga in b.strip("\n").split("\n"):
            if riga.startswith("event:"):
                nome = riga[6:].strip()
            elif riga.startswith("data:"):
                dati.append(riga[5:].strip())
        uscita.append((nome, json.loads("\n".join(dati))))
    return uscita


with tempfile.TemporaryDirectory() as cartella:
    radice = Path(cartella)
    (radice / "wiki" / "g1").mkdir(parents=True)
    (radice / "appunti").mkdir()
    (radice / "wiki" / "g1" / "alfa.md").write_text(
        "---\ndescription: La prima nota di prova\ntags: [a, b]\n---\n\n# Alfa\n\n"
        "Paragrafo di **prova**.\n\nVedi [[beta|la beta]] e [[gamma]].\n\n- punto uno\n- punto due\n", encoding="utf-8")
    (radice / "wiki" / "g1" / "beta.md").write_text("# Beta\n\nSenza frontmatter: la descrizione e' il primo paragrafo, "
                                                   "abbastanza lungo da valere come descrizione della stella.\n\nLink ad [[alfa]].\n", encoding="utf-8")
    (radice / "appunti" / "sciolta.md").write_text("# Sciolta\n\nNota in un'altra cartella che linka [[alfa]].\n", encoding="utf-8")
    # le fonti: file sotto raw/ citati nel frontmatter (lista a blocchi), come nel second brain di Ros
    (radice / "raw" / "libro").mkdir(parents=True)
    (radice / "raw" / "img").mkdir(parents=True)
    (radice / "raw" / "libro" / "estratti.md").write_text("# Estratti | Prova\n\nUna frase lunga abbastanza da valere come descrizione della fonte.\n\nAltro.\n", encoding="utf-8")
    (radice / "raw" / "img" / "figura.jpg").write_bytes(b"\xff\xd8\xff\xe0" + b"\x00" * 40)
    (radice / "wiki" / "g1" / "alfa.md").write_text(
        "---\ndescription: La prima nota di prova\ntags: [a, b]\nfonti:\n  - raw/libro/estratti.md\n  - raw/img/figura.jpg\n  - ../alfa.md\n---\n\n# Alfa\n\n"
        "Paragrafo di **prova**.\n\nVedi [[beta|la beta]] e [[gamma]].\n\n- punto uno\n- punto due\n", encoding="utf-8")
    env = radice / ".env"
    env.write_text("", encoding="utf-8")
    for k in list(os.environ):
        if k.startswith("SB_"):
            del os.environ[k]
    api = nucleo.Api(radice, env)

    # ----- i dati -----
    d = nucleo.pagina.dati(api, radice)
    ids = sorted(n["id"] for n in d["nodi"])
    controllo("dati: gli id sono quelli di classifica (gruppo/articolo dentro wiki/)",
              ids == ["appunti/sciolta", "g1/alfa", "g1/beta"], f"| {ids}")
    per_id = {n["id"]: n for n in d["nodi"]}
    alfa, beta = per_id["g1/alfa"], per_id["g1/beta"]
    controllo("dati: descrizione dal frontmatter, tag, corpo senza frontmatter",
              alfa["desc"] == "La prima nota di prova" and alfa["tags"] == ["a", "b"]
              and not alfa["corpo"].startswith("---") and alfa["corpo"].startswith("# Alfa"), f"| desc={alfa['desc']!r}")
    controllo("dati: senza frontmatter la descrizione e' il primo paragrafo, senza markup e al massimo 220 caratteri",
              beta["desc"].startswith("Senza frontmatter") and "**" not in beta["desc"] and "[[" not in beta["desc"] and len(beta["desc"]) <= 220, f"| {beta['desc']!r}")
    controllo("dati: legami dai wikilink (anche per nome tra cartelle) e link in entrata",
              d["archi"] == [["appunti/sciolta", "g1/alfa"], ["g1/alfa", "g1/beta"]] and alfa["in"] == 2 and beta["in"] == 1, f"| {d['archi']}")
    controllo("dati: i correlati sono le stelle (con l'alias tolto); se non esistono restano come scritti",
              alfa["correlati"] == ["g1/beta", "gamma"] and beta["correlati"] == ["g1/alfa"], f"| {alfa['correlati']} {beta['correlati']}")
    # ----- le fonti (file in raw/ citati nel frontmatter): come nel second brain di Ros -----
    controllo("fonti: i file sotto raw/ non sono stelle e la lista del frontmatter (a blocchi) e' letta",
              not any(n["id"].startswith("raw") for n in d["nodi"]) and len(d["nodi"]) == 3
              and alfa["fonti"] == ["../alfa.md", "raw/img/figura.jpg", "raw/libro/estratti.md"], f"| {alfa['fonti']}")
    per_fonte = {f["id"]: f for f in d["fonti"]}
    controllo("fonti: tre fonti, ognuna contata una volta e legata all'articolo che la cita",
              len(d["fonti"]) == 3 and all(f["n"] == 1 for f in d["fonti"])
              and d["fonti_archi"] == [["../alfa.md", "g1/alfa"], ["raw/img/figura.jpg", "g1/alfa"], ["raw/libro/estratti.md", "g1/alfa"]], f"| {d['fonti_archi']}")
    testo = per_fonte["raw/libro/estratti.md"]
    controllo("fonti: la nota Markdown ha genere testo, il testo dentro e l'indirizzo del plugin per aprirla",
              testo["genere"] == "testo" and "frase lunga" in testo["testo"] and testo["esiste"]
              and testo["href"].startswith("/api/plugins/costellazione/pagina/file?percorso=raw%2Flibro%2Festratti.md")
              and testo["titolo"] == "estratti", f"| {testo}")
    controllo("fonti: l'immagine ha genere immagine; il titolo e' quello del file",
              per_fonte["raw/img/figura.jpg"]["genere"] == "immagine" and per_fonte["raw/img/figura.jpg"]["titolo"] == "figura")
    controllo("fonti: un percorso che esce dalla cartella non si puo' aprire (ma resta elencato)",
              per_fonte["../alfa.md"]["esiste"] is False and per_fonte["../alfa.md"]["href"] is None)
    controllo("dati: gruppi con colore e conteggio (prima il piu' numeroso), nessuna fonte",
              [w["id"] for w in d["wiki"]] == ["g1", "appunti"] and d["wiki"][0]["n"] == 2
              and all(w["colore"].startswith("#") and len(w["colore"]) == 7 for w in d["wiki"])
              and d["wiki"][0]["nome"] == "g1")
    controllo("dati: ogni gruppo dei nodi e' nella legenda (serve per il colore)",
              all(n["wiki"] in {w["id"] for w in d["wiki"]} for n in d["nodi"]) and per_id["appunti/sciolta"]["wiki"] == "appunti")

    # ----- l'HTML -----
    modello = (QUI.parent / "dashboard" / "pagina" / "costellazione-modello.html").read_text(encoding="utf-8")
    pagina = nucleo.pagina.html(modello, d)
    controllo("Desktop: attesa senza fasi fittizie, errore di apertura gestito",
              "window.__COST_BLOCCO =" in pagina and "preparo la risposta…" in pagina
              and "SDK.scarica(" in pagina and "SDK.etichettaFile()" in pagina
              and "window.__COST_APRI(c.percorso, chatNota)" in pagina
              and "window.open(window.__COST_FILE" not in pagina)
    controllo("le anteprime rilasciano gli URL dei blob", "URL.revokeObjectURL" in nucleo.pagina.ADATTATORE)
    controllo("attesa: tre stelle, legami, riduzione movimento e stop al primo testo",
              'id="micro-costellazione"' in pagina and pagina.count('class="astro"') == 3
              and 'aria-hidden="true"' in pagina and 'animation: bagliore' in pagina
              and 'prefers-reduced-motion: reduce) { #micro-costellazione' in pagina
              and "segnalaAttesa(true)" in pagina and "segnalaAttesa(false)" in pagina)
    m = re.search(r"const DATI = (\{.*?\});\s*\n", pagina, re.S)
    iniettato = json.loads(m.group(1)) if m else {}
    controllo("html: i dati sono JSON valido dentro la pagina, e il segnaposto e' sparito",
              len(iniettato.get("nodi", [])) == 3 and "@@DATI@@" not in pagina)
    controllo("html: l'adattatore delle chiamate sta in testa, prima dello script della pagina",
              pagina.index("authedFetch") < pagina.index("const DATI = {") and pagina.index("authedFetch") < pagina.index("</head>"))
    controllo("html: l'adattatore parla anche col bridge di Hermes Desktop (ctx.rest), prima della dashboard",
              "__COSTELLAZIONE_TRASPORTO__" in nucleo.pagina.ADATTATORE and "__HERMES_PLUGIN_SDK__" in nucleo.pagina.ADATTATORE
              and pagina.index("__COSTELLAZIONE_TRASPORTO__") < pagina.index("__HERMES_PLUGIN_SDK__"))
    controllo("html: le quattro chiamate della pagina sono tutte deviate",
              all(x in pagina for x in ["/api/stato", "/api/riscalda", "/api/cerca", "/api/chiedi", "/api/plugins/costellazione/pagina"]))
    controllo("html: il titolo non parla piu' del second brain personale", "<title>Costellazione</title>" in pagina
              and "<span>second brain</span>" not in pagina and "<span>le tue note, collegate</span>" in pagina)
    controllo("html: la firma resta dell'autore, senza il motto personale",
              "Rosario Moscato</a> · Apache 2.0" in pagina and "handcrafted by a human" not in pagina
              and "la chat può inviare brani al modello" in pagina)
    fatte = nucleo.pagina.sostituzioni_fatte(modello, pagina)
    controllo("html: i percorsi dei file del modello passano tutti dal plugin (fonti, immagini, link dei risultati)",
              all(fatte.values()), f"| {fatte}")
    controllo("html: l'adattatore sa aprire i file e scaricare le immagini firmate",
              "__COST_FILE" in pagina and "__COST_IMMAGINE" in pagina and "allow-forms" not in pagina)
    controllo("html: la pagina scalda il motore appena aperta e sa mostrare il tempo mentre il modello scrive",
              "/riscalda" in pagina and "ev === 'attesa'" in pagina and "scrivo la risposta…" in pagina)
    controllo("html: la pagina grande ha l'interruttore della chat accanto a \"Chiedi\", nello stile della barra",
              "b-risposta" in pagina and "/preferenze/ragionamento" in pagina
              and 'r.className = "b"' in pagina and '"Risposta: " + ' in pagina)
    controllo("html: il timer \"cerco i passaggi\" della pagina si ferma quando arrivano i passaggi (niente riga che oscilla)",
              "parti.forEach(gestisciEvento);" not in pagina
              and pagina.count("clearInterval(attesa)") == modello.count("clearInterval(attesa)") + 1
              and pagina.index("event: passaggi') === 0") < pagina.index("clearInterval(attesa); gestisciEvento(b);"))
    controllo("ricerca: un clic su un risultato apre subito la nota (articoli e fonti), sia semantica sia filtro locale",
              modello.count("chiudiRisultati(); mostra(n); })") == 2
              and "(n.tipo === 'articolo' || (attivi.raw && n.tipo === 'fonte'))" in pagina
              and "chiudiRisultati(); seleziona(n); centra(n); })" not in modello
              and "if (n.tipo === 'fonte') mostra(n); else { seleziona(n); centra(n); }" not in modello
              and pagina.count("chiudiRisultati(); mostra(n); })") == 2)
    controllo("barra: Chiedi e Risposta a tutta larghezza, quattro comandi in due coppie",
              "#pannello .bottoni #b-chiedi, #pannello .bottoni #b-risposta { grid-column: 1 / -1; }" in pagina
              and "repeat(2, minmax(0, 1fr))" in pagina and "grid-auto-rows: 36px" in pagina)

    # ----- la pagina statica esportabile (adattatore=False) -----
    statica = nucleo.pagina.html(modello, d, adattatore=False)
    controllo("statica: niente ADATTATORE, niente sostituzioni che presuppongono il bridge di window.parent",
              "authedFetch" not in statica and "__COSTELLAZIONE_TRASPORTO__" not in statica
              and "__HERMES_PLUGIN_SDK__" not in statica and "__COST_FILE" not in statica
              and "__COST_APRI" not in statica and "__COST_ETICHETTA" not in statica
              and "__COST_IMMAGINE" not in statica
              and "baseCartella() + '../' + codificaPercorso(cartella + pulito)" in statica
              and "a.href = '../' + x.percorso.split('/').map(encodeURIComponent).join('/');" in statica
              and "window.open('../' + c.percorso.split('/').map(encodeURIComponent).join('/'), '_blank', 'noopener')" in statica
              and ">Apri il file</a>" in statica
              and 'onerror="provaImmagine(this)"' in statica
              and 'alt="anteprima del documento">' in statica)
    controllo("statica: restano titolo, h1, firma, dati e le sostituzioni del flusso chat (timer e attesa)",
              "<title>Costellazione</title>" in statica and "<span>le tue note, collegate</span>" in statica
              and "Rosario Moscato</a> · Apache 2.0" in statica and "@@DATI@@" not in statica
              and "parti.forEach(gestisciEvento);" not in statica
              and "clearInterval(attesa); gestisciEvento(b);" in statica
              and "} else if (ev === 'attesa')" in statica and "scrivo la risposta…" in statica)
    m_statica = re.search(r"const DATI = (\{.*?\});\s*\n", statica, re.S)
    controllo("statica: gli stessi dati della pagina adattata, JSON compatto su una riga",
              bool(m_statica) and m_statica.group(1) == m.group(1))
    controllo("html: il comportamento predefinito resta con adattatore=True (ADATTATORE presente solo di default)",
              "authedFetch" in pagina and "authedFetch" not in statica)
    controllo("link esterni: nella scheda di Desktop passano da SDK.apriEsterno (un <a target=_blank> nella sandbox e' muto)",
              "SDK.apriEsterno(href)" in pagina and "/^https?:" in pagina and "SDK.apriEsterno" not in statica)

    # ----- il flusso della chat -----
    api.cliente = ClienteFinto()
    vero_http = modulo_api._http

    def qmd_finto(url, corpo=None, intestazioni=None, timeout=30):
        if not corpo or not corpo.get("searches"):
            return {"results": []}
        corpi_qmd.append(corpo)
        return {"results": [{"file": "wiki/g1/alfa.md", "title": "Alfa", "snippet": "snip alfa", "line": 3},
                            {"file": "wiki/g1/beta.md", "title": "Beta", "snippet": "snip beta", "line": 1}]}

    corpi_qmd = []
    modulo_api._http = qmd_finto
    try:
        # La domanda originale va sempre fra le sotto-query vettoriali: il costruttore puo' tradurla e
        # il modello di embedding puo' capire solo l'inglese (Bosgame, 31/12/2026: "maree" dava zero).
        esito = api.cerca("che cosa dice alfa?")
        voci = corpi_qmd[-1]["searches"] if corpi_qmd else []
        controllo("ricerca: la domanda originale e' una ricerca vettoriale accanto a quelle del costruttore",
                  esito.get("ok") and {"type": "vec", "query": "che cosa dice alfa?"} in voci
                  and any(v["query"] == "effetto ELIZA test di Turing" for v in voci), f"| {voci}")
        voci_chat = []
        api.prepara_chat("che cosa dice alfa?")
        voci_chat = corpi_qmd[-1]["searches"]
        controllo("chat: la domanda originale e' fra le sotto-query vettoriali anche nel recupero della chat",
                  {"type": "vec", "query": "che cosa dice alfa?"} in voci_chat, f"| {voci_chat}")
        flusso = eventi(list(nucleo.pagina.eventi_chat(api, "che cosa dice alfa?", 300)))
        nomi = [n for n, _ in flusso]
        controllo("chat: passaggi prima, pezzi poi, fine alla fine", nomi[0] == "passaggi" and "pezzo" in nomi and nomi[-1] == "fine", f"| {nomi}")
        passaggi = flusso[0][1]
        controllo("chat: le citazioni hanno id, titolo e percorso (la pagina le mostra e trova la stella)",
                  [c["id"] for c in passaggi["citazioni"]] == ["g1/alfa", "g1/beta"]
                  and all(c["n"] and c["titolo"] and c["percorso"] for c in passaggi["citazioni"])
                  and isinstance(passaggi["tempo_recupero"], (int, float)), f"| {[c['id'] for c in passaggi['citazioni']]}")
        controllo("chat: ogni citazione corrisponde a una stella dei dati", all(c["id"] in per_id for c in passaggi["citazioni"]))
        testo = "".join(x["t"] for n, x in flusso if n == "pezzo")
        fine = flusso[-1][1]
        controllo("scheda: provider conservato e tempi separati", fine.get("provider") == "prova"
                  and "qmd_tempo" in flusso[0][1] and "tempo_query" in flusso[0][1])
        controllo("chat: testo arrivato a pezzi e riga finale con modello e secondi", len(testo) > 10 and fine.get("modello") and fine.get("secondi") >= 0)
        controllo("chat: blocchi nel formato della pagina (event: e data: JSON, separati da una riga vuota)",
                  all(b.startswith("event: ") and "\ndata: {" in b and b.endswith("\n\n") for b in nucleo.pagina.eventi_chat(api, "alfa", 300)))

        # il tempo visibile: con un modello lento arriva un evento "attesa" al secondo, poi il pezzo e la fine
        class ClienteLento(ClienteFinto):
            def completa(self, messaggi, max_tokens, json_mode=False, scopo="chat"):
                if not json_mode:
                    time.sleep(2.4)
                return super().completa(messaggi, max_tokens, json_mode=json_mode, scopo=scopo)

        api.cliente = ClienteLento()
        flusso = eventi(list(nucleo.pagina.eventi_chat(api, "che cosa dice alfa?", 300)))
        nomi = [n for n, _ in flusso]
        attese = [x["s"] for n, x in flusso if n == "attesa"]
        controllo("tempo visibile: mentre il modello scrive arriva un evento attesa al secondo, poi il pezzo e la fine",
                  nomi[0] == "passaggi" and 1 <= len(attese) <= 4 and attese == sorted(attese) and "pezzo" in nomi
                  and nomi[-1] == "fine" and nomi.index("attesa") < nomi.index("pezzo"), f"| {nomi} {attese}")
        api.cliente = ClienteFinto()

        # fuori tema: QMD senza risultati (nessuna nuova risposta del modello rispetto a prima)
        modulo_api._http = lambda url, corpo=None, intestazioni=None, timeout=30: {"results": []}
        risposte_prima = len([c for c in api.cliente.chiamate if not c["json_mode"]])
        flusso = eventi(list(nucleo.pagina.eventi_chat(api, "a che ora apre la farmacia", 300)))
        risposte = [c for c in api.cliente.chiamate if not c["json_mode"]]
        controllo("fuori tema: senza_contesto e fine, senza una nuova risposta del modello",
                  [n for n, _ in flusso] == ["senza_contesto", "fine"] and len(risposte) == risposte_prima and "non copre" in flusso[0][1]["risposta"],
                  f"| {[n for n, _ in flusso]} | risposte {risposte_prima} -> {len(risposte)}")

        # errore del modello: finisce con l'evento errore, mai un traceback
        modulo_api._http = qmd_finto
        api.cliente = None
        flusso = eventi(list(nucleo.pagina.eventi_chat(api, "che cosa dice alfa?", 300)))
        controllo("errore del modello: evento errore con un messaggio leggibile, dopo i passaggi",
                  [n for n, _ in flusso][0] == "passaggi" and [n for n, _ in flusso][-1] == "errore" and "chiave" in flusso[-1][1]["errore"],
                  f"| {[n for n, _ in flusso]} {flusso[-1][1].get('errore', '')[:60]}")
    finally:
        modulo_api._http = vero_http

# Il routing di Hermes può dipendere dal profilo della richiesta, non dal default del processo.
from contextvars import ContextVar
profilo = ContextVar("profilo", default="altro")
profilo.set("richiesta")
risultato = list(nucleo.pagina._ritmo((("pezzo", profilo.get()) for _ in range(1)), 0))
controllo("la generazione eredita il contesto Hermes", risultato == [("pezzo", "richiesta")], str(risultato))

# Un [[nome]] senza percorso deve diventare un link anche quando la nota sta in un'altra cartella: la stessa
# regola di pagina.legami (prima il nome in tutta la cartella, poi il gruppo). Si prova il modello in Node.
import subprocess
modello = (QUI.parent / "dashboard" / "pagina" / "costellazione-modello.html").read_text(encoding="utf-8")
blocco = re.search(r"  function sfuggi\(.*?(?=\n  function rendi\()", modello, re.S)
controllo("modello: il blocco che compone il testo della nota c'e'", blocco is not None)
if blocco:
    with tempfile.TemporaryDirectory() as temp:
        script = Path(temp) / "componi.js"
        script.write_text(
            "var DATI = {nodi: [{id: 'g1/alfa', titolo: 'Alfa'}, {id: 'g1/beta', titolo: 'Beta'}, {id: 'appunti/sciolta', titolo: 'Sciolta'}]};\n"
            "var indice = new Map(DATI.nodi.map(function (a) { return [a.id, a]; }));\n"
            + blocco.group(0) + "\n"
            "console.log(JSON.stringify([componi('Vedi [[beta]]', 'g1'), componi('Vedi [[sciolta]]', 'g1'),\n"
            "  componi('Vedi [[gamma]]', 'g1'), componi('Vedi [[beta]]', 'g1', 'raw/libro.md')]));\n", encoding="utf-8")
        r = subprocess.run(["node", str(script)], capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        link_stesso, link_altro, ignoto, fonte = json.loads(r.stdout)
    except ValueError:
        link_stesso = link_altro = ignoto = fonte = ""
    controllo("modello: [[nome]] dello stesso gruppo e' un link", link_stesso == 'Vedi <a data-nodo="g1/beta">Beta</a>', link_stesso)
    controllo("modello: [[nome]] di un'altra cartella e' un link alla nota giusta", link_altro == 'Vedi <a data-nodo="appunti/sciolta">Sciolta</a>', link_altro)
    controllo("modello: [[nome]] senza nota resta testo, senza percorso inventato", ignoto == "Vedi gamma", ignoto)
    controllo("modello: nel testo di una fonte i nomi restano testo", fonte == "Vedi beta", fonte)

print(f"\npagina: {sum(esiti)}/{len(esiti)}")
sys.exit(0 if all(esiti) else 1)