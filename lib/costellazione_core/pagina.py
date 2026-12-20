"""La pagina grande della costellazione: i dati per il modello ``dashboard/pagina/costellazione-modello.html``.

Il modello e' quello del second brain personale (``tools/costellazione-modello.html``), usato **tal quale**:
mappa a tutto schermo, ricerca, scheda della nota, chat. Qui si prepara lo stesso ``DATI``
(``aggiornato``, ``wiki``, ``nodi``, ``archi``, ``fonti``, ``fonti_archi``) da una cartella qualsiasi di note,
con due accorgimenti:

- gli **id** delle stelle sono quelli di ``Api.classifica`` (``gruppo/articolo`` dentro ``wiki/``, altrimenti il
  percorso senza ``.md``): cosi' una citazione della chat trova la sua stella;
- senza una cartella ``raw/`` di fonti non ci sono fonti: ``fonti`` e ``fonti_archi`` restano vuoti.

Dentro la scheda del plugin la pagina viene incorporata e le sue quattro chiamate (``/api/stato``,
``/api/riscalda``, ``/api/cerca``, ``/api/chiedi``) sono deviate al backend del plugin da ``ADATTATORE``.
"""
from __future__ import annotations

import json
import re
import time
from datetime import datetime
from pathlib import Path

from . import mappa

COLORI = ["#7aa2ff", "#5fd3b0", "#f2b35c", "#e07a8b", "#b48cff", "#6cc7e8", "#9bd16a", "#ff9f6e"]
FRONTMATTER = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?", re.S)


def identifica(percorso_id):
    """Stesso identificadorio di ``Api.classifica``: dentro ``wiki/<gruppo>/<articolo>`` e' ``gruppo/articolo``."""
    parti = percorso_id.split("/")
    if len(parti) == 3 and parti[0] == "wiki":
        return parti[1] + "/" + parti[2], parti[1]
    return percorso_id, parti[0] if len(parti) > 1 else "note"


def separa_frontmatter(testo):
    """(metadati semplici, corpo): il blocco ``--- ... ---`` in testa, se c'e'."""
    m = FRONTMATTER.match(testo)
    if not m:
        return {}, testo
    meta = {}
    for riga in m.group(1).splitlines():
        if ":" not in riga or riga.startswith((" ", "\t")):
            continue
        chiave, valore = riga.split(":", 1)
        valore = valore.strip().strip('"').strip("'")
        if valore.startswith("[") and valore.endswith("]"):
            meta[chiave.strip().lower()] = [x.strip().strip('"').strip("'") for x in valore[1:-1].split(",") if x.strip()]
        else:
            meta[chiave.strip().lower()] = valore
    return meta, testo[m.end():]


def descrizione(corpo, meta):
    """La descrizione della nota: quella del frontmatter, altrimenti il primo paragrafo (al massimo 220 caratteri)."""
    for chiave in ("description", "desc", "descrizione", "riassunto"):
        if meta.get(chiave):
            return str(meta[chiave])[:220]
    for blocco in re.split(r"\n\s*\n", corpo):
        testo = " ".join(riga.strip() for riga in blocco.splitlines() if riga.strip() and not riga.lstrip().startswith(("#", "!", "|", "```", "- ", "* ")))
        testo = re.sub(r"\[\[([^|\]]+)(?:\|([^\]]+))?\]\]", lambda x: (x.group(2) or x.group(1)).strip(), testo)
        testo = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", testo).replace("**", "").replace("`", "").strip()
        if len(testo) >= 20:
            return testo[:217] + ("…" if len(testo) > 220 else "")
    return ""


def dati(api, radice, massimo=800):
    """Il ``DATI`` della pagina per la cartella configurata."""
    radice = Path(radice)
    note = mappa.elenco_note(radice, massimo=massimo)
    per_id = {n["id"]: identifica(n["id"])[0] for n in note}      # id della mappa -> id della pagina
    per_nome = {}
    for i in per_id.values():
        per_nome.setdefault(Path(i).name.lower(), i)
    nodi = []
    gruppi = {}
    for n in note:
        identificatore, gruppo = per_id[n["id"]], identifica(n["id"])[1]
        testo = mappa._leggi(radice, n["percorso"])
        meta, corpo = separa_frontmatter(testo)
        tags = meta.get("tags") or meta.get("tag") or []
        if isinstance(tags, str):
            tags = [x.strip() for x in tags.split(",") if x.strip()]
        correlati = []
        for grezzo in mappa.LINK_WIKI.findall(corpo):             # [[nome|etichetta]] -> la stella, se esiste
            bersaglio = grezzo.split("|")[0].strip()
            candidati = [bersaglio if "/" in bersaglio else gruppo + "/" + bersaglio, per_nome.get(bersaglio.lower())]
            correlati.append(next((c for c in candidati if c in per_id.values()), grezzo.strip()))
        nodo = {
            "id": identificatore, "wiki": gruppo, "titolo": n["titolo"], "desc": descrizione(corpo, meta),
            "tags": tags, "corpo": corpo.strip(), "correlati": correlati,
            "fonti": [], "in": 0,
        }
        nodi.append(nodo)
        gruppi.setdefault(gruppo, 0)
        gruppi[gruppo] += 1
    archi = set()
    for a, b in mappa.legami_espliciti(radice, note):
        if a in per_id and b in per_id:
            archi.add(tuple(sorted((per_id[a], per_id[b]))))
    archi = sorted(list(a) for a in archi)
    entranti = {n["id"]: 0 for n in nodi}
    for a, b in archi:                 # ogni legame conta come un link in entrata per entrambe le stelle
        entranti[a] += 1
        entranti[b] += 1
    for n in nodi:
        n["in"] = entranti[n["id"]]
    ordine = sorted(gruppi, key=lambda g: (-gruppi[g], g))
    return {
        "aggiornato": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "wiki": [{"id": g, "nome": g.replace("-", " "), "colore": COLORI[i % len(COLORI)], "n": gruppi[g]}
                 for i, g in enumerate(ordine)],
        "nodi": nodi,
        "archi": archi,
        "fonti": [],
        "fonti_archi": [],
    }


ADATTATORE = """<script>
/* Costellazione, plugin di Hermes: dentro la scheda le quattro chiamate della pagina vanno al backend del plugin,
   firmate con la sessione della dashboard. Aperta fuori dalla dashboard, questo script non fa nulla. */
(function () {
  var SDK = window.parent && window.parent.__HERMES_PLUGIN_SDK__;
  if (!SDK || !SDK.authedFetch || window.parent === window) return;
  var BASE = "/api/plugins/costellazione/pagina";
  window.fetch = function (url, opzioni) {
    opzioni = opzioni || {};
    var u = String(url);
    var o = { method: opzioni.method || "GET", headers: opzioni.headers, body: opzioni.body, signal: opzioni.signal };
    if (u.indexOf("/api/stato") >= 0) return SDK.authedFetch(BASE + "/stato", { method: "GET" });
    if (u.indexOf("/api/riscalda") >= 0) return Promise.resolve(new Response("{}", { status: 200 }));
    if (u.indexOf("/api/cerca") >= 0) return SDK.authedFetch(BASE + "/cerca", o);
    if (u.indexOf("/api/chiedi") >= 0) return SDK.authedFetch(BASE + "/chiedi", o);
    return Promise.reject(new Error("chiamata non prevista: " + u));
  };
  // Senza fonti la voce "Fonti in raw 0" della legenda non dice nulla: la si toglie.
  document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll("#legenda label").forEach(function (l) {
      if (/^Fonti in raw/.test(l.textContent) && /0$/.test(l.textContent.trim())) l.style.display = "none";
    });
  });
})();
</script>"""


def html(modello, dati_pagina):
    """Il modello con i dati iniettati e l'adattatore delle chiamate in testa."""
    testo = json.dumps(dati_pagina, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    pagina = modello.replace("@@DATI@@", testo, 1)
    pagina = pagina.replace("<title>Costellazione · second brain</title>", "<title>Costellazione</title>", 1)
    # nel prodotto il sottotitolo non parla del "second brain" personale, e la firma resta dell'autore senza il suo motto
    pagina = pagina.replace("<h1>Costellazione<span>second brain</span></h1>", "<h1>Costellazione<span>le tue note, collegate</span></h1>", 1)
    pagina = re.sub(r'<p id="firma">.*?</p>',
                    '<p id="firma"><a href="https://rosmoscato.xyz" target="_blank" rel="noopener noreferrer">Rosario Moscato</a> · Apache 2.0<br>'
                    'ricerca e chat locali: i documenti restano sul tuo computer</p>', pagina, count=1, flags=re.S)
    return pagina.replace("<head>", "<head>" + ADATTATORE, 1)


def cornice(evento, dato):
    """Un blocco del flusso della chat, nel formato che la pagina aspetta (``event:`` + ``data:`` JSON)."""
    return f"event: {evento}\ndata: {json.dumps(dato, ensure_ascii=False)}\n\n"


def eventi_chat(api, domanda, max_token):
    """Il flusso della chat per la pagina: ``passaggi``, ``pezzo``…, ``senza_contesto``, ``fine`` (o ``errore``).

    Stesso recupero e stesso modello della scheda (``api.prepara_chat`` + ``api.flusso_chat``): cambia solo la forma
    della risposta, che qui e' un flusso di eventi come nel servizio del second brain.
    """
    inizio = time.time()
    try:
        domanda = domanda.strip()[:300]
        prepara = api.prepara_chat(domanda)
        citazioni = [{"n": p["n"], "titolo": p["titolo"], "sezione": p.get("sezione"), "percorso": p["percorso"], "id": p["id"]}
                     for p in prepara["passaggi"]]
        if not prepara["passaggi"]:
            yield cornice("senza_contesto", {"risposta": "La knowledge base non copre questa domanda."})
            yield cornice("fine", {"secondi": round(time.time() - inizio, 2), "modello": None, "costo": None, "credito": None})
            return
        yield cornice("passaggi", {"citazioni": citazioni, "tempo_recupero": prepara["tempo_recupero"]})
        info = {}
        for tipo, dato in api.flusso_chat(api.messaggi_chat(domanda, prepara["passaggi"]), max_token):
            if tipo == "pezzo":
                yield cornice("pezzo", {"t": dato})
            else:
                info = dato or {}
        yield cornice("fine", {"secondi": round(time.time() - inizio, 2), "modello": info.get("modello"),
                               "costo": None, "credito": None})
    except Exception as e:  # mai un traceback verso il browser
        yield cornice("errore", {"errore": f"{type(e).__name__}: {getattr(e, 'messaggio', e)}"[:300]})
