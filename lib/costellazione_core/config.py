"""Configurazione esplicita di Costellazione.

Precedenza dei valori: **scelti dal chiamante** (per esempio dal file) > ambiente del processo > ``.env`` >
predefiniti del nucleo. Senza file tutto resta come prima.

Il file e' in TOML, con nomi leggibili (tutti facoltativi)::

    cartella = "C:/Users/utente/second-brain"   # dove stanno le note (Markdown)
    qmd_url = "http://localhost:8181/query"    # il motore di ricerca
    qmd_health = "http://localhost:8181/health"
    passaggi = 6          # quanti brani la chat legge
    max_token = 900       # lunghezza massima della risposta
    ragionamento = "none"  # sforzo di ragionamento della chat: none, low, medium…; senza riga vale quello di Hermes
    pagina_url = "http://localhost:8180/costellazione.html"  # pagina statica esportata; vuota = spenta

Percorso predefinito: ``HERMES_HOME/costellazione.toml`` (oppure ``~/.hermes/costellazione.toml``).
Qui dentro **nessun segreto**: le chiavi restano nel ``.env`` di Hermes.
"""
from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

NOMI = {   # nome nel file -> variabile che il nucleo legge
    "qmd_url": "SB_QMD_URL",
    "qmd_health": "SB_QMD_HEALTH",
    "collezione": "SB_QMD_COLLEZIONE",
    "qmd_ambiente": "SB_QMD_AMBIENTE",
    "passaggi": "SB_CHIEDI_PASSAGGI",
    "max_token": "SB_CHIEDI_MAX_TOKEN",
    "caratteri": "SB_CHIEDI_CARATTERI",
    "ricerche_al_minuto": "SB_RICERCHE_AL_MINUTO",
    "chiedi_al_minuto": "SB_CHIEDI_AL_MINUTO",
    "ragionamento": "SB_RAGIONAMENTO",
    "pagina_url": "SB_PAGINA_URL",   # indirizzo della pagina statica esportata (vuoto = spento)
}
INTERI = {"passaggi", "max_token", "caratteri", "ricerche_al_minuto", "chiedi_al_minuto"}


@dataclass
class Configurazione:
    cartella: str | None = None            # cartella delle note, se scelta esplicitamente
    valori: dict = field(default_factory=dict)
    sorgente: str = "predefiniti"          # "file", "ambiente" o "predefiniti"
    percorso: str | None = None
    avvisi: list = field(default_factory=list)


def percorso_predefinito():
    casa = Path(os.environ.get("HERMES_HOME") or Path.home() / ".hermes")
    return casa / "costellazione.toml"


def carica(percorso=None):
    """Legge il file di configurazione, se c'e'. Gli errori non fermano mai il nucleo: diventano avvisi."""
    percorso = Path(percorso) if percorso else percorso_predefinito()
    cfg = Configurazione(percorso=str(percorso))
    if not percorso.is_file():
        if os.environ.get("COSTELLAZIONE_RADICE"):
            cfg.sorgente = "ambiente"
        return cfg
    try:
        with open(percorso, "rb") as f:
            dati = tomllib.load(f)
    except (tomllib.TOMLDecodeError, OSError) as e:
        cfg.avvisi.append(f"file di configurazione non leggibile: {e}")
        return cfg
    cfg.sorgente = "file"
    if dati.get("cartella"):
        cfg.cartella = str(dati["cartella"])
    for nome, chiave in NOMI.items():
        if nome not in dati:
            continue
        valore = dati[nome]
        if nome in INTERI:
            try:
                valore = int(valore)
            except (TypeError, ValueError):
                cfg.avvisi.append(f"{nome}: serve un numero intero, valore ignorato")
                continue
        cfg.valori[chiave] = str(valore)
    sconosciuti = sorted(set(dati) - {"cartella"} - set(NOMI))
    if sconosciuti:
        cfg.avvisi.append("chiavi ignorate: " + ", ".join(sconosciuti))
    return cfg


def scrivi(valori, percorso=None):
    """Scrive nel file le chiavi date (nomi leggibili: ``cartella``, ``collezione``...), conservando le altre
    righe e i commenti. Le stringhe fra virgolette, i numeri senza. Ritorna il percorso scritto."""
    import json
    import re

    percorso = Path(percorso) if percorso else percorso_predefinito()
    righe = percorso.read_text(encoding="utf-8").splitlines() if percorso.is_file() else []
    for chiave, valore in valori.items():
        if valore is None:
            continue
        linea = f"{chiave} = {int(valore)}" if isinstance(valore, int) or (isinstance(valore, str) and valore.isdigit()) \
            else f'{chiave} = {json.dumps(str(valore), ensure_ascii=False)}'
        for i, r in enumerate(righe):
            if re.match(rf"\s*{re.escape(chiave)}\s*=", r):
                righe[i] = linea
                break
        else:
            righe.append(linea)
    percorso.parent.mkdir(parents=True, exist_ok=True)
    percorso.write_text("\n".join(righe) + "\n", encoding="utf-8")
    return percorso


# Quanto il modello ragiona prima di rispondere, come lo chiede Hermes: stringa vuota = la sua impostazione.
RAGIONAMENTI = ("", "none", "minimal", "low", "medium", "high")


def imposta_ragionamento(valore, percorso=None):
    """Scrive la riga ``ragionamento`` nel file di configurazione (le altre restano), o la toglie con una stringa
    vuota (vale l'impostazione di Hermes). Ritorna ``(ok, percorso)`` oppure ``(False, messaggio)``."""
    import re

    valore = (valore or "").strip().lower()
    if valore not in RAGIONAMENTI:
        return False, "valore non valido: uno fra " + ", ".join(repr(v) if v else '""' for v in RAGIONAMENTI)
    percorso = Path(percorso) if percorso else percorso_predefinito()
    if valore:
        return True, scrivi({"ragionamento": valore}, percorso=percorso)
    if percorso.is_file():   # la riga si toglie, il resto del file resta com'e'
        righe = percorso.read_text(encoding="utf-8").splitlines()
        nuove = [r for r in righe if not re.match(r"\s*ragionamento\s*=", r)]
        if len(nuove) != len(righe):
            percorso.write_text(("\n".join(nuove) + "\n") if nuove else "", encoding="utf-8")
    return True, percorso
