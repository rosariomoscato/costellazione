# Costellazione

**Il tuo Second Brain per i documenti e per le note**, come plugin di [Hermes Agent](https://hermes-agent.nousresearch.com).

Costellazione indicizza una cartella di note Markdown con ricerca semantica locale, le disegna come
costellazione (una mappa in cui ogni articolo è una stella e i legami sono linee) e risponde alle domande
con **citazioni**: ogni affermazione rimanda all'articolo da cui viene.

> **Stato: giorno zero.** Il repository nasce oggi (19 dicembre 2026). Qui sotto il progetto; il codice
> arriva con le prossime fasi.

## Cosa farà

- **Cerca**: digitare un concetto e trovare gli articoli che lo trattano, per significato e non per parola esatta.
- **Guarda**: la costellazione mostra come gli argomenti si collegano; cliccando una stella si apre l'articolo.
- **Chiedi**: una chat che risponde solo con ciò che sta negli articoli e cita le fonti, riga per riga.
- **Tutto in locale**: note, indice e modelli di embedding restano sul computer. Per la chat usa il modello
  già configurato in Hermes.

## Installazione (in arrivo)

```bash
hermes plugins install rosariomoscato/costellazione
```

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
with citations. Work in progress: day zero, 19 December 2026. Open core, Apache 2.0.*
