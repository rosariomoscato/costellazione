# Quick start

[Italiano](#guida-rapida) · [Overview](../README.md)

## Start with the map

1. With Hermes Agent installed (tested on Windows with Hermes Desktop 1.0.8 and Hermes Agent 1.1.2), run `hermes plugins install rosariomoscato/costellazione`. This installs a community plugin: the warning *custom (unreviewed) source* is expected. Review the source and any prompts, and answer **y** to *Enable 'costellazione' now?*. If the scanner blocks installation, stop and check the report.
2. In Desktop, open **Agents → Hermes → Plugins**. If you enabled the plugin during installation, the backend and the separate Desktop entry are already on; otherwise turn both on. Open **Costellazione** from the left sidebar (or **Search** → *Costellazione: open the page*), then **Status**, on the same device as your notes.
3. Copy `plugins/costellazione/demo/astronomy` from your Hermes data directory (`%LOCALAPPDATA%\hermes\plugins\costellazione\demo\astronomy` on Windows, `~/.hermes/plugins/costellazione/demo/astronomy` on Linux) into a writable folder outside the plugin. If you already have notes configured, try the demo on a separate Hermes installation, not on a second profile of the same gateway: with Hermes Desktop 1.0.8 and gateway 1.1.2 the plugin has been seen to read the default profile's configuration from there. Select **Open an existing Second Brain → Save folder** with the copy as the root. For an existing archive, select the parent of `raw/` and `wiki/`.
4. Open the map. With the demo and no semantic index, expect **9 articles and 11 links**. Search for `Tides`, open it and click **Orbits and Gravity**. No model call is needed for this title filter.

## Add semantic search and chat

The map and title filter work without Node.js or QMD. For semantic search and chat, check **Node.js and npm** first.

1. Open PowerShell on Windows or a terminal on macOS/Linux. Run `node --version`. If it reports v22 or later, skip to step 3.
2. **If the command is not found or the version is older**, go to the [official Node.js download page](https://nodejs.org/en/download) and select an **LTS** release (22 or later, e.g. 24 LTS). On Windows, choose your PC’s architecture (x64 for most Intel and AMD PCs), download **Windows Installer (.msi)** and run it with the default options, including npm. On macOS or Linux, follow the instructions for your system on the same page. Close and reopen your terminal.
3. Run `node --version` and then `npm.cmd --version` on Windows (`npm --version` on macOS/Linux). Continue only if both print version numbers and Node.js is at least v22.

**[QMD](https://github.com/tobi/qmd)** (tested with 2.9). In Windows PowerShell, check `qmd.cmd --version`. If the command is not found, install QMD and verify it:

```powershell
npm.cmd install -g @tobilu/qmd
qmd.cmd --version
```

If PowerShell blocks `npm.ps1`, use `npm.cmd` as shown above. No execution policy change is needed. Use `qmd.cmd` instead of `qmd` below. On macOS/Linux, check `qmd --version` and install with `npm install -g @tobilu/qmd` if missing.

**Windows: two prerequisites seen on a fresh PC.** QMD's embedding engine (`node-llama-cpp`) needs the **Microsoft Visual C++ 2015-2022 Redistributable (x64)**, which a new PC may not have. Without it, `npm install` tries to compile from source (errors like `Git is not installed`, `spawn git ENOENT`) and `qmd embed` fails with `Failed to load a prebuilt binary` or `The specified module could not be found`. Install [vc_redist.x64.exe from Microsoft](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist?view=msvc-170) (default options), then in the same PowerShell window set:

```powershell
$env:NODE_LLAMA_CPP_GPU = "false"
$env:NODE_LLAMA_CPP_SKIP_DOWNLOAD = "true"
```

before `npm.cmd install -g @tobilu/qmd`, and `$env:QMD_FORCE_CPU = "1"` before `qmd.cmd embed` and `qmd.cmd mcp --http` to run on the CPU. These settings last only in that window.

**For a fresh QMD setup only.** Replace `PATH_TO_COPY` with the full path of the copied folder. `qmd update` reads all registered collections; embedding may download models, process other collections and take time on a CPU. If you already run QMD, check `qmd status` first. Do not duplicate a collection or start a second server.

```sh
qmd collection add "PATH_TO_COPY" --name astronomy
qmd update
qmd embed
qmd mcp --http
```

Leave the server running. In `costellazione.toml` in your Hermes data directory (created when you saved the folder), add the two keys below (edit them if the file already has them). Keep `cartella` pointed at the copy.

```toml
collezione = "astronomy"
qmd_url = "http://localhost:8181/query"
```

Restart Hermes (quit Desktop and open it again) to reload the configuration; the agent tools keep the previous configuration until then. On versions that still provide the legacy web dashboard, `hermes dashboard` also reloads the tab's configuration: open the **Costellazione** tab under **Plugins** and click **Rileggi la configurazione** (that dashboard is in Italian). In Desktop, **Status → Refresh** only re-reads the status and does not reload the file. A grey indicator means the state is unknown, not necessarily that the index is missing. Check the collection name, path and server before rebuilding. A green indicator does not detect every edit on disk.

Try a search for `gravity`. Before using **Ask**, check the model, fallback providers and costs in Hermes. Try “What causes tides?” and open a citation. If references point to another collection, stop and check the configuration.

## Guida rapida

[Panoramica](../README.it.md) · [Configurazione e test](tecnica.it.md)

1. Con Hermes Agent installato (prova su Windows con Hermes Desktop 1.0.8 e Hermes Agent 1.1.2), esegui `hermes plugins install rosariomoscato/costellazione`. È un plugin della comunità: l’avviso «custom (unreviewed) source» è atteso. Leggi il codice e gli avvisi e rispondi **y** a «Enable 'costellazione' now?». Se lo scanner blocca l’installazione, fermati e controlla il rapporto.
2. In **Agents → Hermes → Plugins**, se hai attivato il plugin durante l’installazione il backend e la voce Desktop separata sono già attivi; altrimenti attivali entrambi. Apri **Costellazione** dalla barra laterale a sinistra (oppure **Search** → «Costellazione: apri la pagina») e vai su **Stato**, sul dispositivo delle note.
3. Copia `plugins/costellazione/demo/astronomy` dalla cartella dei dati di Hermes (`%LOCALAPPDATA%\hermes\plugins\costellazione\demo\astronomy` su Windows, `~/.hermes/plugins/costellazione/demo/astronomy` su Linux) in una posizione scrivibile esterna al plugin. Se hai già un archivio configurato, prova la demo su un’installazione Hermes separata, non su un secondo profilo dello stesso gateway: con Hermes Desktop 1.0.8 e gateway 1.1.2 da lì il plugin è risultato capace di leggere la configurazione del profilo predefinito. Scegli **Apri un Second Brain esistente**, seleziona la copia e premi **Salva cartella**. Per un archivio esistente seleziona la cartella che contiene `raw/` e `wiki/`.
4. Apri la mappa. Senza indice semantico, la demo mostra **9 articoli e 11 collegamenti**. Cerca `Tides`, apri la nota e segui **Orbits and Gravity**. Il filtro per titolo non richiede chiamate al modello.

### Ricerca semantica e chat

La mappa e il filtro per titolo funzionano anche senza Node.js e QMD. Per la ricerca semantica e la chat, verifica prima **Node.js e npm**.

1. Apri PowerShell su Windows o il terminale su macOS/Linux. Esegui `node --version`. Se compare v22 o una versione successiva, passa al punto 3.
2. **Se il comando non viene riconosciuto o la versione è precedente**, apri la [pagina ufficiale di Node.js](https://nodejs.org/en/download) e scegli una versione **LTS** dalla 22 in poi, per esempio 24 LTS. Su Windows scegli l’architettura del PC (x64 per la maggior parte dei PC Intel e AMD), scarica **Windows Installer (.msi)** e avvialo mantenendo le opzioni predefinite, incluso npm. Su macOS o Linux segui le istruzioni per il tuo sistema nella stessa pagina. Chiudi e riapri il terminale.
3. Esegui `node --version` e poi `npm.cmd --version` su Windows (`npm --version` su macOS/Linux). Prosegui solo se entrambi mostrano un numero di versione e Node.js è almeno alla v22.

**[QMD](https://github.com/tobi/qmd)** (provato con la versione 2.9). In PowerShell su Windows esegui `qmd.cmd --version`. Se il comando non viene riconosciuto, installa QMD e verifica la versione:

```powershell
npm.cmd install -g @tobilu/qmd
qmd.cmd --version
```

Se PowerShell blocca `npm.ps1`, usa `npm.cmd` come mostrato sopra. Non serve cambiare i criteri di esecuzione. Nei comandi successivi usa `qmd.cmd` al posto di `qmd`. Su macOS/Linux verifica con `qmd --version` e, se manca, installa con `npm install -g @tobilu/qmd`.

**Windows: due prerequisiti visti su un PC nuovo.** Il motore degli embedding di QMD (`node-llama-cpp`) richiede **Microsoft Visual C++ 2015-2022 Redistributable (x64)**, che su un PC nuovo può mancare. Senza, `npm install` prova a compilare dai sorgenti (errori come `Git is not installed`, `spawn git ENOENT`) e `qmd embed` fallisce con `Failed to load a prebuilt binary` oppure `The specified module could not be found`. Installa [vc_redist.x64.exe dal sito Microsoft](https://learn.microsoft.com/it-it/cpp/windows/latest-supported-vc-redist?view=msvc-170) (opzioni predefinite), poi nella stessa finestra PowerShell imposta:

```powershell
$env:NODE_LLAMA_CPP_GPU = "false"
$env:NODE_LLAMA_CPP_SKIP_DOWNLOAD = "true"
```

prima di `npm.cmd install -g @tobilu/qmd`, e `$env:QMD_FORCE_CPU = "1"` prima di `qmd.cmd embed` e di `qmd.cmd mcp --http` per usare la CPU. Queste impostazioni valgono solo in quella finestra.

**Solo con un nuovo ambiente QMD**, esegui i quattro comandi della [sezione inglese](#add-semantic-search-and-chat), sostituendo `PATH_TO_COPY` con il percorso completo della copia. `qmd update` rilegge tutte le raccolte registrate; il calcolo dei vettori può scaricare modelli, coinvolgere altre raccolte e richiedere tempo sulla CPU. Se usi già QMD, controlla prima `qmd status`. Non duplicare la raccolta né avviare un secondo server.

Lascia il server attivo. Nel file `costellazione.toml` della cartella dei dati di Hermes (creato quando hai salvato la cartella) aggiungi le due chiavi mostrate sopra, o modificale se il file le contiene già. Mantieni `cartella` sulla copia. Per rileggere la configurazione riavvia Hermes (chiudi Desktop e riaprilo): gli strumenti dell’agente tengono la configurazione precedente fino al riavvio. Se la tua versione offre ancora la dashboard web classica, anche `hermes dashboard` rilegge la configurazione della scheda: apri la scheda **Costellazione** sotto **Plugins** e premi **Rileggi la configurazione**. In Desktop, **Stato → Aggiorna** rilegge solo lo stato, non il file. Il grigio indica dati insufficienti: controlla raccolta, percorso e servizio prima di ricostruire l’indice. Il verde non rileva tutte le modifiche su disco.

Cerca `gravity`. Prima di usare **Chiedi**, verifica modello, provider di riserva e costi in Hermes. Prova «Da cosa dipendono le maree?» e apri una citazione. Se rimanda a un’altra raccolta, fermati e controlla la configurazione.
