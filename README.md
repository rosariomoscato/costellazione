# Costellazione

**Il tuo Second Brain per i documenti e per le note**, come plugin di [Hermes Agent](https://hermes-agent.nousresearch.com).

Costellazione indicizza una cartella di note Markdown con ricerca semantica locale, la disegna come
costellazione (una mappa in cui ogni nota è una stella e i legami sono linee) e risponde alle domande
con **citazioni**: ogni affermazione rimanda alla nota da cui viene.

> **Stato: in sviluppo, Fase 3 (dal 21 dicembre 2026).** Installabile da GitHub, collaudata dall'autore sulla
> propria installazione: costellazione, ricerca, chat con citazioni e strumenti per l'agente funzionano.
> Nell'app Desktop c'è la pagina completa (vista grande e stato del Second Brain), provata il 22 dicembre 2026; restano da provare nell'app reale palette, italiano e ricerca con il mouse.
> Il registro aggiornato è in [`STATO.md`](STATO.md).

![La costellazione: le note come stelle, i legami come linee](docs/costellazione.png)

## Cosa fa

- **Crea e aggiorna un Second Brain**: da una cartella di documenti (MD, TXT, DOCX, PDF) crea una knowledge base con una scheda per documento, in modalità **Rapida** o **Intelligente** (sintesi, concetti e confronto fra documenti a cura del modello, con avviso su testi inviati e costi). Apre un archivio esistente e lo aggiorna solo con le fonti nuove o cambiate, senza mai cancellare né toccare le schede corrette a mano. Dopo un aggiornamento l'indice di ricerca si aggiorna solo su conferma.
- **Guarda**: la costellazione mostra come le note si collegano. Ogni stella è una nota, più grande se è più
  collegata; i legami vengono dai link dentro le note e dalla somiglianza secondo il motore di ricerca. Passando
  il mouse si vede il nome, con un clic si legge la nota. Si può ingrandire con la rotella e trascinare.
- **A tutto schermo**: "Apri grande" apre la costellazione su tutta la finestra: ricerca, legenda dei gruppi,
  lettura delle note nel pannello a lato e chat, con le citazioni che portano alla stella.

![La costellazione a tutto schermo: tutte le note e i loro legami, con la ricerca e la legenda dei gruppi](docs/costellazione-grande.png)

- **Cerca**: digitare un concetto e trovare le note che lo trattano, per significato e non per parola esatta; un clic sul risultato apre la nota.
- **Chiedi**: una chat che risponde solo con ciò che sta nelle note, cita le fonti con `[1]`, `[2]`… e le elenca
  sotto la risposta. Usa il **modello già configurato in Hermes**, senza chiavi nuove. Scheda e pagina grande mostrano i frammenti
  appena arrivano, se modello e host li trasmettono; altrimenti mostrano la risposta completa. Accanto alla casella della domanda, l'interruttore **Veloce / Ragionata**
  regola il ragionamento richiesto al modello. **Ragionata** è la modalità predefinita e usa le impostazioni di Hermes.
  A tutto schermo, usa **Risposta** sotto **Chiedi**. Se scegli **Veloce**, la scelta resta salvata.
- **Chiedi all'agente**: tre strumenti che Hermes può chiamare nelle conversazioni: `costellazione_stato`,
  `costellazione_cerca`, `costellazione_chiedi`.
- **Tutto in locale**: note, indice e modello di embedding restano sul computer.

![La chat risponde con citazioni e fonti](docs/chat-con-citazioni.png)

## In Hermes Desktop

- Cerca **Costellazione** nella palette dei comandi oppure usa la voce nella barra laterale.
- Scegli **Auto**, **Italiano** o **English** nel plugin. Auto segue Hermes e usa l'inglese se la lingua non è supportata. La scelta resta sul dispositivo e non cambia Hermes né traduce le note. La nuova lingua si applica subito ai comandi e alla spia. Per applicarla anche alla mappa aperta, usa **Ricarica** dopo aver terminato la chat: la ricarica azzera la conversazione nella mappa.
- Fai clic sulla spia nella barra inferiore per aprire **Stato**. Il colore sintetizza l'ultimo esito noto: verde per indice pronto, giallo per aggiornamento o vettori mancanti, rosso per errore, grigio se mancano configurazione o dati. Non è un monitor continuo di QMD.
- Per salvare una fonte usa **Scarica il file**. Desktop verifica dimensione e SHA-256 prima del salvataggio. Per file oltre 4 MiB usa la dashboard web. Aggiorna insieme plugin Desktop e backend: serve la rotta `POST /pagina/file-json` del plugin.
- **Pagina per il telefono (statica)**: **Esporta pagina** scrive `output\costellazione.html` nella cartella delle note; si apre in qualsiasi browser e sul telefono si vede a tutto schermo. Si rigenera da sola, dopo creazione, aggiornamento o indice completato, solo se il file esiste già. **Apri nel browser** e **Copia indirizzo** compaiono se in configurazione c'è `pagina_url` (l'indirizzo dove un tuo servizio pubblica la cartella). Aperta da disco il filtro per titolo funziona sempre; ricerca semantica e chat solo se la serve un servizio con `/api/cerca` e `/api/chiedi`.

## Requisiti

- Hermes Agent 1.0.7 o successivo.
- [QMD](https://github.com/tobi/qmd) 2.9 in esecuzione sulla porta 8181 (richiede Node 22): è il motore di
  ricerca. Per un archivio grande si consiglia una macchina con GPU.
- Una cartella di note Markdown.

## Installazione

```bash
hermes plugins install rosariomoscato/costellazione
```

Poi nella dashboard di Hermes: la scheda **Costellazione**, nella barra laterale sotto "Plugins".

Nell'app Desktop (provata con 1.0.8): **Agents → Hermes → Plugins**, con il backend `costellazione` acceso
portare On anche l'interruttore separato **Costellazione** in fondo alla pagina. Compare la voce
**Costellazione** nella barra laterale: apre una pagina con due schede, **Costellazione** (la stessa pagina
grande della dashboard, incorporata: mappa, ricerca, comandi e chat) e **Status** / **Stato** (la diagnosi del
Second Brain, con aggiornamento su richiesta).

In **Stato** / **Status** usa un agente sullo stesso dispositivo. Il selettore di Hermes concede accesso alla cartella.

* **Apri un Second Brain esistente**: scegli la cartella che contiene `raw/` e `wiki/`, non una delle due. Funziona anche una raccolta Markdown. **Salva cartella** cambia la configurazione condivisa con la dashboard, non la collezione QMD. Verificala prima di cercare.
* **Crea un nuovo Second Brain**: scegli le fonti e una destinazione separata. Il riepilogo precede la scrittura. **Crea archivio** crea una nuova sottocartella `Second Brain` con copie in `raw/` e schede in `wiki/documenti/`. In **Rapida** (predefinita) i collegamenti sono suggeriti per termini comuni, senza inferenza AI. L’archivio attivo resta invariato.
* **Intelligente**: per un massimo di 6 fonti e 24.000 caratteri estratti in totale. Solo **Invia a Hermes e crea** trasmette il testo integrale con ID numerici, non i percorsi, al modello ed eventualmente ai provider di fallback. Le sintesi e i concetti affiancano il testo originale; fino a tre schede di confronto collegano le fonti e segnalano eventuali divergenze da verificare. La validazione controlla gli ID, non la verità delle conclusioni. La stima usa circa 4 caratteri per token più margine e 3200 token di uscita richiesti; il costo, se disponibile, riguarda il modello principale e non include ritentativi. Una risposta non valida interrompe la creazione, non annulla il consumo del modello.
* **Aggiornamento incrementale**: se la destinazione contiene già un archivio creato da Costellazione, l'anteprima diventa un aggiornamento. Le fonti vengono confrontate con l'ultima importazione (stato in `.costellazione/importazione.json`) e il riepilogo mostra quante sono nuove, modificate (e fra queste quante schede sono state cambiate a mano), invariate e scomparse. **Aggiorna archivio** (*Update archive*), oppure **Invia a Hermes e aggiorna** nella modalità Intelligente, copia le fonti nuove o aggiornate, aggiunge le schede nuove e riscrive solo quelle cambiate che non sono state toccate a mano. Nulla viene mai cancellato: le schede delle fonti scomparse restano. In Intelligente le fonti da elaborare vengono confrontate anche con fino a sei articoli già presenti, scelti per termini comuni, e i temi nuovi li collegano. Se non c'è nulla di nuovo non si chiama il modello e non si scrivono schede (cambia solo lo stato interno, se una fonte scomparsa è tornata). Una scheda presente in una posizione non registrata non viene mai sovrascritta: l'aggiornamento si ferma e la segnala. I collegamenti «Parole in comune» vengono calcolati fra le fonti di quell'aggiornamento. Le schede vengono rilette al momento della conferma, quindi una correzione fatta a mano dopo l'anteprima non viene sovrascritta. Dopo l'aggiornamento l'indice di ricerca si tocca solo su tua conferma: il rapporto offre **Aggiorna l'indice di ricerca** (QMD rilegge tutte le raccolte registrate, senza calcolare i vettori) oppure, se l'archivio non è mai stato aggiunto a QMD, **Aggiungi a QMD e apri**. Limiti per ogni aggiornamento: 100 fonti nuove o modificate, 6 nell'Intelligente; la cartella delle fonti deve essere quella dell'importazione. Se la cartella è stata spostata, indica la nuova posizione: viene accettata solo se contiene documenti già importati, riconosciuti dall'impronta, così non si uniscono per errore due cartelle. Per le schede cambiate a mano la fonte in `raw/` viene aggiornata, mentre il testo originale riportato nella scheda resta quello di allora: la scheda va rivista a mano.
* **Aggiungi a QMD e apri** è facoltativo e modifica la configurazione. Aggiunge una collezione per i soli articoli e attiva la nuova radice. Non elimina la collezione precedente e non calcola gli embedding. Prima di avviare gli embedding nella dashboard verifica l’impatto sulle altre collezioni. Le conferme scadono dopo 10 minuti.

Importazione: `.md` e `.txt` UTF-8, paragrafi `.docx`, PDF testuali con `pdftotext` sul PATH o `pypdf` installato. Niente OCR. Limiti per lotto: 100 documenti, 32 MB, 8 MB e 180.000 caratteri per documento; ignora percorsi nascosti e link simbolici. Seleziona solo fonti che desideri copiare. Test isolato: `python tests/creazione.py --qmd` con il Python di Hermes.

La chat mantiene il contesto della richiesta anche durante la generazione in un thread separato. Per i limiti del provider usa le riserve configurate in Hermes, senza una lista propria. In caso di fallback i passaggi recuperati possono essere inviati al provider di riserva.

Due cose da sapere sulla chat in Desktop. La risposta **arriva in un blocco unico**, perché il trasporto
dell'app non trasporta un flusso a pezzi: la riga di attesa dice "preparo la risposta… N s" fino all'arrivo
della risposta, mentre nel web dice "cerco i passaggi… N s" e poi "scrivo la risposta… N s". Durante l'attesa,
accanto al conteggio, una **micro-costellazione** (tre stelle e due legami, bagliore in sequenza, solo CSS) si
ferma quando arriva il primo testo o l'esito, e resta ferma con l'impostazione di sistema "Riduci animazioni".

Limiti dichiarati: il download dei file non è disponibile in Desktop (messaggio "Apri la dashboard web per
scaricare il file"); palette e italiano sono verificati solo con test simulati; la ricerca dalla finestra
Desktop non è ancora stata provata con il mouse.

## Configurazione

Senza nulla, il plugin legge la cartella `~/second-brain` e il motore su `localhost:8181`. Per cambiarli, un
file `costellazione.toml` nella cartella di Hermes (`~/.hermes/costellazione.toml`, oppure
`%HERMES_HOME%\costellazione.toml` su Windows); tutti i campi sono facoltativi:

```toml
cartella = "C:/Users/rosar/second-brain"   # dove stanno le note (Markdown)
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
il bottone **"Rileggi la configurazione"** nella scheda lo applica senza riavviare.

## Sviluppo

Il nucleo sta in `lib/costellazione_core/` e usa solo la libreria standard. I test si lanciano dalla
radice del repository, con un Python 3.11 o successivo:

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

## Per chi

Chi usa Hermes e ha note in Markdown (Obsidian, UpNote esportata, repository di documentazione).
In seguito, i pacchetti per professionisti: **Costellazione Legal** e **Costellazione Fisco**, per interrogare
contratti, sentenze e documenti di studio con citazioni precise fino alla pagina.

## Autore

Costellazione è un tool di Rosario Moscato. Il prodotto nasce dal suo Second Brain personale (note in Markdown) e ne è la versione riusabile per chiunque adoperi Hermes.

## Segnalazioni

Per **bug, commenti, idee e domande** apri una issue su GitHub:
[github.com/rosariomoscato/costellazione/issues](https://github.com/rosariomoscato/costellazione/issues).
In italiano o in inglese. Per un bug, scrivi che cosa hai fatto, che cosa ti aspettavi, che cosa è successo invece e,
se li conosci, la versione del plugin e di Hermes.

## Modello

Open core: il nucleo è libero, con licenza [Apache 2.0](LICENSE). I pacchetti verticali e il supporto sono a pagamento.

## Documenti

- [`PIANO.md`](PIANO.md): piano di prodotto, fasi e criteri di accettazione.
- [`STATO.md`](STATO.md): registro di ciò che è fatto e di ciò che resta.

---

*Your Second Brain for documents and notes, as a Hermes Agent plugin. Local semantic search over a folder
of Markdown notes, a constellation map of how notes connect, a chat that answers only from your notes with
citations, and tools the agent can call. Work in progress, phase 3 since 21 December 2026. Open core, Apache 2.0.*