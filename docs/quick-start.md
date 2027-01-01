# Quick start

[Italiano](#guida-rapida) · [Overview](../README.md)

## Start with the map

1. With Hermes Agent installed (tested on Windows with Hermes Desktop 1.0.8 and Hermes Agent 1.1.2), run `hermes plugins install rosariomoscato/costellazione`. This installs a community plugin: the warning *custom (unreviewed) source* is expected. Review the source and any prompts, and answer **y** to *Enable 'costellazione' now?*. If the scanner blocks installation, stop and check the report.
2. In **Agents → Hermes → Plugins**, check that the agent plugin is on. Also check **Hermes Market → Costellazione → On** if the sidebar entry is missing.
3. On a fresh local installation, open **Costellazione → Try with sample data**. This opens a writable copy of the [astronomy notes](demo/astronomy) in your Hermes data directory without creating an index. See **Status** for its path. For your notes instead, use **Status → Open an existing Second Brain → Save folder**. Select the Markdown folder or the parent of `raw/` and `wiki/`. If already configured, try the demo on a separate installation, not another profile on the same gateway.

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

**Windows x64 troubleshooting.** If `qmd.cmd embed` reports `Failed to load a prebuilt binary` or a missing module, check the [Microsoft Visual C++ v14 x64 Redistributable](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist?view=msvc-170). Install it if missing and retry. Separately, if installation attempts a source build (`spawn git ENOENT`), this CPU workaround worked on our test PC. Set these variables:

```powershell
$env:NODE_LLAMA_CPP_GPU = "false"
$env:NODE_LLAMA_CPP_SKIP_DOWNLOAD = "true"
```

before `npm.cmd install -g @tobilu/qmd`, and `$env:QMD_FORCE_CPU = "1"` before `qmd.cmd embed` and `qmd.cmd mcp --http` to run on the CPU. These settings last only in that window.

**Fresh QMD setup only.** Stop if collections or a server already exist. Update reads all collections. Embedding may download models. On Windows run one line at a time; enter the path from **Status** without quotes. Stop on errors. Expect `Tides` before starting the server.

```powershell
qmd.cmd collection list
$demo = Read-Host "Astronomy folder / Cartella astronomy"
if (Test-Path -LiteralPath $demo -PathType Container) { qmd.cmd collection add "$demo" --name astronomy }
qmd.cmd update
qmd.cmd embed -c astronomy
qmd.cmd vsearch "What causes the sea level to rise and fall?" -c astronomy -n 3
qmd.cmd mcp --http
```

On macOS/Linux, replace `PATH_TO_COPY` with the path from Status:

```sh
qmd collection add "PATH_TO_COPY" --name astronomy
qmd update
qmd embed -c astronomy
qmd mcp --http
```

Keep the server running. In **Status → QMD collection** verify `astronomy` and use **Save collection** if needed. The default `http://localhost:8181/query` needs no TOML edit. Restart the Hermes gateway before using agent tools with changed settings. Refresh only reads current status.

Try a search for `gravity`. Before using **Ask**, check the model, fallback providers and costs in Hermes. Try “What causes tides?” and open a citation. If references point to another collection, stop and check the configuration.

## Guida rapida

[Panoramica](../README.it.md) · [Configurazione e test](tecnica.it.md)

1. Con Hermes Agent installato (prova su Windows con Hermes Desktop 1.0.8 e Hermes Agent 1.1.2), esegui `hermes plugins install rosariomoscato/costellazione`. È un plugin della comunità: l’avviso «custom (unreviewed) source» è atteso. Leggi il codice e gli avvisi e rispondi **y** a «Enable 'costellazione' now?». Se lo scanner blocca l’installazione, fermati e controlla il rapporto.
2. In **Agents → Hermes → Plugins** verifica che il plugin dell’agente sia attivo. Se manca la voce laterale, controlla anche **Hermes Market → Costellazione → On**.
3. Su un’installazione locale nuova apri **Costellazione → Prova con i dati dimostrativi**. La mappa usa una copia scrivibile delle [note di astronomia](demo/astronomy) nella cartella dati di Hermes, senza creare un indice. Il percorso è in **Stato**. Per le tue note usa invece **Stato → Apri un Second Brain esistente → Salva cartella**. Scegli la cartella Markdown o quella che contiene `raw/` e `wiki/`. Se hai già un archivio configurato, prova la demo su un’installazione separata, non su un altro profilo dello stesso gateway.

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

**Problemi su Windows x64.** Se `qmd.cmd embed` segnala `Failed to load a prebuilt binary` o un modulo mancante, verifica il [Microsoft Visual C++ v14 Redistributable x64](https://learn.microsoft.com/it-it/cpp/windows/latest-supported-vc-redist?view=msvc-170). Se manca, installalo e riprova. Se invece l’installazione tenta di compilare dai sorgenti (`spawn git ENOENT`), sul PC di prova ha funzionato questa alternativa CPU. Imposta queste variabili:

```powershell
$env:NODE_LLAMA_CPP_GPU = "false"
$env:NODE_LLAMA_CPP_SKIP_DOWNLOAD = "true"
```

prima di `npm.cmd install -g @tobilu/qmd`, e `$env:QMD_FORCE_CPU = "1"` prima di `qmd.cmd embed` e di `qmd.cmd mcp --http` per usare la CPU. Queste impostazioni valgono solo in quella finestra.

**Solo per un ambiente QMD nuovo.** Fermati se esistono già raccolte o un server. `update` rilegge tutte le raccolte. Gli embedding possono scaricare modelli. Su Windows esegui una riga alla volta e inserisci il percorso da **Stato** senza virgolette. Fermati in caso di errore. Prima di avviare il server verifica che compaia `Tides`.

```powershell
qmd.cmd collection list
$demo = Read-Host "Astronomy folder / Cartella astronomy"
if (Test-Path -LiteralPath $demo -PathType Container) { qmd.cmd collection add "$demo" --name astronomy }
qmd.cmd update
qmd.cmd embed -c astronomy
qmd.cmd vsearch "What causes the sea level to rise and fall?" -c astronomy -n 3
qmd.cmd mcp --http
```

Per macOS/Linux usa il blocco `sh` della [sezione inglese](#add-semantic-search-and-chat), sostituendo `PATH_TO_COPY` con il percorso riportato in Stato.

Lascia il server attivo. In **Stato → Raccolta QMD** verifica `astronomy` e, se necessario, premi **Salva raccolta**. Con l’indirizzo predefinito `http://localhost:8181/query` non serve modificare il TOML. Prima di usare le nuove impostazioni negli strumenti dell’agente riavvia il gateway Hermes. Aggiorna legge solo lo stato corrente.

Cerca `gravity`. Prima di usare **Chiedi**, verifica modello, provider di riserva e costi in Hermes. Prova «Da cosa dipendono le maree?» e apri una citazione. Se rimanda a un’altra raccolta, fermati e controlla la configurazione.
