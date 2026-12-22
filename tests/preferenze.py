"""Le rotte dell'interruttore Veloce / Ragionata (lettura e scrittura della preferenza), senza rete.

Serve un Python con fastapi e pydantic, quello dell'ambiente di Hermes: altrimenti lo script si salta da solo.
La casa di Hermes e' una cartella temporanea: il file vero non si tocca mai.
Uso: <python di Hermes> tests/preferenze.py
"""
import os
import sys
import tempfile
from pathlib import Path

QUI = Path(__file__).resolve().parent
sys.path.insert(0, str(QUI.parent / "lib"))   # solo lib/: la radice ha tools.py, che oscurerebbe il pacchetto tools di Hermes
try:
    from fastapi import APIRouter  # noqa: F401
    from pydantic import BaseModel  # noqa: F401
except ImportError as e:
    print(f"preferenze: saltato (manca {e.name}): serve il Python dell'ambiente di Hermes")
    sys.exit(0)

esiti = []


def controllo(nome, ok, dettaglio=""):
    esiti.append(bool(ok))
    print(f"{'OK ' if ok else 'NO '} {nome} {dettaglio}")


with tempfile.TemporaryDirectory() as cartella:
    casa = Path(cartella) / "casa"          # la casa di Hermes della prova
    note = Path(cartella) / "note"          # la cartella delle note della prova
    (note / "wiki" / "g").mkdir(parents=True)
    (note / "wiki" / "g" / "a.md").write_text("# A\n\nProva.\n", encoding="utf-8")
    casa.mkdir()
    os.environ["COSTELLAZIONE_RADICE"] = str(note)
    for k in list(os.environ):
        if k.startswith("SB_"):
            del os.environ[k]

    sys.path.insert(0, str(QUI.parent / "dashboard"))
    import plugin_api  # noqa: E402

    plugin_api._casa = lambda: casa       # mai la casa vera: e' la prova del 20/12 che ha scritto nel file vero
    plugin_api._NUCLEO_API = None
    file_cfg = casa / "costellazione.toml"

    p = plugin_api.preferenze()
    controllo("all'inizio vale l'impostazione di Hermes (stringa vuota), e il file non nasce",
              p == {"ok": True, "ragionamento": ""} and not file_cfg.exists(), f"| {p}")

    r = plugin_api.imposta_ragionamento(plugin_api.Ragionamento(ragionamento=" none "))
    p = plugin_api.preferenze()
    controllo("Veloce: scritto nel file, e il nucleo lo rilegge subito",
              r.get("ok") and r.get("ragionamento") == "none" and p.get("ragionamento") == "none"
              and file_cfg.read_text(encoding="utf-8") == 'ragionamento = "none"\n', f"| {r} {p}")
    api = plugin_api._api_nucleo()
    controllo("Veloce: la chiamata al modello chiederebbe il ragionamento spento", api.cliente._sforzo() == {"effort": "none"})

    r = plugin_api.imposta_ragionamento(plugin_api.Ragionamento(ragionamento=""))
    p = plugin_api.preferenze()
    api = plugin_api._api_nucleo()
    from unittest.mock import patch
    from types import SimpleNamespace
    with patch.dict(sys.modules, {"hermes_cli.config": SimpleNamespace(load_config=lambda: {"agent": {"reasoning_effort": "high"}})}):
        ereditato = api.cliente._sforzo()
    controllo("Ragionata: la riga si toglie e il livello corrente di Hermes viene inoltrato",
              r.get("ok") and p.get("ragionamento") == "" and ereditato == {"effort": "high"}
              and file_cfg.read_text(encoding="utf-8") == "", f"| {r} {p}")

    file_cfg.write_text("passaggi = 4\n", encoding="utf-8")
    plugin_api.imposta_ragionamento(plugin_api.Ragionamento(ragionamento="none"))
    plugin_api.imposta_ragionamento(plugin_api.Ragionamento(ragionamento=""))
    controllo("le altre righe del file restano come erano", file_cfg.read_text(encoding="utf-8") == "passaggi = 4\n",
              f"| {file_cfg.read_text(encoding='utf-8')!r}")
    r = plugin_api.imposta_ragionamento(plugin_api.Ragionamento(ragionamento="molto"))
    controllo("un valore fuori scala viene rifiutato senza toccare il file",
              r.get("ok") is False and "non valido" in r.get("errore", "")
              and file_cfg.read_text(encoding="utf-8") == "passaggi = 4\n", f"| {r}")
    plugin_api._NUCLEO_API = None
    api = plugin_api._api_nucleo()
    controllo("riligato il nucleo, valgono anche le altre righe del file", api.opzione("SB_CHIEDI_PASSAGGI") == "4",
              f"| {api.opzione('SB_CHIEDI_PASSAGGI')!r}")
    # Il gateway può rimontare la dashboard lasciando in memoria il vecchio nucleo.
    from unittest.mock import patch
    with patch.object(plugin_api._nucleo().pagina, 'ADATTATORE', '<!-- vecchia revisione -->'):
        risultato = plugin_api.pagina_integra()
        html = risultato.get('html', '')
        controllo('rimontaggio: modello e adattatore della versione installata',
                  risultato.get('ok') and '__COSTELLAZIONE_TRASPORTO__' in html
                  and 'micro-costellazione' in html and 'vecchia revisione' not in html)
    # Il gateway calcola l'impronta del plugin solo dai .py: la firma della pagina comprende anche
    # la data del modello, cosi' un modello aggiornato si riflette senza riavvio.
    firma_prima = plugin_api._PAGINA["firma"]
    modello = plugin_api.QUI / "pagina" / "costellazione-modello.html"
    stato = modello.stat()
    vecchio = stato.st_mtime_ns
    try:
        os.utime(modello, ns=(vecchio, vecchio + 1000000))
        plugin_api._pagina_html()
        controllo("la firma della pagina cambia quando cambia la data del modello",
                  plugin_api._PAGINA["firma"] != firma_prima, f"| {firma_prima!r} -> {plugin_api._PAGINA['firma']!r}")
    finally:
        os.utime(modello, ns=(stato.st_atime_ns, vecchio))
    i = plugin_api._impostazioni()
    controllo("anche il pannello di configurazione mostra la preferenza", i.get("ok") and i.get("ragionamento") == "",
              f"| {i.get('ragionamento')!r}")

    altra = casa.parent / 'altra'
    altra.mkdir()
    prima = file_cfg.read_bytes()
    esito = plugin_api.imposta_cartella(plugin_api.Cartella(cartella=str(altra)))
    controllo('cartella vuota: nessuna scrittura', not esito['ok'] and file_cfg.read_bytes() == prima)
    (altra / 'nuova.md').write_text('# Nuova', encoding='utf-8')
    esito = plugin_api.imposta_cartella(plugin_api.Cartella(cartella=str(altra)))
    controllo('cartella confermata: nuova radice, cache invalidata e opzioni conservate',
              esito['ok'] and plugin_api._api_nucleo().radice == altra
              and plugin_api._PAGINA['html'] is None and 'passaggi = 4' in file_cfg.read_text())
    import tomllib
    win = r'C:\Users\Test\note'
    plugin_api._nucleo().config.scrivi({'cartella': win}, percorso=file_cfg)
    controllo('TOML: percorso Windows riletto senza alterazioni', tomllib.loads(file_cfg.read_text())['cartella'] == win)


print(f"\npreferenze: {sum(esiti)}/{len(esiti)}")
sys.exit(0 if all(esiti) else 1)