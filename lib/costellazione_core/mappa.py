"""La costellazione: le note come stelle, i legami come linee.

Nodi: i file Markdown della cartella (titolo = primo ``# `` del file, altrimenti il nome; gruppo = prima cartella).
Legami, due famiglie:
- **espliciti**: link dentro le note verso altre note (``[[nota]]`` e ``](percorso.md)``);
- **semantici**: per ogni nota si chiede al motore di ricerca (QMD) chi le assomiglia e si collegano i primi vicini.

La costruzione dei legami semantici costa una ricerca per nota (qualche decimo di secondo l'una): si fa
una volta sola e si conserva il risultato con una ``firma`` della cartella, che cambia quando cambiano le note.
"""
from __future__ import annotations

import hashlib
import re
import time
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote

from .api import ESCLUSI, ErroreApi, _http, pulisci_titolo

LINK_WIKI = re.compile(r"\[\[([^\]|#]+)(?:[|#][^\]]*)?\]\]")
LINK_MD = re.compile(r"\]\(([^)\s]+\.md)(?:#[^)]*)?\)")
MASSIMA_LETTURA = 200_000


def elenco_note(radice, massimo=600):
    """Le note della cartella: percorso relativo (con /), titolo e gruppo. Stessa scelta di ``_titoli_generici``."""
    radice = Path(radice)
    if not radice.is_dir():
        return []
    try:
        file_note = [p for p in sorted(radice.rglob("*.md"))
                     if not ESCLUSI.search(p.relative_to(radice).as_posix())
                     and not any(x.startswith(".") or x == "node_modules" for x in p.relative_to(radice).parts)]
    except OSError:
        return []
    note = []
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
        relativo = p.relative_to(radice).as_posix()
        parti = relativo[:-3].split("/")
        note.append({
            "id": relativo[:-3],
            "percorso": relativo,
            "titolo": titolo or pulisci_titolo(p.stem.replace("_", " ")),
            "gruppo": parti[0] if len(parti) > 1 else "note",
        })
    return note


def firma_cartella(radice, note):
    """Cambia quando cambiano numero o data di modifica delle note."""
    h = hashlib.sha256()
    for n in note:
        try:
            h.update(f"{n['percorso']}|{(Path(radice) / n['percorso']).stat().st_mtime_ns}".encode("utf-8"))
        except OSError:
            h.update(n["percorso"].encode("utf-8"))
    return h.hexdigest()[:16]


def _leggi(radice, percorso):
    try:
        with open(Path(radice) / percorso, encoding="utf-8", errors="replace") as fh:
            return fh.read(MASSIMA_LETTURA)
    except OSError:
        return ""


def legami_espliciti(radice, note):
    """Link da una nota a un'altra: ``[[nome]]`` (per nome del file, senza percorso) e ``](percorso.md)`` relativo."""
    per_id = {n["id"]: n for n in note}
    per_stem = defaultdict(list)
    for n in note:
        per_stem[Path(n["id"]).name.lower()].append(n["id"])
    archi = set()
    for n in note:
        testo = _leggi(radice, n["percorso"])
        bersagli = [b.strip() for b in LINK_WIKI.findall(testo)] + [b.strip() for b in LINK_MD.findall(testo)]
        for b in bersagli:
            b = unquote(b).replace("\\", "/").strip().rstrip("/")
            candidati = []
            if "/" in b or b.lower().endswith(".md"):
                base = Path(n["id"]).parent
                risolto = Path(base, b).as_posix()
                candidati = [risolto[:-3] if risolto.lower().endswith(".md") else risolto,
                             Path(b).as_posix()[:-3] if b.lower().endswith(".md") else b]
            else:
                candidati = per_stem.get(b.lower(), [])
            for c in candidati:
                if c in per_id and c != n["id"]:
                    archi.add(tuple(sorted((n["id"], c))))
                    break
    return archi


def legami_semantici(api, note, vicini=2, massimo_note=400, progresso=None):
    """Per ogni nota, i primi vicini secondo il motore di ricerca. Una ricerca per nota."""
    collezioni = api.opzione("SB_QMD_COLLEZIONE").split(",")
    per_suffix = {}
    for n in note:
        per_suffix.setdefault(n["id"], n["id"])
        per_suffix.setdefault(Path(n["id"]).name.lower(), n["id"])
    archi = set()
    totale = min(len(note), massimo_note)
    for i, n in enumerate(note[:massimo_note]):
        if progresso:
            progresso(i + 1, totale)
        try:
            risposta = _http(api.opzione("SB_QMD_URL"), {
                "searches": [{"type": "lex", "query": n["titolo"]}],
                "collections": [c.strip() for c in collezioni if c.strip()],
                "limit": vicini + 3, "rerank": False,
            }, timeout=30)
        except ErroreApi:
            continue
        trovati = 0
        for r in (risposta or {}).get("results") or []:
            percorso = str(r.get("file") or "")
            if percorso.startswith("qmd://"):
                percorso = percorso[len("qmd://"):]
                if "/" in percorso:
                    percorso = percorso.split("/", 1)[1]
            percorso = unquote(percorso).replace("\\", "/")
            if percorso.lower().endswith(".md"):
                percorso = percorso[:-3]
            if percorso.startswith("wiki/"):
                percorso = percorso[len("wiki/"):]
            altro = per_suffix.get(percorso) or per_suffix.get(Path(percorso).name.lower())
            if not altro or altro == n["id"]:
                continue
            archi.add(tuple(sorted((n["id"], altro))))
            trovati += 1
            if trovati >= vicini:
                break
    return archi


def costellazione(api, radice, vicini=2, massimo_note=400, progresso=None):
    """Nodi con grado, archi (espliciti + semantici), firma e tempo di costruzione."""
    inizio = time.time()
    note = elenco_note(radice)
    grado = defaultdict(int)
    archi = legami_espliciti(radice, note)
    semantici = legami_semantici(api, note, vicini=vicini, massimo_note=massimo_note, progresso=progresso)
    for a, b in archi | semantici:
        grado[a] += 1
        grado[b] += 1
    nodi = [{**n, "grado": grado[n["id"]]} for n in note]
    return {
        "nodi": nodi,
        "archi": sorted(list(a) for a in (archi | semantici)),
        "espliciti": len(archi),
        "semantici": len(semantici - archi),
        "firma": firma_cartella(radice, note),
        "aggiornato": time.strftime("%d/%m/%Y %H:%M"),
        "tempo": round(time.time() - inizio, 1),
    }
