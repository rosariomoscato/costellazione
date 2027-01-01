"""La pagina grande della costellazione: i dati per il modello ``dashboard/pagina/costellazione-modello.html``.

Il modello e' quello del second brain personale (``tools/costellazione-modello.html``), usato **tal quale**:
mappa a tutto schermo, ricerca, scheda della nota, chat. Qui si prepara lo stesso ``DATI``
(``aggiornato``, ``wiki``, ``nodi``, ``archi``, ``fonti``, ``fonti_archi``) da una cartella qualsiasi di note,
con gli accorgimenti del prodotto:

- gli **id** delle stelle sono quelli di ``Api.classifica`` (``gruppo/articolo`` dentro ``wiki/``, altrimenti il
  percorso senza ``.md``): cosi' una citazione della chat trova la sua stella;
- i file sotto una cartella ``raw/`` non sono stelle: sono le **fonti**, cioe' i documenti citati nel frontmatter
  ``fonti:`` degli articoli (convenzione del second brain di Ros), legati agli articoli che li citano. Senza ``raw/``
  non ci sono fonti e la legenda non le mostra;
- i file (fonti, immagini) si aprono e si mostrano passando dal backend del plugin (la dashboard chiede la sessione).

Dentro la scheda del plugin la pagina viene incorporata e le sue quattro chiamate (``/api/stato``,
``/api/riscalda``, ``/api/cerca``, ``/api/chiedi``) sono deviate al backend del plugin da ``ADATTATORE``.
"""
from __future__ import annotations

import json
import re
import time
import urllib.parse
from datetime import datetime
from pathlib import Path

from . import mappa

COLORI = ["#7aa2ff", "#5fd3b0", "#f2b35c", "#e07a8b", "#b48cff", "#6cc7e8", "#9bd16a", "#ff9f6e"]
FRONTMATTER = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?", re.S)
CARTELLA_FONTI = "raw"
PERCORSO_FILE = "/api/plugins/costellazione/pagina/file?percorso="
MASSIMO_TESTO_FONTE = 30_000
ESTENSIONI = {
    "immagine": ("jpg", "jpeg", "png", "gif", "webp"),
    "pdf": ("pdf",), "testo": ("md",), "documento": ("pptx", "docx", "xlsx", "epub"),
}


def identifica(percorso_id):
    """Stesso identificadorio di ``Api.classifica``: dentro ``wiki/<gruppo>/<articolo>`` e' ``gruppo/articolo``."""
    parti = percorso_id.split("/")
    if len(parti) == 3 and parti[0] == "wiki":
        return parti[1] + "/" + parti[2], parti[1]
    return percorso_id, parti[0] if len(parti) > 1 else "note"


def e_fonte(nota):
    """Una nota sotto ``raw/`` (o un indice ``indice*.md``) non e' una stella."""
    parti = nota["id"].split("/")
    return parti[0] == CARTELLA_FONTI or Path(nota["id"]).name.startswith("indice")


def separa_frontmatter(testo):
    """(metadati semplici, corpo): il blocco ``--- ... ---`` in testa, se c'e'.

    Valori ``[a, b]`` su una riga o liste a blocchi (``chiave:`` seguita da righe ``- valore``) diventano liste.
    """
    m = FRONTMATTER.match(testo)
    if not m:
        return {}, testo
    meta, corrente = {}, None
    for riga in m.group(1).splitlines():
        r = riga.strip()
        if not r or r.startswith("#"):
            continue
        if r.startswith("- "):
            if corrente:
                if not isinstance(meta.get(corrente), list):
                    meta[corrente] = []
                voce = r[2:].strip()
                if corrente == 'fonti' and voce.startswith('"'):
                    try:
                        meta[corrente].append(json.loads(voce))
                        continue
                    except json.JSONDecodeError:
                        pass  # Vecchie fonti con virgolette o barre non protette.
                meta[corrente].append(voce.strip('"').strip("'"))
            continue
        if ":" in riga and not riga.startswith((" ", "\t")):
            chiave, valore = riga.split(":", 1)
            corrente = chiave.strip().lower()
            valore = valore.strip().strip('"').strip("'")
            if valore.startswith("[") and valore.endswith("]"):
                meta[corrente] = [x.strip().strip('"').strip("'") for x in valore[1:-1].split(",") if x.strip()]
            elif valore:
                meta[corrente] = valore
            else:
                meta[corrente] = []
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


def etichetta_fonte(percorso):
    """Il nome della fonte come lo mostra la pagina (quello del second brain, portato tal quale)."""
    nome = percorso.replace("\\", "/").split("/")[-1]
    nome = re.sub(r"\.(md|pdf|jpg|jpeg|png|pptx|docx|epub|mp4)$", "", nome, flags=re.I)
    nome = re.sub(r"_COMPILED\d?$", "", nome)
    nome = re.sub(r"_(SKIPPED|FAIL\d?|FAILED)$", "", nome)
    if nome.startswith("#"):
        corpo = nome[1:].strip()
        if re.search(r"\s{2,}", corpo):
            nome = re.split(r"\s{2,}", corpo, maxsplit=1)[1].strip()
        elif "_" in corpo:
            nome = corpo.split("_", 1)[1].strip()
        else:
            nome = corpo
    nome = re.sub(r"\s+", " ", nome).strip()
    m = re.match(r"^File\.jpg (\d+)$", nome) or re.match(r"^File (\d+)$", nome)
    if m:
        nome = "Immagine " + m.group(1)
    return nome or percorso


def base_allegato(percorso):
    """Nome del file immagine senza estensione e senza suffisso di compilazione."""
    nome = percorso.replace("\\", "/").split("/")[-1]
    nome = re.sub(r"\.(jpg|jpeg|png|gif|webp)$", "", nome, flags=re.I)
    return re.sub(r"_COMPILED\d?$", "", nome)


def info_fonte(radice, percorso):
    """Genere della fonte, indirizzo per aprirla (dal backend del plugin) e testo delle note Markdown.

    Solo file dentro la cartella delle note: un percorso che ne esce non si puo' aprire.
    """
    radice = Path(radice).resolve()
    try:
        p = (radice / percorso).resolve()
        dentro = radice in p.parents
    except OSError:
        p, dentro = None, False
    est = (p.suffix.lower().lstrip(".") if p else "")
    genere = next((g for g, estensioni in ESTENSIONI.items() if est in estensioni), "file")
    esiste = bool(dentro and p and p.is_file())
    testo = ""
    if esiste and genere == "testo":
        try:
            testo = p.read_text(encoding="utf-8", errors="replace")[:MASSIMO_TESTO_FONTE]
        except OSError:
            testo = ""
    return {"esiste": esiste, "genere": genere, "href": PERCORSO_FILE + urllib.parse.quote(percorso, safe="") if dentro else None, "testo": testo}


def legami(radice, note, per_id, per_nome):
    """(legami tra articoli senza doppioni, link in entrata per articolo): ``[[nome]]`` e ``](percorso.md)``.

    ``[[nome]]`` senza percorso cerca il file con quel nome in tutta la cartella, altrimenti nel gruppo della nota.
    """
    archi, entranti = set(), {}
    for n in note:
        sorgente = per_id[n["id"]]
        testo = mappa._leggi(radice, n["percorso"])
        bersagli = [b.strip() for b in mappa.LINK_WIKI.findall(testo)] + [b.strip() for b in mappa.LINK_MD.findall(testo)]
        gruppo = identifica(n["id"])[1]
        for b in bersagli:
            b = urllib.parse.unquote(b).replace("\\", "/").strip().rstrip("/")
            b = b.split("|")[0].strip()
            candidati = []
            if "/" in b or b.lower().endswith(".md"):
                base = Path(n["id"]).parent
                risolto = Path(base, b).as_posix()
                candidati = [risolto[:-3] if risolto.lower().endswith(".md") else risolto,
                             Path(b).as_posix()[:-3] if b.lower().endswith(".md") else b]
            else:
                candidati = [per_nome.get(b.lower()), gruppo + "/" + b]
            for c in candidati:
                if c and c in per_id.values() and c != sorgente:
                    archi.add(tuple(sorted((sorgente, c))))
                    entranti[c] = entranti.get(c, 0) + 1
                    break
    return sorted(list(a) for a in archi), entranti


def dati(api, radice, massimo=800):
    """Il ``DATI`` della pagina per la cartella configurata."""
    radice = Path(radice)
    tutte = mappa.elenco_note(radice, massimo=massimo)
    note = [n for n in tutte if not e_fonte(n)]
    per_id = {n["id"]: identifica(n["id"])[0] for n in note}      # id della mappa -> id della pagina
    per_nome = {}
    for i in per_id.values():
        per_nome.setdefault(Path(i).name.lower(), i)
    nodi, gruppi = [], {}
    for n in note:
        identificatore, gruppo = per_id[n["id"]], identifica(n["id"])[1]
        testo = mappa._leggi(radice, n["percorso"])
        meta, corpo = separa_frontmatter(testo)
        tags = meta.get("tags") or meta.get("tag") or []
        if isinstance(tags, str):
            tags = [x.strip() for x in tags.split(",") if x.strip()]
        fonti = meta.get("fonti") or []
        if isinstance(fonti, str):
            fonti = [fonti]
        correlati = []
        for grezzo in mappa.LINK_WIKI.findall(corpo):             # [[nome|etichetta]] -> la stella, se esiste
            bersaglio = grezzo.split("|")[0].strip()
            # Stesso ordine di legami(): prima il nome in tutta la cartella, poi il gruppo della nota.
            candidati = [per_nome.get(bersaglio.lower())] if "/" not in bersaglio else []
            candidati.append(bersaglio if "/" in bersaglio else gruppo + "/" + bersaglio)
            correlati.append(next((c for c in candidati if c in per_id.values()), grezzo.strip()))
        nodi.append({
            "id": identificatore, "wiki": gruppo, "titolo": n["titolo"], "desc": descrizione(corpo, meta),
            "tags": tags, "corpo": corpo.strip(), "correlati": correlati, "fonti": sorted(set(fonti)), "in": 0,
        })
        gruppi.setdefault(gruppo, 0)
        gruppi[gruppo] += 1
    archi, entranti = legami(radice, note, per_id, per_nome)
    for n in nodi:
        n["in"] = entranti.get(n["id"], 0)

    # le fonti: documenti in raw/ citati nel frontmatter degli articoli, legati a chi li citano
    fonti, fonti_archi = {}, []
    for a in nodi:
        for f in a["fonti"]:
            if f not in fonti:
                fonti[f] = {"id": f, "titolo": etichetta_fonte(f), "n": 0, "desc": f}
                fonti[f].update(info_fonte(radice, f))
            fonti[f]["n"] += 1
            fonti_archi.append([f, a["id"]])
    # dentro le note, punta ai file immagine rinominati alla compilazione (convenzione del second brain)
    citazioni_nota = {}
    for a in nodi:
        note_testo = [x for x in a["fonti"] if x.lower().endswith(".md")]
        immagini = [x for x in a["fonti"] if re.search(r"\.(jpg|jpeg|png|gif|webp)$", x, re.I)]
        for nota in note_testo:
            posto = citazioni_nota.setdefault(nota, {})
            for im in immagini:
                posto.setdefault(base_allegato(im), []).append(im)
    for f in fonti.values():
        if f.get("genere") != "testo" or not f.get("testo"):
            continue
        testo = f["testo"]
        for base, elenco in citazioni_nota.get(f["id"], {}).items():
            if not elenco:
                continue
            finale = re.sub(r"\.(jpg|jpeg|png|gif|webp)$", "", elenco[0].split("/")[-1], flags=re.I)
            testo = re.sub(re.escape(base) + r"(?=\.(?:jpg|jpeg|png|gif|webp))", finale, testo, flags=re.I)
            testo = re.sub(re.escape(base.replace(" ", "%20")) + r"(?=\.(?:jpg|jpeg|png|gif|webp))",
                           finale.replace(" ", "%20"), testo, flags=re.I)
        f["testo"] = testo

    ordine = sorted(gruppi, key=lambda g: (-gruppi[g], g))
    return {
        "aggiornato": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "wiki": [{"id": g, "nome": g.replace("-", " "), "colore": COLORI[i % len(COLORI)], "n": gruppi[g]}
                 for i, g in enumerate(ordine)],
        "nodi": nodi,
        "archi": archi,
        "fonti": sorted(fonti.values(), key=lambda f: (-f["n"], f["titolo"])),
        "fonti_archi": fonti_archi,
    }


ADATTATORE = """<style>
/* Due righe intere per la chat, due coppie per la mappa. */
#pannello .bottoni { grid-template-columns: repeat(2, minmax(0, 1fr)); grid-auto-rows: 36px; }
#pannello .bottoni #b-chiedi, #pannello .bottoni #b-risposta { grid-column: 1 / -1; }
#pannello .bottoni .b, #pannello .bottoni #b-chiedi {
  min-width: 0; min-height: 36px; padding: 6px 4px;
  font-size: 12px; letter-spacing: normal; line-height: 1.25; overflow-wrap: anywhere;
}
</style><script>
/* Costellazione, plugin di Hermes: dentro la scheda le quattro chiamate della pagina vanno al backend del plugin,
   firmate con la sessione della dashboard; nell'app Desktop passano dal bridge del plugin (window.parent.__COSTELLAZIONE_TRASPORTO__,
   che parla con ctx.rest e restituisce la chat come un unico blocco di eventi). Aperta fuori da entrambi, questo script non fa nulla. */
(function () {
  var SDK = (window.parent && window.parent.__COSTELLAZIONE_TRASPORTO__) || (window.parent && window.parent.__HERMES_PLUGIN_SDK__);
  if (!SDK || !SDK.authedFetch || window.parent === window) return;
  window.__COST_BLOCCO = SDK === window.parent.__COSTELLAZIONE_TRASPORTO__;
  var BASE = "/api/plugins/costellazione/pagina";
  var FILE = BASE + "/file?percorso=";
  window.fetch = function (url, opzioni) {
    opzioni = opzioni || {};
    var u = String(url);
    var o = { method: opzioni.method || "GET", headers: opzioni.headers, body: opzioni.body, signal: opzioni.signal };
    if (u.indexOf("/api/stato") >= 0) return SDK.authedFetch(BASE + "/stato", { method: "GET" });
    if (u.indexOf("/api/riscalda") >= 0) return SDK.authedFetch(BASE + "/riscalda", { method: "POST" });
    if (u.indexOf("/api/cerca") >= 0) return SDK.authedFetch(BASE + "/cerca", o);
    if (u.indexOf("/api/chiedi") >= 0) return SDK.authedFetch(BASE + "/chiedi", o);
    return Promise.reject(new Error("chiamata non prevista: " + u));
  };
  // I file (fonti, immagini) li serve il backend del plugin, che vuole la sessione: si scaricano firmati e si aprono.
  window.__COST_FILE = function (p) { return FILE + encodeURIComponent(String(p).replace(/^\\.\\.\\//, "")); };
  function scarica(url) { return SDK.authedFetch(url).then(function (r) { if (!r.ok) throw new Error(r.status); return r.blob(); }); }
  window.__COST_IMMAGINE = function (img) {
    var src = img.getAttribute("src") || "";
    if (src.indexOf(FILE) === 0 && !img.getAttribute("data-scaricata")) {
      img.setAttribute("data-scaricata", "1");
      scarica(src).then(function (b) {
        var url = URL.createObjectURL(b);
        function libera() {
          img.removeEventListener("load", libera);
          img.removeEventListener("error", libera);
          URL.revokeObjectURL(url);
        }
        img.addEventListener("load", libera);
        img.addEventListener("error", libera);
        img.src = url;
      })
        .catch(function () { if (typeof window.provaImmagine === "function") window.provaImmagine(img); });
      return;
    }
    if (typeof window.provaImmagine === "function") window.provaImmagine(img);
  };
  document.addEventListener("click", function (ev) {
    var a = ev.target && ev.target.closest ? ev.target.closest("a[href]") : null;
    if (!a) return;
    var href = a.getAttribute("href") || "";
    // I link esterni (per esempio la firma in fondo) dentro la scheda di Desktop: un <a target="_blank">
    // nell'iframe sandbox resta muto. Li apre il plugin con i mezzi dell'host (regola 8 del catalogo).
    if (/^https?:\\/\\//i.test(href) && SDK.apriEsterno) {
      ev.preventDefault();
      SDK.apriEsterno(href);
      return;
    }
    if (href.indexOf(FILE) !== 0) return;
    ev.preventDefault();
    if (window.__COST_BLOCCO && SDK.scarica) {
      if (a.dataset.scarico) return;
      a.dataset.scarico = "1";
      var originale = a.dataset.originale || a.textContent;
      a.dataset.originale = originale;
      SDK.scarica(a.getAttribute("href")).then(function (errore) {
        a.textContent = errore || originale;
      }).finally(function () { delete a.dataset.scarico; });
      return;
    }
    scarica(a.getAttribute("href")).then(function (b) { window.open(URL.createObjectURL(b), "_blank"); })
      .catch(function () {
        a.textContent = window.__COST_BLOCCO ? "Apri la dashboard web per scaricare il file" : "File non disponibile. Riprova";
      });
  }, true);
  window.__COST_ETICHETTA = function () { return SDK.etichettaFile ? SDK.etichettaFile() : "Apri il file"; };
  window.__COST_APRI = function (percorso, stato) {
    var url = window.__COST_FILE(percorso);
    if (window.__COST_BLOCCO && SDK.scarica) {
      SDK.scarica(url).then(function (errore) { if (errore) stato.textContent = errore; });
    } else {
      window.open(url, "_blank", "noopener");
    }
  };
  // Senza fonti la voce "Fonti in raw 0" della legenda non dice nulla: la si toglie.
  // Appena aperta, scalda il motore (prima chiamata di un processo nuovo: trenta secondi e piu'), come fa la pagina
  // quando si tocca la casella di ricerca dopo una pausa.
  document.addEventListener("DOMContentLoaded", function () {
    fetch("../api/riscalda", { method: "POST", keepalive: true }).catch(function () {});
    // L'interruttore della chat, come gli altri della barra ("Etichette: si'"): veloce = il modello risponde subito,
    // ragionata = pensa prima (l'impostazione di Hermes). Si salva nella configurazione del plugin.
    (function () {
      var b = document.getElementById("b-chiedi"), r = document.createElement("button");
      if (!b) return;
      var RADICE = BASE.replace(/\\/pagina$/, "");   // le rotte dell'interruttore stanno accanto a /pagina, non dentro
      r.id = "b-risposta"; r.type = "button"; r.className = "b"; r.textContent = "Risposta: …";
      r.title = "Veloce: il modello risponde subito, senza ragionare prima. Ragionata: pensa prima di rispondere, con l'impostazione di Hermes. La scelta resta salvata nella configurazione del plugin.";
      b.parentNode.insertBefore(r, b.nextSibling);
      var scelta = "";
      function scrivi(v) {
        scelta = v || "";
        r.textContent = "Risposta: " + (scelta === "none" ? "veloce" : (scelta ? scelta : "ragionata"));
      }
      SDK.authedFetch(RADICE + "/preferenze").then(function (x) { return x.json(); })
        .then(function (p) { if (p && p.ok) scrivi(p.ragionamento); })
        .catch(function () {});
      r.addEventListener("click", function () {
        r.disabled = true;
        var nuovo = scelta === "none" ? "" : "none";
        SDK.authedFetch(RADICE + "/preferenze/ragionamento", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ragionamento: nuovo }) })
          .then(function (x) { return x.json(); })
          .then(function (e) { if (e && e.ok) scrivi(e.ragionamento); else r.textContent = "Risposta: non salvata"; })
          .catch(function () { r.textContent = "Risposta: non salvata"; })
          .finally(function () { r.disabled = false; });
      });
    })();
    document.querySelectorAll("#legenda label").forEach(function (l) {
      if (/^Fonti in raw/.test(l.textContent) && /0$/.test(l.textContent.trim())) l.style.display = "none";
    });
  });
})();
</script>"""

# Nel modello, i percorsi dei file sono relativi alla pagina servita dal servizio: qui passano dal backend del plugin.
# Queste sostituzioni presuppongono il bridge di window.parent (__COST_FILE, __COST_APRI, __COST_ETICHETTA,
# __COST_IMMAGINE): nella pagina statica esportabile (adattatore=False) non si fanno.
SOSTITUZIONI_BRIDGE = [
    ("baseCartella() + '../' + codificaPercorso(cartella + pulito)", "window.__COST_FILE(cartella + pulito)"),
    ("a.href = '../' + x.percorso.split('/').map(encodeURIComponent).join('/');", "a.href = window.__COST_FILE(x.percorso);"),
    ("window.open('../' + c.percorso.split('/').map(encodeURIComponent).join('/'), '_blank', 'noopener')",
     "window.__COST_APRI(c.percorso, chatNota)"),
    (">Apri il file</a>", ">' + window.__COST_ETICHETTA() + '</a>"),
    ('onerror="provaImmagine(this)"', 'onerror="window.__COST_IMMAGINE(this)"'),
    ('alt="anteprima del documento">', 'alt="anteprima del documento" onerror="window.__COST_IMMAGINE(this)">'),
]
# Queste riguardano il flusso della chat e restano anche nella pagina statica (non usano il bridge).
SOSTITUZIONI_FLUSSO = [
    # il timer "cerco i passaggi… N s" della pagina si ferma solo a flusso concluso: col modello di Hermes, che
    # indugia prima del primo pezzo, la riga oscillava fra quello e "scrivo la risposta…". Si ferma ai passaggi.
    ("parti.forEach(gestisciEvento);",
     "parti.forEach(function (b) { if (b.indexOf('event: passaggi') === 0 || b.indexOf('event: attesa') === 0) "
     "clearInterval(attesa); gestisciEvento(b); });"),
    ("} else if (ev === 'errore') {",   # mentre il modello scrive: il tempo trascorso invece di una riga ferma
     "} else if (ev === 'attesa') { if (!chatOut.textContent) chatNota.textContent = 'scrivo la risposta… ' + j.s + ' s'; } else if (ev === 'errore') {"),
]
SOSTITUZIONI = SOSTITUZIONI_BRIDGE + SOSTITUZIONI_FLUSSO


def html(modello, dati_pagina, adattatore=True):
    """Il modello con i dati iniettati.

    Con ``adattatore=True`` (predefinito) aggiunge l'ADATTATORE delle chiamate in testa e devia i percorsi dei file
    al plugin. Con ``adattatore=False`` costruisce la pagina statica esportabile: niente ADATTATORE e nessuna
    sostituzione che presupponga il bridge di window.parent (percorsi/file/etichetta/pulsante apri/immagine);
    restano titolo, h1, firma e le sostituzioni del flusso della chat (timer e attesa).
    """
    testo = json.dumps(dati_pagina, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    pagina = modello.replace("@@DATI@@", testo, 1)
    pagina = pagina.replace("<title>Costellazione · second brain</title>", "<title>Costellazione</title>", 1)
    # nel prodotto il sottotitolo non parla del "second brain" personale, e la firma resta dell'autore senza il suo motto
    pagina = pagina.replace("<h1>Costellazione<span>second brain</span></h1>", "<h1>Costellazione<span>le tue note, collegate</span></h1>", 1)
    pagina = re.sub(r'<p id="firma">.*?</p>',
                    '<p id="firma"><a href="https://rosmoscato.xyz" target="_blank" rel="noopener noreferrer">Rosario Moscato</a> · Apache 2.0<br>'
                    'la chat può inviare brani al modello</p>', pagina, count=1, flags=re.S)
    for vecchio, nuovo in (SOSTITUZIONI if adattatore else SOSTITUZIONI_FLUSSO):
        pagina = pagina.replace(vecchio, nuovo)
    return pagina.replace("<head>", "<head>" + ADATTATORE, 1) if adattatore else pagina


def sostituzioni_fatte(modello, pagina):
    """Se le sostituzioni dei percorsi sono avvenute (per i test: il modello e' usato tal quale)."""
    return {vecchio: (vecchio not in modello or nuovo in pagina) for vecchio, nuovo in SOSTITUZIONI}


def cornice(evento, dato):
    """Un blocco del flusso della chat, nel formato che la pagina aspetta (``event:`` + ``data:`` JSON)."""
    return f"event: {evento}\ndata: {json.dumps(dato, ensure_ascii=False)}\n\n"


def annota(api, riga):
    """Una riga nel registro del plugin (``HERMES_HOME/logs/costellazione.log``): i tempi della chat.

    Il registro generale di Hermes non vede le chiamate al modello fatte da qui: alla prima domanda da 288 s di Ros
    (21/12) non corrispondeva nessuna riga che lo spiegasse. Da allora qui si scrive quanto si e' aspettato."""
    try:
        casa = getattr(api, "casa", None)
        if not casa:
            return
        percorso = Path(casa) / "logs" / "costellazione.log"
        percorso.parent.mkdir(parents=True, exist_ok=True)
        with open(percorso, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {riga}\n")
    except Exception:
        pass


def _ritmo(generatore, inizio, passo=1.0):
    """Il flusso del modello con un ``('attesa', secondi trascorsi)`` per ogni secondo senza pezzi.

    Il modello di Hermes risponde in un blocco solo: senza questo la pagina resterebbe ferma su "ora scrivo la
    risposta" per tutto il tempo della scrittura."""
    import queue
    import threading

    coda = queue.Queue()

    def lavora():
        try:
            for tipo, dato in generatore:
                coda.put((tipo, dato))
        except Exception as e:  # lo rilancia nel filo del generatore, dove c'e' la gestione degli errori
            coda.put(("__errore__", e))
        finally:
            coda.put(None)

    from contextvars import copy_context
    threading.Thread(target=copy_context().run, args=(lavora,), daemon=True).start()
    while True:
        try:
            elemento = coda.get(timeout=passo)
        except queue.Empty:
            yield ("attesa", round(time.time() - inizio))
            continue
        if elemento is None:
            return
        if elemento[0] == "__errore__":
            raise elemento[1]
        yield elemento


def eventi_chat(api, domanda, max_token):
    """Il flusso della chat per la pagina: ``passaggi``, ``pezzo``…, ``senza_contesto``, ``fine`` (o ``errore``).

    Stesso recupero e stesso modello della scheda (``api.prepara_chat`` + ``api.flusso_chat``): cambia solo la forma
    della risposta, che qui e' un flusso di eventi come nel servizio del second brain, piu' un evento ``attesa`` al
    secondo mentre il modello scrive (il tempo trascorso dalla domanda).
    """
    inizio = time.time()
    try:
        domanda = domanda.strip()[:300]
        prepara = api.prepara_chat(domanda)
        citazioni = [{"n": p["n"], "titolo": p["titolo"], "sezione": p.get("sezione"), "percorso": p["percorso"], "id": p["id"]}
                     for p in prepara["passaggi"]]
        modo = getattr(getattr(api, "cliente", None), "ragionamento", None) or "hermes"
        percorso = "diretta" if prepara.get("costruttore") is None else "riscritta"
        tempi = (f"query {prepara.get('tempo_query')} s ({percorso}) · QMD {prepara.get('qmd_tempo')} s"
                 f" · ragionamento richiesto {modo}")
        if not prepara["passaggi"]:
            yield cornice("senza_contesto", {"risposta": "La knowledge base non copre questa domanda."})
            yield cornice("fine", {"secondi": round(time.time() - inizio, 2), "modello": None, "costo": None, "credito": None})
            annota(api, f"pagina · senza contesto · recupero {prepara['tempo_recupero']} s · {tempi}")
            return
        yield cornice("passaggi", {"citazioni": citazioni, "qmd_tempo": prepara.get("qmd_tempo"),
                                  "tempo_query": prepara.get("tempo_query"), "tempo_recupero": prepara["tempo_recupero"]})
        info = {}
        primo, pezzi, caratteri = None, 0, 0
        for tipo, dato in _ritmo(api.flusso_chat(api.messaggi_chat(domanda, prepara["passaggi"]), max_token), inizio):
            if tipo == "attesa":
                yield cornice("attesa", {"s": dato})
            elif tipo == "pezzo":
                if primo is None:
                    primo = time.time() - inizio
                pezzi += 1
                caratteri += len(dato)
                yield cornice("pezzo", {"t": dato})
            else:
                info = dato or {}
        riga = (f"pagina · recupero {prepara['tempo_recupero']} s · primo pezzo "
                + (f"{primo:.1f} s" if primo is not None else "nessuno")
                + f" · totale {time.time() - inizio:.1f} s · via {info.get('via')} · modello {info.get('modello')}"
                + f" · {pezzi} pezzi, {caratteri} caratteri")
        annota(api, riga + " · " + tempi)
        yield cornice("fine", {"secondi": round(time.time() - inizio, 2), "modello": info.get("modello"),
                               "provider": info.get("provider"), "costo": None, "credito": None})
    except Exception as e:  # mai un traceback verso il browser
        annota(api, f"pagina · errore dopo {time.time() - inizio:.1f} s: {type(e).__name__}: {getattr(e, 'messaggio', e)}"[:300])
        yield cornice("errore", {"errore": f"{type(e).__name__}: {getattr(e, 'messaggio', e)}"[:300]})