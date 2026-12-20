# Costellazione

**Il tuo Second Brain per i documenti e per le note**, come plugin di [Hermes Agent](https://hermes-agent.nousresearch.com).

Costellazione indicizza una cartella di note Markdown con ricerca semantica locale, le disegna come
costellazione (una mappa in cui ogni articolo è una stella e i legami sono linee) e risponde alle domande
con **citazioni**: ogni affermazione rimanda all'articolo da cui viene.

> **Stato: in sviluppo, Fase 1 (dal 19 dicembre 2026).** Il plugin si installa già da GitHub e la sua scheda
> offre **ricerca per significato** e **chat con citazioni**. La mappa a costellazione nella scheda, gli
> strumenti per l'agente e l'installazione guidata del motore arrivano con le prossime fasi. Il registro
> aggiornato è in [`STATO.md`](STATO.md).

## Cosa fa oggi

- **Cerca**: digitare un concetto e trovare gli articoli che lo trattano, per significato e non per parola esatta.
- **Chiedi**: una chat che risponde solo con ciò che sta negli articoli, cita le fonti con `[1]`, `[2]`… e le
  elenca sotto la risposta. Usa il **modello già configurato in Hermes**, senza chiavi nuove.
- **Tutto in locale**: note, indice e modello di embedding restano sul computer.

In arrivo: la costellazione nella scheda (cliccando una stella si apre l'articolo), gli strumenti
`costellazione_cerca` e `costellazione_chiedi` per l'agente, la pagina nell'app Desktop.

## Requisiti

- Hermes Agent 1.0.7 o successivo.
- [QMD](https://github.com/tobi/qmd) 2.9 in esecuzione sulla porta 8181 (richiede Node 22): è il motore di
  ricerca. Per un archivio grande si consiglia una macchina con GPU.
- Una cartella di note Markdown.

## Installazione

```bash
hermes plugins install rosariomoscato/costellazione
```

Poi nella dashboard di Hermes: `http://127.0.0.1:<porta>/costellazione`.

## Configurazione

Senza nulla, il plugin legge la cartella `~/second-brain` e il motore su `http://localhost:8181`. Per
cambiarli, un file `costellazione.toml` nella cartella di Hermes (`~/.hermes/costellazione.toml`, oppure
`%HERMES_HOME%\costellazione.toml` su Windows); tutti i campi sono facoltativi:

```toml
cartella = "C:/Users/utente/second-brain"   # dove stanno le note (Markdown)
qmd_url = "http://localhost:8181/query"    # il motore di ricerca
passaggi = 6          # quanti brani la chat legge
max_token = 900       # lunghezza massima della risposta
```

Nessuna chiave in questo file: il plugin usa il modello configurato in Hermes. Dopo averlo modificato,
il bottone **"Rileggi la configurazione"** nella scheda lo applica senza riavviare.

## Sviluppo

Il nucleo sta in `lib/costellazione_core/` e usa solo la libreria standard. I test si lanciano dalla
radice del repository, con un Python 3.11 o successivo:

```bash
python tests/parita_deterministica.py   # identico al servizio da cui e' nato
python tests/accettazione_ricerca.py    # le 13 domande storiche (serve QMD)
python tests/accettazione_chat.py       # chat con citazioni (serve la chiave del gateway nel .env di Hermes)
python tests/configurazione.py          # il file di configurazione
```

Il nucleo si può installare come pacchetto Python (`pip install .`, nome `costellazione-core`).

## Per chi

Chi usa Hermes e ha note in Markdown (Obsidian, UpNote esportata, repository di documentazione).
In seguito, i pacchetti per professionisti: **Costellazione Legal** e **Costellazione Fisco**, per interrogare
contratti, sentenze e documenti di studio con citazioni precise fino alla pagina.

## Modello

Open core: il nucleo è libero, con licenza [Apache 2.0](LICENSE). I pacchetti verticali e il supporto sono a pagamento.

## Documenti

- [`PIANO.md`](PIANO.md): piano di prodotto, fasi e criteri di accettazione.
- [`STATO.md`](STATO.md): registro di ciò che è fatto e di ciò che resta.

---

*Your Second Brain for documents and notes, as a Hermes Agent plugin. Local semantic search over a folder
of Markdown notes, a constellation map of how topics connect, and a chat that answers only from your articles,
with citations. Work in progress, phase 1 since 19 December 2026. Open core, Apache 2.0.*
