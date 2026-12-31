# <img src="docs/brand/icona-64.png" width="36" height="36" alt=""> Costellazione

[English](README.md) · [Guida rapida](docs/quick-start.md#guida-rapida) · [Novità](CHANGELOG.md)

**Esplora le tue note Markdown su una mappa e verifica le risposte aprendo le fonti.** Costellazione è un plugin per [Hermes Agent](https://hermes-agent.nousresearch.com). Puoi partire da una normale cartella di file Markdown, anche esportati da UpNote o da un altro programma.

![Nove note di astronomia, undici collegamenti e quattro cartelle distinte per colore](docs/costellazione.png)

## Prova con nove note

```sh
hermes plugins install rosariomoscato/costellazione
```

È un’**anteprima da GitHub**, non una release del catalogo. Esamina il codice prima di attivare il plugin. L’installer avverte «custom (unreviewed) source»: è atteso per un plugin della comunità. Rispondi **y** a «Enable 'costellazione' now?» per attivarlo durante l’installazione. In Hermes Desktop apri **Agents → Hermes → Plugins**: il backend `costellazione` e la voce separata **Costellazione** in fondo alla pagina sono già attivi; se hai risposto **N**, attivali entrambi. Nella dashboard web trovi la scheda sotto **Plugins**.

1. Copia la [cartella dimostrativa di astronomia](demo/astronomy) dal plugin installato in una posizione scrivibile, conservando le sottocartelle. Sta nella cartella dei dati di Hermes: `%LOCALAPPDATA%\hermes\plugins\costellazione\demo\astronomy` su Windows, `~/.hermes/plugins/costellazione/demo/astronomy` su Linux.
2. Apri **Costellazione** dalla barra laterale a sinistra (oppure **Search** → «Costellazione: apri la pagina»), vai su **Stato**, scegli **Apri un Second Brain esistente**, seleziona la copia e premi **Salva cartella**. Cambi la cartella attiva, non la raccolta QMD. Se hai già un archivio, prova la demo su un’installazione Hermes separata, non su un secondo profilo dello stesso gateway: con Hermes Desktop 1.0.8 e gateway 1.1.2 da lì il plugin è risultato capace di leggere la configurazione del profilo predefinito.
3. Apri la mappa, scrivi `Tides` e seleziona il risultato. Segui **Orbits and Gravity** per leggere la nota collegata in un’altra cartella.

![La nota Tides aperta con il collegamento a Orbits and Gravity](docs/nota-aperta.png)

Le schermate mostrano la mappa in inglese. Le undici linee corrispondono ai collegamenti scritti nelle note. Per esplorare la mappa e filtrare i titoli non serve avviare il motore di ricerca. Per ricerca semantica e chat segui la [guida rapida](docs/quick-start.md#guida-rapida).

## Fai una domanda e controlla la risposta

Con la raccolta giusta indicizzata in QMD e un modello configurato in Hermes, prova: **«Perché le maree sono più intense quando Sole, Terra e Luna sono allineati?»** Apri una citazione numerata e confronta la risposta con il brano. La citazione aiuta a verificare un’affermazione, non ne garantisce la correttezza.

- **Cerca** trova brani pertinenti anche se usano parole diverse. La mappa può mostrare anche legami per somiglianza.
- **Chiedi** usa il modello di Hermes. *Ragionata* ne eredita le impostazioni. *Veloce* richiede meno ragionamento, se il provider lo consente. La dashboard web può mostrare la risposta mentre arriva; Desktop la mostra tutta insieme.
- **Strumenti per l’agente:** `costellazione_stato` controlla l’archivio, `costellazione_cerca` cerca nelle note e `costellazione_chiedi` risponde con citazioni.

## Parti dai documenti

Scegli una cartella di fonti e una destinazione separata. Controlla l’anteprima prima di creare l’archivio. **Rapida** copia gli originali in `raw/` e crea localmente schede Markdown in `wiki/documenti/`. **Intelligente** può aggiungere sintesi e confronti dopo la conferma. Gli aggiornamenti preservano le schede modificate a mano e quelle delle fonti non più presenti.

Puoi importare Markdown e testo UTF-8, paragrafi DOCX e PDF testuali con `pdftotext` o `pypdf`. Non è previsto l’OCR. Limiti per lotto: 100 file, 32 MB totali, 8 MB e 180.000 caratteri per file. In modalità Intelligente: fino a sei fonti e 24.000 caratteri estratti in totale.

## Dove vanno i dati

I file e l’indice QMD locale restano sulla macchina. **Le chiamate ai modelli possono inviare testo all’esterno.** La riscrittura può inviare la domanda, la chat i brani recuperati e l’importazione Intelligente l’intero testo estratto. Controlla i provider principali e di riserva configurati in Hermes e i relativi costi. Nel file TOML non serve una chiave separata.

**Esporta pagina** scrive `output/costellazione.html` nell’archivio. Contiene il testo delle note: proteggilo come proteggeresti gli originali. Da disco funzionano mappa e filtro per titolo. Ricerca semantica e chat richiedono un servizio compatibile con `/api/cerca` e `/api/chiedi`. Impostare `pagina_url` non avvia un server.

## Sviluppo e segnalazioni

Provato su Windows con Hermes Desktop 1.0.8 e Hermes Agent 1.1.2. Il [nucleo Python](https://github.com/rosariomoscato/costellazione/tree/main/lib/costellazione_core) richiede Python 3.11 o successivo e si installa dal repository con `pip install .`. Il test `node tests/desktop.mjs` simula l’SDK Desktop. Consulta le [note tecniche](docs/tecnica.it.md) per configurazione e altri test.

Per [segnalare un problema o proporre un’idea](https://github.com/rosariomoscato/costellazione/issues), scrivi in italiano o in inglese. Indica le versioni e un esempio minimo, senza allegare l’archivio personale.

Creato da **Rosario Moscato** · [Apache 2.0](LICENSE)
