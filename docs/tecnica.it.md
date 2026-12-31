# Costellazione: note tecniche

[Guida rapida](quick-start.md#guida-rapida) · [Torna alla panoramica](../README.it.md)

## In Hermes Desktop

- Cerca **Costellazione** nella palette dei comandi oppure usa la voce nella barra laterale.
- Scegli **Auto**, **Italiano** o **English** nel plugin. Auto segue Hermes e usa l'inglese se la lingua non è supportata. La scelta resta sul dispositivo e non cambia Hermes né traduce le note. La nuova lingua si applica subito ai comandi e alla spia. Per applicarla anche alla mappa aperta, usa **Ricarica** dopo aver terminato la chat: la ricarica azzera la conversazione nella mappa.
- Fai clic sulla spia nella barra inferiore per aprire **Stato**. All’avvio la spia controlla i vettori della raccolta configurata. Il colore sintetizza lo stato noto: verde per indice pronto, giallo per aggiornamento o vettori mancanti, rosso per errore, grigio se mancano configurazione o dati. Non è un monitor continuo di QMD.
- Per salvare una fonte usa **Scarica il file**. Desktop verifica dimensione e SHA-256 prima del salvataggio. Per file oltre 4 MiB usa la dashboard web. Aggiorna insieme plugin Desktop e backend: serve la rotta `POST /pagina/file-json` del plugin.
- **Pagina per il telefono (statica)**: **Esporta pagina** scrive `output\costellazione.html` nella cartella delle note; si apre in qualsiasi browser e sul telefono si vede a tutto schermo. Si rigenera da sola, dopo creazione, aggiornamento o indice completato, solo se il file esiste già. **Apri nel browser** e **Copia indirizzo** compaiono se in configurazione c'è `pagina_url` (l'indirizzo dove un tuo servizio pubblica la cartella). Aperta da disco il filtro per titolo funziona sempre; ricerca semantica e chat solo se la serve un servizio con `/api/cerca` e `/api/chiedi`.

## Requisiti

- Hermes Agent 1.0.7 o successivo.
- [QMD](https://github.com/tobi/qmd) 2.9 in esecuzione sulla porta 8181 (richiede Node 22): è il motore di
  ricerca. Per un archivio grande si consiglia una macchina con GPU.
- Una cartella di note Markdown.

## Configurazione

Senza nulla, il plugin legge la cartella `~/second-brain` e il motore su `localhost:8181`. Per cambiarli, un
file `costellazione.toml` nella cartella di Hermes (`~/.hermes/costellazione.toml`, oppure
`%HERMES_HOME%\costellazione.toml` su Windows); tutti i campi sono facoltativi:

```toml
cartella = "C:/Users/utente/second-brain"   # dove stanno le note (Markdown)
qmd_url = "http://localhost:8181/query"    # il motore di ricerca
collezione = "wiki"       # nome della collezione in QMD che contiene le note
passaggi = 6          # quanti brani la chat legge
max_token = 900       # lunghezza massima della risposta
# ragionamento = "none"  # facoltativo: togli il commento per scegliere Veloce
# pagina_url = "https://mio-pc.tailnet.ts.net/secondbrain/output/costellazione.html"  # facoltativo: link alla pagina statica esportata
```

`ragionamento` è lo sforzo di ragionamento chiesto al modello per la chat; senza quella riga vale
l'impostazione di Hermes. Si può anche scegliere dalla scheda, con l'interruttore **Veloce / Ragionata** accanto
alla casella della domanda: scrive (o toglie) questa riga. Il provider può adattare il livello richiesto:
per esempio, nell'adattatore Codex provato con Astra, `none` è stato tradotto in `low`.

La riscrittura della domanda ha un budget di attesa complessivo di 20 secondi. Se scade, QMD cerca
con la domanda originale. Il limite non comprende QMD né la generazione della risposta. Una chiamata
SDK già partita può terminare in seguito; al massimo due riscritture per processo restano in corso.
Il file `HERMES_HOME/logs/costellazione.log` distingue riscrittura, QMD, primo testo e durata totale.

Nessuna chiave in questo file: il plugin usa il modello configurato in Hermes. Dopo averlo modificato,
il bottone **"Rileggi la configurazione"** nella scheda lo applica senza riavviare il gateway; gli
strumenti dell'agente, che tengono una cache separata, seguono il file solo dopo un riavvio di Hermes.

## Sviluppo

Il nucleo sta in `lib/costellazione_core/` e usa solo la libreria standard. I test si lanciano dalla
radice del repository, con Python 3.11 o successivo, Node 22 e, per le API, l’ambiente Python di Hermes. Esegui i test di integrazione solo con dati di prova: alcuni richiedono QMD, un archivio specifico o chiamate a pagamento:

```bash
python tests/parita_deterministica.py   # identico al servizio da cui e' nato
python tests/accettazione_ricerca.py    # le 13 domande storiche (serve QMD)
python tests/accettazione_chat.py       # chat con citazioni (serve la chiave del gateway nel .env di Hermes)
python tests/configurazione.py          # il file di configurazione
python tests/cartella_generica.py       # il nucleo su una cartella qualsiasi di note
python tests/mappa.py                   # la costellazione: nodi, legami, firma
node tests/scheda.cjs                  # eventi della chat nella scheda, senza rete
node tests/desktop.mjs                # la metà desktop: palette, pagina dello stato, errori, inglese, pulizia (SDK simulato)
python tests/pagina.py                  # la pagina grande: dati, HTML, flusso della chat (senza rete)
python tests/flusso.py                  # la risposta a pezzi e il ragionamento per chiamata (senza rete)
python tests/preferenze.py             # l'interruttore Veloce / Ragionata (col Python dell'ambiente di Hermes)
python tests/impostazioni.py            # l'installazione guidata nella scheda
python tests/strumenti.py               # gli strumenti dell'agente, chiamati come li chiama Hermes
```

Il nucleo si può installare come pacchetto Python (`pip install .`, nome `costellazione-core`).
