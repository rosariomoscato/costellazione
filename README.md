# <img src="docs/brand/icona-64.png" width="36" height="36" alt=""> Costellazione

[Italiano](README.it.md) · [Quick start](docs/quick-start.md) · [Changelog](CHANGELOG.md)

**Explore your Markdown notes as a map and ask questions you can check against the source.** Costellazione is a plugin for [Hermes Agent](https://hermes-agent.nousresearch.com). It works with ordinary Markdown folders, including exported notes. You don’t need to reorganize them first.

![Nine astronomy notes connected by eleven links, with colors for the four folders](docs/costellazione.png)

## Try it with nine notes

```sh
hermes plugins install rosariomoscato/costellazione
```

This is a **preview from GitHub**, not a catalog release. Review the source before enabling the plugin. The installer warns *custom (unreviewed) source*: expected for a community plugin. Answer **y** to *Enable 'costellazione' now?* to turn it on during installation. In Hermes Desktop, open **Agents → Hermes → Plugins**: the `costellazione` backend and the separate **Costellazione** entry near the bottom are already on; if you answered **N**, turn both on. In the web dashboard, look under **Plugins**.

1. Copy the [astronomy folder](demo/astronomy) from the installed plugin to a writable location, keeping its subfolders together. It is inside your Hermes data directory: `%LOCALAPPDATA%\hermes\plugins\costellazione\demo\astronomy` on Windows, `~/.hermes/plugins/costellazione/demo/astronomy` on Linux.
2. Open **Costellazione** from the left sidebar (or **Search** → *Costellazione: open the page*), go to **Status**, select **Open an existing Second Brain**, choose the copied folder and click **Save folder**. This changes the active folder, not the QMD collection. If you already have a library, try the demo on a separate Hermes installation, not on a second profile of the same gateway: with Hermes Desktop 1.0.8 and gateway 1.1.2 the plugin has been seen to read the default profile's configuration from there.
3. Open the map, type `Tides` and select the result. Follow **Orbits and Gravity** to read the linked note in another folder.

![Tides open in the reading panel, with a link to Orbits and Gravity](docs/nota-aperta.png)

The screenshots show the English map with sample notes. The eleven lines come from links in the notes, not an AI-generated example. For a first look without a search service, use the map and title filter. See the [quick start](docs/quick-start.md) to set up semantic search and chat.

## Ask a question and check the answer

With the right collection indexed in QMD and a model configured in Hermes, try **“Why are tides stronger when the Sun, Earth and Moon line up?”** Open a numbered citation and compare the answer with the passage. Citations help you check a claim; they don’t guarantee it’s correct.

- **Search** finds relevant passages even when the words differ. The map can also show connections based on similarity.
- **Ask** uses the model configured in Hermes. *Reasoned* inherits its settings. *Fast* requests less reasoning, subject to provider support. The web dashboard can stream responses; Desktop displays the full answer when it arrives.
- **Agent tools:** `costellazione_stato` checks the library, `costellazione_cerca` searches it and `costellazione_chiedi` answers with citations.

## Work with documents

To build a new library, choose a source folder and a separate destination. Review the preview before creating the archive. **Quick** copies the originals into `raw/` and creates local Markdown notes in `wiki/documenti/`. **Intelligent** can add summaries and comparisons after confirmation. Updates preserve hand-edited notes and keep notes whose sources disappeared.

Import accepts UTF-8 Markdown and text, DOCX paragraphs and text-based PDFs with `pdftotext` or `pypdf`. There is no OCR. Each batch supports up to 100 files and 32 MB total, with an 8 MB and 180,000-character limit per file. Intelligent mode processes at most six sources and 24,000 extracted characters per batch.

## Where your data goes

The files and local QMD index stay on your machine. **Model calls can send text outside it.** Query rewriting can send your question, chat can send retrieved passages, and Intelligent import can send the full extracted text. Check the primary and fallback providers configured in Hermes. Calls may incur charges. The plugin does not need a separate model key in its TOML file.

**Export page** writes `output/costellazione.html` inside the library. It contains note text: treat the file like the notes themselves. Opening it from disk gives you the map and title filter. Semantic search and chat require a compatible service providing `/api/cerca` and `/api/chiedi`. Setting `pagina_url` does not start a server.

## Development and feedback

Tested on Windows with Hermes Desktop 1.0.8 and Hermes Agent 1.1.2. The Python core lives in [`lib/costellazione_core`](https://github.com/rosariomoscato/costellazione/tree/main/lib/costellazione_core) and requires Python 3.11 or newer. From a checkout, use `pip install .` for the core alone. The Desktop harness uses a simulated SDK: `node tests/desktop.mjs`. See the [Italian technical notes](docs/tecnica.it.md) for configuration and additional tests.

Report a [bug or idea](https://github.com/rosariomoscato/costellazione/issues) in English or Italian. Include the versions and a minimal example, not your personal archive.

Created by **Rosario Moscato** · [Apache 2.0](LICENSE)
