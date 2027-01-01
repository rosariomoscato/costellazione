# Changelog

## Unreleased

First public preview, targeting 0.1.0. No release date has been set.

### Added

- Markdown map with folder colors, title filtering and a reading panel. The sample library contains nine linked astronomy notes.
- Local QMD search, answers with numbered citations and three tools for Hermes Agent.
- Desktop and web dashboard integration, English and Italian Desktop controls, and a standalone HTML export.
- Document import, optional model-assisted summaries and incremental updates that preserve hand-edited notes.
- A startup check for missing vectors in the configured QMD collection.

### Fixed

- The setup guide directs users to Node.js downloads instead of suggesting a remote shell script.
- Desktop opens external links through the plugin SDK instead of accessing the native bridge directly.
- Short note links now resolve across folders in the reading panel. Unknown targets remain plain text.
- The map footer now warns that chat can send excerpts to a model provider.
- Plugin descriptions are in English and the dashboard manifest reports version 0.1.0.
- The quick start names the expected installer warning, the activation state after installation, the demo folder path and how to reload the configuration after editing the TOML file.
- Semantic search always sends the original question to QMD as a vector search, next to the model-built sub-queries: a translation of the question can return nothing when the embedding model only understands English.
- The author link in the page footer opens in the system browser from Desktop, where a plain `target="_blank"` link inside the sandboxed page was silent.
- The quick start documents the Windows prerequisites seen on a fresh PC: the Visual C++ Redistributable needed by QMD's embedding engine and the environment variables that keep `node-llama-cpp` on the prebuilt CPU binary.

- Desktop offers a first-run astronomy demo and an editable QMD collection name in Status. Neither action runs indexing.

### Known limits

- Desktop returns a complete answer rather than streaming it. Desktop source downloads are limited to 4 MiB.
- The exported page needs a compatible service for semantic search and chat.
- With several Hermes profiles served by one gateway (Hermes Desktop 1.0.8, gateway 1.1.2), the plugin has been seen to read the default profile's configuration. Run trials on a separate Hermes installation.
- Some model and pricing calls still use internal Hermes APIs. See [Hermes issue #179904](https://github.com/NousResearch/hermes-agent/issues/179904) for the streaming and reasoning request.
