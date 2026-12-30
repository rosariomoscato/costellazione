# Quick start

[Italiano](#guida-rapida) · [Overview](../README.md)

## Start with the map

1. With Hermes Agent installed (tested on Windows with 1.0.8), run `hermes plugins install rosariomoscato/costellazione`. This installs a community plugin. Review the source and any prompts. If the scanner blocks installation, stop and check the report.
2. In Desktop, open **Agents → Hermes → Plugins**. Turn on both the backend and the separate Desktop entry. Open **Costellazione → Status** on the same device as your notes.
3. Copy `plugins/costellazione/demo/astronomy` from your Hermes home into a writable folder outside the plugin. Use a test profile if you already have notes configured. Select **Open an existing Second Brain → Save folder** with the copy as the root. For an existing archive, select the parent of `raw/` and `wiki/`.
4. Open the map. With the demo and no semantic index, expect **9 articles and 11 links**. Search for `Tides`, open it and click **Orbits and Gravity**. No model call is needed for this title filter.

## Add semantic search and chat

Use Node.js 22 or later and [QMD](https://github.com/tobi/qmd) (tested with 2.9). Check `node --version` and `qmd --version`. If QMD is missing, the setup guide uses `npm install -g @tobilu/qmd`.

**For a fresh QMD setup only.** Replace `PATH_TO_COPY` with the full path of the copied folder. `qmd update` reads all registered collections; embedding may download models, process other collections and take time on a CPU. If you already run QMD, check `qmd status` first. Do not duplicate a collection or start a second server.

```sh
qmd collection add "PATH_TO_COPY" --name astronomy
qmd update
qmd embed
qmd mcp --http
```

Leave the server running. In `costellazione.toml` in your Hermes home, **edit the existing keys** without duplicating them. Keep `cartella` pointed at the copy.

```toml
collezione = "astronomy"
qmd_url = "http://localhost:8181/query"
```

Reload the configuration and check **Status**. A grey indicator means the state is unknown, not necessarily that the index is missing. Check the collection name, path and server before rebuilding. A green indicator does not detect every edit on disk.

Try a search for `gravity`. Before using **Ask**, check the model, fallback providers and costs in Hermes. Try “What causes tides?” and open a citation. If references point to another collection, stop and check the configuration.

## Guida rapida

[Panoramica](../README.it.md) · [Configurazione e test](tecnica.it.md)

1. Con Hermes Agent installato (prova su Windows con 1.0.8), esegui `hermes plugins install rosariomoscato/costellazione`. È un plugin della comunità. Leggi il codice e gli avvisi. Se lo scanner blocca l’installazione, fermati e controlla il rapporto.
2. In **Agents → Hermes → Plugins** attiva sia il backend sia la voce Desktop separata. Apri **Costellazione → Stato** sul dispositivo delle note.
3. Copia `plugins/costellazione/demo/astronomy` dalla cartella di Hermes in una posizione scrivibile esterna al plugin. Usa un profilo di prova se hai già un archivio configurato. Scegli **Apri un Second Brain esistente**, seleziona la copia e premi **Salva cartella**. Per un archivio esistente seleziona la cartella che contiene `raw/` e `wiki/`.
4. Apri la mappa. Senza indice semantico, la demo mostra **9 articoli e 11 collegamenti**. Cerca `Tides`, apri la nota e segui **Orbits and Gravity**. Il filtro per titolo non richiede chiamate al modello.

### Ricerca semantica e chat

Controlla `node --version` (22 o superiore) e `qmd --version` (prova con 2.9). Se manca QMD, la procedura guidata usa `npm install -g @tobilu/qmd`.

**Solo con un nuovo ambiente QMD**, esegui i quattro comandi della [sezione inglese](#add-semantic-search-and-chat), sostituendo `PATH_TO_COPY` con il percorso completo della copia. `qmd update` rilegge tutte le raccolte registrate; il calcolo dei vettori può scaricare modelli, coinvolgere altre raccolte e richiedere tempo sulla CPU. Se usi già QMD, controlla prima `qmd status`. Non duplicare la raccolta né avviare un secondo server.

Lascia il server attivo. Nel file `costellazione.toml` della cartella di Hermes aggiorna, senza duplicarle, le due chiavi mostrate sopra. Mantieni `cartella` sulla copia. Rileggi la configurazione e verifica **Stato**. Il grigio indica dati insufficienti: controlla raccolta, percorso e servizio prima di ricostruire l’indice. Il verde non rileva tutte le modifiche su disco.

Cerca `gravity`. Prima di usare **Chiedi**, verifica modello, provider di riserva e costi in Hermes. Prova «Da cosa dipendono le maree?» e apri una citazione. Se rimanda a un’altra raccolta, fermati e controlla la configurazione.
