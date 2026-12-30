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

### Known limits

- Desktop returns a complete answer rather than streaming it. Desktop source downloads are limited to 4 MiB.
- The exported page needs a compatible service for semantic search and chat.
- Some model and pricing calls still use internal Hermes APIs. See [Hermes issue #179904](https://github.com/NousResearch/hermes-agent/issues/179904) for the streaming and reasoning request.
