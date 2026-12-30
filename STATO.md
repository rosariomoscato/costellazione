# Costellazione: registro dello stato

### Fase 4 (30 dicembre 2026)

- Guida Node.js: download dalla fonte ufficiale, verifica locale della versione. Scanner Hermes 1.0.8: `safe` sulla modifica isolata. Rimangono da esaminare gli avvisi di compatibilità del catalogo (API private e bridge Desktop).
- Spia: verifica al primo avvio tramite `qmd status` e lettura dei metadati SQLite della raccolta configurata. Non certifica che eventuali modifiche esterne alle note siano già indicizzate. La diagnosi non completa un lavoro interrotto.
- Da verificare: installazione da GitHub su ambiente pulito, accensione della spia nell'app reale e ripetizione su una seconda macchina. Gli identificativi storici sotto possono precedere la riscrittura del repository.
- **Installazione da zero (30/12, ambiente Hermes vuoto e separato, `fb210b3`):** `hermes plugins install rosariomoscato/costellazione` riesce in 29 secondi senza `--force` (scanner `safe`); 48 file su 48 identici al repository; attivazione e `doctor` riusciti. Con tre note di prova: costellazione, lettura della nota, pagina di Desktop ed esportazione della pagina statica, aperta nel browser con ricerca locale. Dall'inizio dell'installazione alla pagina: 2 minuti e 55 secondi. Non ancora provati nell'ambiente pulito: l'interfaccia di Hermes, la ricerca semantica e la chat.
- **Regola 8 del catalogo (bridge nativo di Desktop), 30/12:** «Apri nel browser» usa solo i mezzi dell'SDK, nell'ordine `openExternalLink`, poi `ctx.openExternal`, poi `window.open`; il sorgente non nomina più `window.hermesDesktop` (prima compariva in un controllo e in un commento). Test: cinque scenari e un controllo sul sorgente; suite Desktop verde; `validate` non segnala più l'avviso. Revisione indipendente (GLM-5.4): nessun blocco, applicati i suggerimenti sui test (precedenza dell'host su `window.open`, asserzione più ferma sulla seconda istanza, controllo sul sorgente spostato tra i vincoli del file). Da riprovare da Ros nell'app reale.
- **Regola 9 del catalogo (import di moduli interni): resta un avviso, per scelta.** Il backend della scheda gira con `plugins.isolation: host` in un processo figlio importato senza `ctx`, quindi `ctx.llm` non è raggiungibile e il plugin usa `agent.auxiliary_client.call_llm` (`clienti.py`) e `agent.usage_pricing` (`creazione.py`, sola stima dei costi). La facciata pubblica `agent.plugin_llm.PluginLlm` è fatta per essere costruita dal contesto, non offre la risposta a pezzi né il compito ausiliario per il costruttore di query, e non accetta `response_format`: passarci ora toglierebbe funzioni già collaudate. Per l'ammissione al catalogo la regola stessa dice di chiedere un punto di aggancio pubblico agli sviluppatori di Hermes: decisione da prendere con Ros prima di aprire una richiesta a suo nome.

### Storico (23 dicembre 2026, integrazione Desktop)

- [x] Desktop 1.0.8+39, versione precedente: la palette apre la stessa mappa della barra laterale. Clic sul risultato verificato. L'italiano non compare fra le lingue di Hermes installate.
- [x] Sorgenti integrati in locale: selettore Auto/Italiano/English, spia globale che apre Stato, download fino a 4 MiB con verifica di integrità. Test `desktop.mjs`, `download.py`, `pagina.py`, `doctor` e `validate` superati. Non equivale a installazione.
- [x] Prova di scala isolata `tests/incrementale.py`: 500 fonti più tre nuove, schede preesistenti identiche, seconda esecuzione senza duplicati o compilazione (24/24).
- [x] Backend ricaricato dal sistema di attivazione di Hermes (`/api/dashboard/agent-plugins/activate`, nessun riavvio). Rotta `/pagina/file-json`: PDF ITA 28818 byte e PNG 630590 byte salvati da Desktop (dialogo Salva) e confrontati con `sha256sum`: identici; PDF di 13,5 MB rifiutato con «Oltre 4 MiB: usa la dashboard web per scaricare il file.»
- [x] Lingua: pulsanti Auto/Italiano/English; la vista nativa cambia subito, la mappa mostra l'avviso «Ricarica per applicare la nuova lingua alla mappa. Perderai la chat corrente.» e dopo Ricarica diventa italiana o inglese; Auto segue Hermes (inglese).
- [x] Spia globale: clic apre la tab Stato anche dalla mappa; grigia «Non configurata o stato ignoto» finché il servizio non ha un esito noto (dopo un riavvio del backend lo stato dell'indice è ignoto: il verde compare solo dopo un'indicizzazione riuscita).
- [x] Preferenza lingua riportata a Auto e mappa ricaricata (inglese, come Hermes); Second Brain personale non toccato. **Fase 3 chiusa il 23 dicembre 2026.**
- [ ] **Fase 4 (chiesto da Ros il 23/12):** la spia globale legge lo stato reale dell'indice al primo avvio (documenti da incorporare, esito di `qmd status`), non solo l'ultimo esito noto al servizio: oggi dopo un riavvio di Hermes resta grigia «Non configurata o stato ignoto» finché non c'è un'indicizzazione riuscita.
- [x] **Fase 4 (approvata da Ros il 23/12):** pagina statica sincronizzata e link in Costellazione. Testata con il ciclo del 23/12: «Esporta pagina» in Hermes Desktop riscrive `output/costellazione.html` (791 514 byte, aggiornata 23/12 11:28) servita su `/secondbrain` (200); «Copia indirizzo» risponde «Indirizzo copiato»; «Apri nel browser» compare con `pagina_url` in configurazione. Revisione indipendente: due difetti corretti (validazione `pagina_url` con `urlsplit`/`new URL`, sincronia sull'archivio giusto), più scrittura atomica e lettura diretta del file per un gateway aggiornato a caldo. Test: statica 34/34, pagina 42/42, indice 32/32, desktop verde. Commit `cbcde88` e `7015e29`.
- [ ] **Fase 4 (idea di Ros del 23/12):** servizio web facoltativo, gemello del suo `serve_static.py` dentro il plugin: serve la cartella scelta e le API con i percorsi relativi che la statica chiama (`/api/cerca`, `/api/chiedi`), pubblicabile con `tailscale serve`. Chiave del modello: di default quelle già nel `.env` di Hermes (QMD non usa chiavi; la chiave serve al costruttore di query e alla chat, senza chiave resta la ricerca lessicale di riserva). Possibilità di inserire un'altra chiave dall'interfaccia web, non salvata: tenuta in memoria del processo, azzerata al riavvio, mai restituita, mai nel browser. Sicurezza: solo Host locali o `*.ts.net`, sola lettura, rate limit; chi è nella tailnet può usare la chat con quella chiave.

- [x] **23/12 pomeriggio:** «Apri nel browser» corretto con `openExternalLink` dell'SDK (`ctx.openExternal` non esiste in Hermes Desktop 1.0.8: era `undefined`) e collaudato da Ros dopo aver chiuso Edge, rimasto in background senza finestra (`--no-startup-window`), che non apriva URL nemmeno da Windows. Commit `ee28291` pubblicato. **Pausa natalizia: Fase 4 da riprendere dopo Natale** (stato vero dell'indice nella spia, servizio web facoltativo, poi pubblicazione: README inglese, release `0.1.0`, catalogo, installazione da zero).

### Storico del 23 dicembre 2026, dopo i punti 1 e 2

Fatti stamattina: pubblicati i documenti (README con l'elenco delle funzioni completo, piano e registro aggiornati); deciso su `output/` e la ricerca.

Decisione di Ros (23/12): **opzione A**, lasciare l'indice com'è. La raccolta `wiki` di QMD indicizza tutti i Markdown della knowledge base (`**/*.md`: 78 articoli di `wiki/`, 40 note di `raw/`, 3 prodotti di `output/`, `AGENTS.md`, `LOG.md`, `tools/`), per cui l'articolo pubblicabile del 21/12 era invisibile alla ricerca finché l'aggiornamento del 22/12 sera non lo ha portato dentro. Gli articoli prodotti restano ritrovabili; la regola «aggiornare l'indice quando si scrive in `output/`» è ora nella procedura del Second Brain (skill `second-brain`). Scartata l'opzione B (filtro nel plugin sui percorsi `output/`): mezzo giorno di lavoro per un fastidio non ancora misurato. Non cambiare la regola di QMD: richiederebbe di ricalcolare tutti i vettori.

Restano, in ordine, con una decisione alla volta:

- Collaudo nell'app dei residui della Fase 3: palette, lingua italiana, scarico dei file (fattibile da sola guidando l'app: procedura in `costellazione-prodotto/references/collaudo.md`); per la spia nella barra di stato globale verificare prima che cosa offre l'SDK di Desktop.
- Fase 4: iniziare dal metodo di installazione da zero.

Stato dell'ambiente di Ros al 23/12 mattina: configurazione di Costellazione ai valori predefiniti, indice QMD con la sola raccolta `wiki` (124 documenti, nessun vettore da calcolare), nessuna cartella di prova.

### 22 dicembre 2026, sera: indice di ricerca dopo un aggiornamento

Dopo un aggiornamento il rapporto non offre più solo «Not now». Se l'archivio è già stato aggiunto a QMD compare **Aggiorna l'indice di ricerca**: nuova rotta `POST /brain/indice`, che su conferma lancia in background il solo `qmd update` (tutte le raccolte registrate, mai i vettori) e ne riporta l'esito; se l'archivio non è mai stato aggiunto compare **Aggiungi a QMD e apri**, come dopo una creazione. L'archivio ricorda la propria raccolta nel suo stato (`collezione` in `.costellazione/importazione.json`); l'attivazione scrive in ordine raccolta, stato dell'archivio, configurazione e annulla i passi fatti se uno fallisce, con la conferma che torna spendibile solo a annullo completo.

Prove: `tests/indice.py` 28/28, `tests/desktop.mjs` con dieci scenari nuovi (conferma, esito, errore, raccolta scomparsa, archivio mai attivato, rifiuto temporaneo, attivazione rifiutata, esito senza secondi, chiusura durante il lavoro, smontaggio), `tests/diagnosi.py` 14/14, suite completa verde, `doctor` e `validate` superati. Prova sul gateway reale con QMD isolato dal catalogo personale: nessun tocco a QMD dall'aggiornamento, attivazione dalla conferma, indice aggiornato in 1 s con la riga che segnala i vettori da calcolare, schede nella raccolta da 3 a 4, catalogo personale e configurazione invariati.

Revisione indipendente in due passaggi. La prima ha trovato due difetti minori, corretti con test: un rifiuto temporaneo dell'indice (occupato, QMD non risponde) faceva perdere rapporto e conferma nella pagina; un `qmd collection list` fallito veniva letto come «raccolta scomparsa» e proponeva una seconda attivazione. Suggerimenti applicati: informazione sui vettori corretta dopo il calcolo, nessun «undefined» nei secondi, serrature tenute meno a lungo, il controllo periodico non parte dopo chiusura o smontaggio.

Verifica di controllo sulle correzioni (secondo passaggio): confermati i punti precedenti; segnati altri due difetti minori e due suggerimenti, chiusi la sera stessa con test. (1) I rifiuti definitivi (conferma scaduta, archivio non più come la conferma lo ha lasciato) sono detti come tali dal backend (`definitiva`) e la pagina non lascia il bottone: rimanda alla dashboard. (2) Un QMD senza nessuna raccolta («No collections found») è riconosciuto e porta all'attivazione, non a «non risponde». Suggerimenti chiusi: stato «ferma» durante il controllo periodico (servizio ricaricato) chiuso subito con un messaggio dedicato; tre coperture in più nei test (nuova registrazione durante il lavoro, risposta in volo dopo lo smontaggio, errore che sparisce dopo un'azione riuscita).

Prove finali: `tests/indice.py` 32/32, `tests/desktop.mjs` con quattordici scenari nuovi, suite completa verde, `doctor` e `validate` superati. Reinstallato e riprovato sul gateway reale con QMD isolato (catalogo personale intatto, indice aggiornato in 1 s). Il lavoro era stato sospeso alle 19:50 per quota GLM al 95% ed è stato ripreso e chiuso alle 23:00.

Due incidenti della prova, chiusi. La chiave del file di configurazione per l'ambiente di QMD è `qmd_ambiente`: scritta con l'altro nome, la prima prova ha creato la raccolta di prova nel catalogo personale; rimossa subito, raccolta `wiki` con 123 documenti intatta. Il gateway ricarica `dashboard/` ma non `lib/`: il lavoro in background rilegge il modulo `avvio` dal file (come già `creazione`), altrimenti la firma nuova non è attiva senza riavvio. Non provato: l'indice aggiornato visto dalla ricerca attraverso il server QMD (serve la raccolta nel catalogo reale), oggetto del collaudo nell'app.

### 22 dicembre 2026, sera: installazione, collaudo di Ros nell'app e pubblicazione

L'aggiornamento incrementale del pomeriggio è stato installato nel plugin (tre file, con copia di riserva), il componente Desktop è stato sincronizzato e il gateway ha ricaricato le rotte. Prova completa sul gateway reale con un archivio temporaneo: anteprima in modo aggiornamento (1 nuova, 2 modificate di cui 1 a mano), aggiornamento rapido con la scheda corretta a mano intatta, nessuna azione alla ripetizione, aggiornamento intelligente con un tema che collega la fonte nuova all'articolo già presente (fallback: GPT-6.3 Astra, 4,9 s).

Collaudo di Ros nell'app reale (in inglese, dettagli in «Test manuali nell'app reale»): ricarica del plugin, creazione intelligente con due documenti (3 schede e tema con la divergenza sugli orari), aggiornamento con una fonte nuova e una modificata, apertura di un archivio esistente chiusa senza salvare, creazione rapida. Configurazione personale invariata. Pubblicato: commit `a51aabf` su `main` (11 file). La cartella di prova è stata rimossa a fine collaudo, su indicazione di Ros. Alle 18:13 anche l'attivazione QMD di un archivio di prova, poi ripristinata: per ricaricare la configurazione dopo il ripristino del file non basta riattivare il plugin (il nucleo resta in memoria), servono `POST /impostazioni/cartella` e `POST /impostazioni/collezione`.

### 22 dicembre 2026, pomeriggio: compilazione incrementale (Ros assente)

Sviluppata nel pomeriggio mentre Ros era assente; installata nell'app, collaudata da Ros nell'app reale e pubblicata la sera (sezione qui sopra). Il nucleo conserva lo stato dell'importazione, distingue fonti nuove, modificate, invariate e scomparse e aggiunge o riscrive senza mai cancellare; le schede cambiate a mano restano intatte. L'anteprima su un archivio esistente diventa aggiornamento; nuova rotta `POST /brain/aggiorna`. In Intelligente le nuove fonti vengono confrontate con fino a sei articoli già presenti.

Prove: `tests/incrementale.py` 22/22 e `tests/incrementale_api.py` 13/13, Desktop con i nuovi percorsi, suite completa verde (`tests/strumenti.py`: una prima esecuzione con risposta del modello senza citazioni, regolare alla ripetizione e sul codice di partenza). Prova con GLM-5.4 su due fonti sintetiche più due articoli esistenti: 37,8 s, 520 token in ingresso e 1226 in uscita, tema con fonti `[1, 2, -1]`, collegamento all'articolo pertinente e orario in conflitto segnalato. Limiti non superati nelle prove: archivio di 125 fonti, non 500.

Revisione indipendente (revisore con contesto separato) prima del commit: otto difetti trovati e corretti con test di regressione dedicati (`tests/incrementale_revisione.py`, 18/18, ogni difetto rosso prima della correzione): nome di scheda alterato nello stato, id negativi nelle schede del modello, correzioni manuali fatte tra anteprima e conferma, segno di scomparsa non cancellato quando la fonte torna, cartella delle fonti non riconosciuta dopo uno spostamento, schede in corso di riscrittura passate al modello come articoli esistenti, percorso dell'archivio non risolto, piano ricevuto modificato dall'aggiornamento. Su suggerimento della verifica finale: una scheda o un tema presente in una posizione non registrata non viene mai sovrascritto, il backend controlla la mappa prima di pagare la chiamata al modello lasciando valida la conferma, la posizione delle fonti nello stato deve essere una stringa. La seconda verifica indipendente non ha più segnalato difetti. Non provato: archivio raggiunto tramite collegamento (`symlink` o junction).

Nota di metodo: due sessioni GLM delegate si sono fermate con la chiamata al modello senza risposta (nove minuti); il codice è stato scritto direttamente da questa chat, che gira su GLM-5.4.

### 22 dicembre 2026: compilazione intelligente

Ros conferma la presenza dei pulsanti Apri e Crea del precedente incremento. Nuova scelta Rapida/Intelligente in anteprima. Con due documenti sintetici, gateway reale e fallback Astra: 7 s, 312 token di ingresso e 238 di uscita, due schede più un confronto con gli orari discordanti e le fonti. Configurazione invariata. Costo non disponibile. Test Desktop simulato, resta il collaudo con il selettore reale. Nessun embedding automatico.

### 22 dicembre 2026: apertura e creazione

Ros ha confermato il fallback e la presenza del selettore precedente. Desktop distingue apertura della radice e importazione locale con anteprima e conferma. La nuova collezione QMD richiede un ulteriore consenso. Provati SDK simulato, file temporanei e ricerca QMD testuale isolata. Il gateway ha creato un archivio temporaneo da MD, TXT e PDF testuale senza cambiare la configurazione; DOCX verificato nella suite. Restano da verificare la procedura completa nell’app e gli embedding su un profilo pulito.

### 22 dicembre 2026: fallback e cartella Desktop

Il thread di generazione eredita i ContextVar della richiesta. Dopo un 429 su Z.ai, due prove di `/pagina/domanda` si sono concluse con Astra; in un processo nuovo è stata verificata la scelta della prima riserva Hermes dopo errore del provider. Non è stato provato l’esaurimento di tutte le riserve.

Selettore in Stato: scelta, anteprima e conferma con SDK simulato; prove su cartelle temporanee, inclusa la rilettura TOML dei percorsi Windows. Collaudo del dialogo nativo ancora aperto. Non cambia la collezione QMD.

> Cosa è stato fatto, cosa resta. Si aggiorna a fine di ogni sessione di lavoro.
> Piano di riferimento: `PIANO.md`. Ultimo aggiornamento: 22 dicembre 2026.

## Fase corrente

**Fase 3 in corso al 23 dicembre 2026, mattina.** Stato, pagina grande, apertura di un archivio, creazione Rapida e Intelligente e aggiornamento incrementale sono installati nell'app e collaudati da Ros nell'app reale. Pubblicato: commit `a51aabf`. Attivazione QMD di un archivio di prova provata il 22/12 (ripristinata subito dopo). L'indice di ricerca dopo un aggiornamento è sviluppato, revisionato, provato sul gateway, collaudato nell'app e pubblicato (`7de990e`); decisione del 23/12: la ricerca resta com'è, `output/` compreso (punto di ripresa qui sopra). Restano: palette, italiano nell'app reale, spia nella barra di stato globale, scarico dei file. Aperti anche: collaudo qualitativo della chat su più domande, latenza intermittente, misure su GPU, prova con 500 fonti. L'installazione pulita resta un requisito della Fase 4.

### Fase 3: primo incremento, la pagina dello stato (21 dicembre)

- [x] `desktop/plugin.js`: metà desktop per Hermes Desktop (SDK `@hermes/plugin-sdk`, ESM non compilato). Comando nella palette e voce nella barra laterale che aprono `/costellazione`; pagina con lo **stato reale** del Second Brain letto da `GET /api/plugins/costellazione/stato` con `ctx.rest` (porta autenticata dell'SDK, nessuna rete diretta); aggiornamento su richiesta, errori in pagina con Riprova, testi IT/EN, pulizia al dispose.
- [x] `tests/desktop.mjs`: test Node senza dipendenze, SDK simulato (palette, pagina, stato, aggiornamento su richiesta, errori, inglese, pulizia). Superato, insieme a `doctor` e `validate`.
- [x] **Provato sull'app reale (21/12, Desktop 1.0.8+39, inglese).** In **Agents → Hermes → Plugins** il backend `costellazione` risulta On; in fondo, distinto, l'interruttore **Costellazione** era Off e lo si porta On. Compare la voce nella barra laterale; apre la pagina dello stato: `ctx.rest` su `/stato` restituisce cartella e configurazione dal file, zero avvisi; **Refresh** confermato dal cambio dell'orario. La riga "Host context absent" riguarda `_ctx()` del backend (host isolato), non è un test della chat. Palette e italiano: verificati solo nei test con SDK simulato.
- I residui di questa fase sono elencati in fondo al secondo incremento (sotto).

### Fase 3: secondo incremento, la pagina grande (21-22 dicembre)

- [x] `desktop/plugin.js`: la pagina con due schede (**Costellazione** predefinita, **Stato**); la pagina grande letta una volta per attivazione da `GET /api/plugins/costellazione/pagina/integra` e montata in un iframe `srcdoc`; ponte `window.__COSTELLAZIONE_TRASPORTO__` che porta le chiamate dell'ADATTATORE a `ctx.rest` (la chat da `POST /pagina/domanda` arriva in un blocco unico di eventi, ricorniciato in SSE per la pagina). In `dashboard/plugin_api.py` le due rotte (`/pagina/domanda` riusa la stessa logica di `/pagina/chiedi`); in `lib/costellazione_core/pagina.py` l'ADATTATORE prende il ponte prima dell'SDK della dashboard. Vista per montaggio del modulo `lib/costellazione_core/pagina.py`: il gateway ricarica `dashboard/` ma non `lib/`. Micro-costellazione di attesa (tre stelle, due legami, bagliore in sequenza, solo CSS) nel modello.
- [x] **Test delle 07:46 (22/12):** `node --check` ok; `tests/desktop.mjs` OK; `tests/pagina.py` 35/35; `tests/flusso.py` 25/25; `tests/scheda.cjs` OK; `tests/preferenze.py` 9/9 (col Python dell'ambiente di Hermes); `git diff --check` pulito; `plugins doctor` OK (3 strumenti); `plugins validate` "Validation passed".
- [x] **Collaudo nell'app reale (Hermes Desktop v1.0.8+39, inglese):** pagina grande disegnata (74 articoli, 211 collegamenti); comandi Chiedi, "Risposta: ragionata", Rimescola, Adatta, Etichette, Effetti, campo di ricerca e Reload funzionanti. Chat "Che cos'è l'effetto ELIZA?": risposta in 16,4 s (recupero 5,47 s, primo pezzo 12,1 s) con citazione. "Che cosa dice Agazzi sul test di Turing?": risposta in 24,4 s (recupero 5,73 s, primo pezzo 20,9 s). Riga di attesa "preparo la risposta… 14 s" letta nell'albero di automazione durante l'attesa.
- [x] Ricerca semantica sul gateway reale: HTTP 200, 5 articoli, 2,8 s (chiamata autenticata, non dal mouse nell'app).
- [x] Micro-costellazione: vista in un'anteprima isolata con il CSS reale del modello e in una foto dell'app durante l'attesa; **non** ancora verificata in una foto ad alta risoluzione dell'app né nel browser web.
- [x] Le rotte nuove sono diventate attive nel gateway in esecuzione **senza riavvio** il 21/12, attivando il plugin (rimonta delle rotte).
- [ ] Residui della fase: ricerca Desktop provata con il mouse; palette e italiano nell'app reale; spia di stato nella barra di stato dell'applicazione (distinta da quella nella pagina); selettore della cartella; scarico dei file in Desktop. Il criterio della Fase 4 (installazione pulita) resta da provare.

### Fase 2: fatto e da fare

**Collaudo finale, 21 dicembre**

- Budget di attesa unico di 20 s per la riscrittura; se scade, domanda originale a QMD. Non è un limite globale della chat. Registro con query, QMD e percorso. Un SDK in ritardo può finire dopo la scadenza.
- Astra via Codex consegna il testo completo: eliminata la seconda chiamata. Verificati i parametri preparati dall’adattatore locale (Veloce `none` tradotto in `low`, Ragionata `medium` in questa configurazione). Non è una misura del ragionamento interno.
- Scheda reale: risposta con sei fonti, 50,2 s (query 20,06 s, diretta, QMD 17,82 s). Backend installato, due prove separate: 29,47 s e 8,61 s, una chiamata principale ciascuna. Nessuna garanzia di latenza a freddo o streaming progressivo se il trasporto accumula il testo.
- Suite Python: 156 controlli superati nel giro finale delle rispettive suite. Chat esterna 5/6 al primo giro, 6/6 alla ripetizione senza modifiche (caso fuori tema Lisbona). Test Node su SSE frammentato, UTF-8, citazioni, interruzione e assenza di contesto superato. `doctor` e `validate` superati; rivedere prima del catalogo gli avvisi su comando di installazione, import interni e buffering del bridge.


- [x] Collaudo di Ros (21/12/2026, vista grande, Veloce, `gpt-6.3-astra`): 15,48 s e 15,77 s a schermo. Registro 17:32:58 e 17:34:12: recupero 4,32 s e 4,18 s, entrambe in blocco. Alle 16:49:18, stesso modello ma modalità non registrata: 168,5 s di cui 142,39 s di recupero. Latenza intermittente ancora da verificare.
- [x] Ragionata, `gpt-6.3-astra`: 14,53 s e 14,39 s a schermo. Recupero 3,98 s e 3,66 s; entrambe in blocco. Media 14,46 s contro 15,63 s in Veloce. Due prove per modalità non bastano per stabilire un vantaggio sistematico.
- [ ] Collaudo qualitativo con Ros su più domande. I tempi non dimostrano equivalenza delle risposte.

- [x] Pagina grande: Chiedi a tutta larghezza, Risposta sulla riga successiva, poi due coppie simmetriche. Ragionata predefinita (eredita Hermes); Veloce resta selezionabile e persistente. Verifica nel browser a 320, 390 e 1440 px, in entrambe le modalità.

- [x] Strumenti per l'agente: `costellazione_stato`, `costellazione_cerca`, `costellazione_chiedi` (test 5/5; `doctor`: 3 strumenti registrati)
- [x] Nucleo generico: funziona su qualsiasi cartella di note (titoli, classificazione, collezione QMD configurabile con `collezione` nel file); identico sulla struttura di Ros (parità 17/17, cartella generica 7/7)
- [x] **La costellazione nella scheda**: 114 stelle e 256 legami sul second brain di Ros in 5 s (163 dai link tra le note, 93 dai vicini di QMD); costruzione in background con avanzamento, risultato conservato finché le note non cambiano (`cache/costellazione-mappa.json`), bottone "Ridisegna"; clic su una stella = anteprima della nota + "Cerca questa nota". Vista in un browser vero: si disegna, si clicca, si legge
- [x] Incognita C chiusa da Ros (20/12): QMD accettato come dipendenza del prodotto
- [x] Scheda nella barra laterale: **c'è**, in fondo sotto "Plugins" (verificato nel browser); nella dashboard di Ros era solo fuori vista
- [x] **Installazione guidata nella scheda**: lista di controllo (Node 22+, QMD, motore in esecuzione, cartella con numero di note), comandi da copiare solo per quello che manca, cartella e collezione salvabili dall'interfaccia (scritte nel file di configurazione conservando le altre chiavi), bottone "Indicizza" (update e, se servono, embed) in background con l'output riga per riga. Test **13/13**; provata nel browser (4 controlli ✓, cartella inesistente rifiutata). Commit `044b787`
- [x] Scelta della cartella delle note dall'interfaccia (campo di testo e "Salva la cartella", nel riquadro qui sopra)
- [x] **Riscaldamento vero e tempo visibile** nella pagina grande (notte del 21/12, decisione di Ros: «fare 1 e 2 e verificare 4»): la misura di Ros era 82,14 s per la prima domanda (a freddo) e 18,6 s per la seconda; il recupero a regime costa 2,5-4 s, il resto e' la scrittura del modello, che nel plugin arriva in un blocco solo. Ora `/pagina/riscalda` scalda il percorso ausiliario e QMD appena la pagina si apre (e al tocco della casella, come nell'originale), e mentre il modello scrive la pagina mostra «scrivo la risposta… N s» (evento `attesa` al secondo, dal filo che aspetta il modello)
- [x] Schermata del README della pagina grande **con tutta la costellazione** (21/12, commit `b428158`): vista "Adatta", sola pagina senza la barra della dashboard, 1440x854. A vista intera i titoli non si vedono per costruzione (nel modello di Ros si disegnano in scala con lo zoom: 7-8 pixel), come nella pagina di default. Con gli effetti accesi lo scatto va in timeout nel browser di prova: li si spegne (`b-animazione`) o si congela `requestAnimationFrame` nell'iframe, con piu' tentativi
- [x] **Riscaldamento del modello principale**, verificato da Ros (21/12): «prima domanda 17,87 s, seconda 7,07 s» (rispondeva DeepSeek 4.1 Flash, entrato perché la quota GLM era finita: scrive piu' in fretta di GLM); prima della correzione 84,23 s e 15,28 s. La micro-chiamata «Rispondi solo: ok» (8 token, una volta per processo, in un filo separato dal costruttore di query) scaldi il modello principale all'apertura della scheda e della pagina grande
- [x] **Risposta a pezzi (streaming)** (21/12): `ClienteHermes.flusso` legge `call_llm(stream=True)` (flusso grezzo, **senza** catena di riserva di Hermes) e `Api.flusso_chat` lo usa quando il cliente lo ha; se il flusso non si apre o finisce senza testo ricade sulla chiamata in blocco, se si interrompe dopo aver scritto l'errore sale. Provato con `glm-5.4`: la risposta cresce 45 -> 958 caratteri in 3,4 s, 6 citazioni. La scheda ridotta (`/chiedi`) resta in blocco
- [x] **Riga che oscillava** (trovato col campionamento fitto): il timer della pagina "cerco i passaggi… N s" (ogni 400 ms) si fermava solo a fine flusso e alternava la riga con "scrivo la risposta…": ora si ferma quando arrivano i passaggi (sostituzione su `parti.forEach(gestisciEvento)`)
- [x] **Ragionamento per chiamata** (21/12): impostazione `ragionamento` nel file (`SB_RAGIONAMENTO`), passata come `reasoning_config={"effort": …}` solo alla chat. Misura con `glm-5.4`, stessa domanda (Intenzionalita per Agazzi), 6 citazioni tutte e due le volte: recupero 3,3-4,0 s; primo testo ~19-20 s con `medium` (impostazione di Hermes) e ~10 s con `none`; totale 22,6 s contro 13,7 s; 974 contro 809 caratteri. Le due risposte sono salvate in `cache/scratch/risposta-medium.txt` e `risposta-none.txt`. **Una domanda sola**: la qualita' va giudicata da Ros su altre domande
- [x] **Interruttore Veloce / Ragionata nella scheda** (21/12, richiesta di Ros): accanto alla casella della domanda; `GET /preferenze` (leggera) e `POST /preferenze/ragionamento`, che scrive o toglie la riga `ragionamento` nel file (le altre restano) e butta l'istanza del nucleo: vale per scheda, pagina grande e strumenti. Provato nel browser (all'apertura Ragionata, dopo il clic Veloce) e dal file vero; le rotte sono provate a parte con una casa temporanea (`tests/preferenze.py` 8/8). Il file vero e' stato riportato assente dopo la prova
- [x] Prima indagine: misurati 124,06 s nel recupero, senza separazione query/QMD. Non è possibile attribuire con certezza i 288,41 s iniziali a un singolo componente.
- [x] **Registro del plugin** `HERMES_HOME/logs/costellazione.log` (`pagina.annota`): per ogni domanda recupero, primo pezzo, totale, via, modello, pezzi e caratteri (scheda e pagina grande). Il registro di Hermes non vede le chiamate al modello del plugin: senza questo la causa sopra non si vedeva
- [ ] Fase 4: prova su un **profilo Hermes pulito** con una cartella di note nuova: il prodotto funziona in dieci minuti senza manuale. **Tentato il 20/12 e non valido**: la dashboard isolata con `HERMES_HOME` temporaneo carica comunque i plugin dalla casa vera e il processo figlio risolve la casa in quella vera (il "Salva la cartella" ha scritto due volte `costellazione.toml` nella casa vera: rimosso entrambe le volte, casa verificata pulita). Servono un secondo installazione di Hermes o il meccanismo dei profili (`HERMES_HOME/profiles/<nome>`): da studiare in Fase 4, insieme al criterio "installazione ripetuta da zero su un'altra macchina"
- [x] Rifinitura della mappa nella scheda (zoom, trascinamento, etichette, "Reimposta la vista"), verificata da Ros il 20/12. Resta da rifare la schermata `docs/costellazione.png` della scheda con la versione nuova (oggi 1,2 MB: da alleggerire)
- [x] **"Indicizza" con la stima del tempo e l'avviso CPU** (fatto nella notte): `avvio.leggi_doctor` legge `qmd doctor` (dispositivo, core matematici, documenti con vettore, documenti da ricalcolare: il numero buono, non gli "hash" di `qmd update`), `stima_indicizzazione` (35 s per blocco su CPU, misurato; GPU da misurare), rotta `/diagnosi` (lenta: `doctor` carica il modello, anche un paio di minuti; conservata dieci minuti), nella scheda la riga "Velocità del calcolo dei vettori" (arancione su CPU) e "Prima di indicizzare: …"; durante il lavoro i minuti trascorsi, alla fine il tempo dei vettori. Test `tests/diagnosi.py` 13/13, impostazioni 13/13; provata nel browser ("CPU (4 core matematici): lenta senza GPU", "nessun vettore da ricalcolare… · 123 documenti"). Da fare: misurare su una macchina con GPU
- [x] **La pagina grande della costellazione** dentro la scheda (sua richiesta del 20/12: «come quella che uso dal browser»): il modello del suo second brain (`dashboard/pagina/costellazione-modello.html`) usato **tal quale**, coi dati generici di `lib/costellazione_core/pagina.py` (id uguali a quelli delle citazioni, gruppi dal primo livello di cartella, senza fonti); rotte `/pagina`, `/pagina/stato`, `/pagina/cerca`, `/pagina/chiedi` (flusso di eventi). "Apri grande" attacca la velatura al `body` (dentro la scheda la barra laterale di Hermes le starebbe sopra) e incorpora la pagina in `srcdoc`; l'adattatore in testa devia le quattro chiamate al backend del plugin. Test `tests/pagina.py` 18/18; provata nel browser: 74 articoli · 163 collegamenti, ricerca semantica, chat `glm-5.4` 25,9 s con 6 citazioni, scheda della nota con link. Commit `54ba8e7`. Per Ros: serve il **riavvio della dashboard** (backend nuovo)

### Relazione finale del giorno zero

| Incognita | Esito | Prova |
|---|---|---|
| A: la chat usa il modello di Hermes, senza chiavi | **chiusa** | `/chiedi` risponde `glm-5.4` / `zai` in 19-26 s, dal server e nel browser di Ros. Con l'isolamento `host` il backend non ha `ctx`: chiama `agent.auxiliary_client.call_llm` direttamente |
| B: la pagina sta dentro la scheda | **chiusa** | l'interfaccia madre scarica la pagina con `SDK.authedFetch` e la mette in un iframe con `srcDoc`; un iframe che chiedeva da solo riceveva "Unauthorized". Ros ha visto le stelle |
| C: QMD come dipendenza | **misurata, da decidere** | QMD 2.9 vuole Node 22; Hermes non lo porta; il catalogo vieta binari |

Nota sulla scheda: all'indirizzo `/costellazione` la pagina c'è, ma la voce non si vede nella barra laterale di Ros (probabilmente nel menu di overflow): da sistemare nella Fase 2 (posizione, o voce sempre visibile). Repository: `ff72c39` (backend), `ff33826` (scheda firmata). Plugin installato nel profilo di Ros e attivo.

### Decisione sul motore di ricerca (19/12/2026, sera)

- **Il prodotto avra' QMD completo**: embedding + BM25 + espansione nativa della query + **reranking**. Agli utenti si consiglia una macchina con **GPU**; su CPU funziona ma lento sui corpus grandi.
- **Il second brain di Ros resta com'e'**, senza reranking, finche' resta piccolo (74 articoli): la sua richiesta esplicita. Il reranker di QMD (Qwen3-Reranker-0.6B) e' configurato ma non scaricato; il servizio chiama con `rerank: False`.
- Conseguenza per l'incognita C: la strada "motore di embedding in puro Python" resta possibile solo se offre anche un reranker (per esempio un cross-encoder ONNX via fastembed), altrimenti viola questa decisione.

## Regola di lavoro sul consumo (datami da Ros il 19/12/2026)

- Il lavoro si fa con **GLM**. Il monitor avvisa a 80, 90 e 95% (`monitora_glm.py`, ogni 5 minuti).
- **Quando GLM raggiunge la soglia, ci si ferma**: si chiude il passo in corso, si aggiorna questo registro e si
  aspetta il reset di Ros. Non si apre nessun passo nuovo.
- **DeepSeek 4.1 Flash** (primo nella catena di riserva di Hermes) per questo progetto serve **solo a completare
  l'attività già in corso** quando GLM si esaurisce; poi ci si ferma. Mai iniziare un passo nuovo su DeepSeek.

## Fatto

| Data | Cosa | Esito |
|---|---|---|
| 19/12/2026 | Idee di packaging confrontate (plugin, skill, programma a sé) | scelta: plugin unificato di Hermes |
| 19/12/2026 | Screening del marchio "Second Brain" | non registrabile: generico, opposto da Forte Labs, affollato |
| 19/12/2026 | Screening del marchio "Costellazione" (EUIPO) | libero per software (classi 9 e 42); solo due marchi alimentari |
| 19/12/2026 | Verifica dei domini | liberi `.ai`, `.io`, `.dev`, `.software`, `.pro`, `.legal`; occupati `.it`, `.com`, `.app`, `.eu` |
| 19/12/2026 | Decisioni: nome, licenza Apache 2.0, open core, verticali, GitHub | confermate da Ros |
| 19/12/2026 | Piano e registro scritti | questo documento |
| 19/12/2026 | 0.1 Repository | `github.com/rosariomoscato/costellazione`, pubblico, Apache 2.0, commit `2acd5cc` |
| 19/12/2026 | 0.2 Scheletro del plugin | `plugin.yaml`, strumento `costellazione_stato`, backend con tre rotte, scheda della dashboard. `hermes plugins doctor --ci` ok; `hermes plugins validate` **passed** (commit `f150df0`) |
| 19/12/2026 | 0.3 Incognita A (modello di Hermes) | **risolta sulla documentazione ufficiale**: `ctx.llm.complete(...)` usa provider e modello dell'utente, senza chiavi. Limite: nessuno streaming, risposta in un pezzo. Prova dal vivo: rotta `/chiedi` già scritta, da esercitare nella scheda |
| 19/12/2026 | 0.4 Incognita B (pagina nella scheda) | contratto misurato: script che registra una pagina React con `window.__HERMES_PLUGINS__.register`, SDK dell'host per le chiamate (`SDK.fetchJSON`, autenticazione gestita), backend che può servire HTML. Prova dal vivo da fare |
| 19/12/2026 | 0.5 Incognita C (QMD) | misurato: QMD 2.9 richiede **Node 22 o superiore**; Hermes non porta Node; il catalogo vieta di includere binari. Decisione aperta |
| 19/12/2026 | Git: il push si fermava in attesa del gestore credenziali | corretto nel repository con le credenziali di `gh` (push in 3 s) |
| 19/12/2026 | Catena di riserva di Hermes | DeepSeek 4.1 Flash resta primo (voluto da Ros), poi Gemini sul gateway; regola d'uso qui sotto |
| 19/12/2026 | **Fase 1, passo 1: nucleo estratto** | `lib/costellazione_core/` (623 righe di logica copiate tal quali da `serve_static.py`). Parita' deterministica contro l'originale **17/17**; accettazione della ricerca **13/13** in 34 s; commit `ef86851` |
| 19/12/2026 | Fase 1, passo 2: ricerca dentro il plugin | rotta `/cerca` e casella nella scheda; provata nell'host del plugin: 3,7 s, risultati giusti |
| 19/12/2026 | Fase 1, passo 3: cliente del modello sostituibile | `ClienteHermes` (modello di Hermes, senza chiavi) e `ClienteFinto` (prove). Chat del plugin con citazioni e fonti. Test chat **6/6** (3 dentro tema con citazioni valide, 2 fuori tema senza). Nell'host: `glm-5.4`, 6 fonti, citazioni valide; commit `5ec9f8a` |
| 19/12/2026 | Trappola trovata e chiusa | `tools.py` nella radice del plugin oscurava il pacchetto `tools` di Hermes: il nucleo e' in `lib/` e in percorso si mette solo quello |
| 20/12/2026 | **Fase 1 chiusa** | configurazione esplicita (`costellazione.toml`, test 10/10); costruttore di query sul compito ausiliario rapido (recupero chat 8,63 → 2,5 s nell'host); pacchetto `costellazione-core` 0.1.0 costruito e installato in ambiente pulito; README; commit `e3921b3`, `2be26aa` |
| 20/12/2026 | **Fase 2: via di Ros** | «torna, procediamo»: QMD accettato come dipendenza (incognita C chiusa) |
| 20/12/2026 | Fase 2: strumenti per l'agente | `costellazione_stato`, `costellazione_cerca`, `costellazione_chiedi`; test 5/5; commit `cbaf891` |
| 20/12/2026 | Fase 2: nucleo generico | qualsiasi cartella di note; collezione QMD configurabile; parità 17/17, generica 7/7; commit `863ef6f` |
| 20/12/2026 | Fase 2: la costellazione nella scheda | 114 stelle, 256 legami in 5 s; costruzione in background, risultato conservato, stelle cliccabili; vista e provata nel browser; commit `d961c1c` |
| 20/12/2026 | Fase 2: **collaudo di Ros** (7 passi) | costellazione nella sua dashboard (114/256); clic su stella e "Cerca questa nota" ok; chat `glm-5.4` recupero **2,91 s**; voce "Costellazione" in fondo alla barra e apre la scheda; `costellazione_stato` e `costellazione_cerca` chiamati dall'agente (3,16 s, 5 articoli). Due difetti trovati da lui e chiusi: handler(args) dei plugin (commit `5300456`) e gateway che non ricarica `tools.py` (disable/enable) |
| 20/12/2026 | Documenti e schermate | README riscritto (cosa fa oggi, requisiti, installazione, configurazione con `collezione`, sette test); due schermate scattate dal browser e verificate: `docs/costellazione.png`, `docs/chat-con-citazioni.png`; piano con l'avanzamento e la scheda del catalogo (`image`, `screenshots`) |
| 20/12/2026 | Fase 2: installazione guidata | riquadro "Configurazione e installazione": controlli di Node, QMD e motore; comandi da copiare; cartella e collezione salvabili dal file di configurazione; "Indicizza" in background (update + embed se servono) con output riga per riga. Test 13/13; provata nel browser. Nota: `qmd update` lanciato a mano alle 17:40 ha toccato l'**indice** di QMD di Ros (manutenzione ordinaria, note intatte, ricerca vettoriale verificata); `qmd embed` (123 vettori da ricalcolare) non lanciato: serve il suo via. Commit `044b787` |
| 20/12/2026 | Prova su profilo pulito: **non valida**, con un incidente chiuso | la dashboard isolata con casa temporanea carica i plugin dalla casa vera: "Salva la cartella" ha scritto `costellazione.toml` nella casa vera (due volte). Rimosso entrambe le volte, casa verificata pulita. Corretto alla radice: il plugin ricava la casa di Hermes dalla propria posizione (`0b8f25d`). Il criterio "profilo pulito" resta aperto: serve un'altra strada |
| 20/12/2026 | **La pagina grande dentro il plugin** (notte, lavoro autonomo su GLM) | il modello della costellazione del second brain, usato tal quale, con dati generici; "Apri grande" nella scheda; ricerca, lettura delle note e chat provate nel browser (chat `glm-5.4` 25,9 s, 6 citazioni; dalla citazione si apre la nota). Due lezioni: una velatura "a tutto schermo" va attaccata al `body` della dashboard (altrimenti sta sotto la barra laterale), e `index.js` va copiato in `dashboard/dist/`. Nel browser di prova (senza GPU) gli effetti in movimento vanno spenti appena caricata la pagina: il motore di prova cede |
| 20/12/2026 | **Due difetti trovati da Ros nella pagina grande, corretti e provati col clic vero** (notte) | (1) "Chiedi" nel dialogo non faceva nulla: il sandbox dell'iframe non aveva `allow-forms` e il browser bloccava l'invio del form in silenzio (l'evento simulato dei test lo nascondeva). Ora `allow-forms` + `allow-popups`. (2) I punti `raw` erano 40 note qualunque, scollegate: ora sono le **fonti** come nel second brain (anello, legami a chi le cita, legenda "Fonti in raw", testo delle note, file apribili dal backend). Numeri identici all'originale: 74 articoli · 211 collegamenti · 71 fonti (336 con le fonti attive). Test 26/26. Commit `5ebd4d7` |
| 20/12/2026 | **`qmd embed` misurato** (avviato da Ros dal bottone "Indicizza la cartella") | QMD diceva "123 unique hashes need vectors", ma il lavoro vero era **3 documenti / 28 chunks**; tempo **16 minuti e 16 secondi** su CPU = **circa 35 secondi per chunk**. Vettori 478 → 506, lucchetto liberato, ricerca vettoriale verificata. Dato per il prodotto: su CPU un corpus professionale (migliaia di pagine) diventa impraticabile, quindi la GPU consigliata nella decisione del 19/12 non è un vezzo. Il messaggio di QMD sugli hash non corrisponde al lavoro effettivo |
| 21/12/2026 | **Fase 3: primo incremento dell'app Desktop** | `desktop/plugin.js` (palette, barra laterale, pagina dello stato da `/stato` via `ctx.rest`) e `tests/desktop.mjs` con SDK simulato; test Node, `doctor` e `validate` superati. **Provato sull'app reale** (Desktop 1.0.8+39, inglese): backend `costellazione` On e interruttore separato **Costellazione** portato On in Agents → Hermes → Plugins; voce nella barra laterale, pagina dello stato con cartella e configurazione dal file e zero avvisi, **Refresh** confermato dal cambio dell'orario. "Host context absent" riguarda `_ctx()`, non la chat. Palette e italiano: solo nei test. Restano mappa, ricerca, chat, spia nella barra, selettore della cartella |
| 22/12/2026 | **Fase 3: secondo incremento, la pagina grande nell'app Desktop** | Pagina in iframe con schede Costellazione e Stato, rotte `/pagina/integra` e `/pagina/domanda`, ponte della pagina verso `ctx.rest`, micro-costellazione di attesa. Test delle 07:46 tutti verdi (`desktop.mjs` OK, pagina 35/35, flusso 25/25, scheda OK, preferenze 9/9, `doctor` e `validate` ok). Collaudato nell'app reale (Desktop 1.0.8+39): costellazione disegnata (74 articoli, 211 collegamenti), comandi e chat funzionanti (16,4 s e 24,4 s), ricerca sul gateway HTTP 200 in 2,8 s. Residui: ricerca Desktop col mouse, palette e italiano nell'app reale, spia nella barra di stato, selettore della cartella, scarico dei file |

## Decisioni prese

Vedi la tabella 1 di `PIANO.md`. In breve: **Costellazione**, Apache 2.0, open core, verticali Legale e Commercialista, codice su `rosariomoscato/costellazione`.

## Da fare

### Test manuali nell'app reale (22 dicembre 2026)

- [x] Riavvio dell’interruttore Desktop e pulsanti **Open an existing Second Brain** / **Create a new Second Brain**: Ros, 22/12 ore 17, nessun errore.
- [x] Creazione intelligente dall’app: Ros, 22/12 ore 17. Riepilogo con 2 documenti e 0 esclusi, **Intelligent** con avviso sul fallback e «cost unavailable», 3 schede e tema con divergenza sugli orari. Riferimenti verificati sul disco: doc-001 (locandina.md) indica le 16 e doc-002 (manifesto.txt) le 15. Il tema doc-003 attribuisce correttamente entrambi gli orari. Modello effettivo non annotato.
- [x] Chiusura con **Not now**, senza **Add to QMD and open**: confermato da Ros.
- [x] Apertura con **Open an existing Second Brain**: Ros, 22/12 ore 17, percorso dell'archivio di prova e avviso prima di **Save folder**, chiuso con **Cancel** senza salvare.
- [x] Creazione rapida da zero (**Quick**): Ros, 22/12 ore 17, un documento: 1 scheda, nessuna sintesi AI, configurazione personale invariata (verificato sul disco).
- [x] Attivazione QMD di un archivio di prova (**Add to QMD and open**): Ros, 22/12 ore 18:13, dopo una creazione rapida di quattro documenti. Collezione `brain-…` creata nel catalogo con i quattro documenti, messaggio «Archive opened. For semantic search, finish embedding in the dashboard». Dal backend la ricerca trova le schede di prova con una domanda naturale («orario del concerto Aurora», «gricia guanciale»); su quattro documenti «gricia» e «ingredienti della gricia» da sole danno zero risultati: comportamento di QMD su raccolte piccole, da verificare su un archivio vero. Poi configurazione riportata ai valori di prima (file vuoto) e collezione di prova rimossa: `wiki` con 123 documenti, nessun vettore da calcolare.
- [x] Dopo un aggiornamento il rapporto offre la via per l'indice: **Aggiorna l'indice di ricerca** per un archivio già aggiunto a QMD, **Aggiungi a QMD e apri** per uno mai attivato. Sviluppato il 22/12 sera, provato in automatico e sul gateway reale con QMD isolato (sezione in testa).
- [x] Indice di ricerca dopo un aggiornamento, nell'app reale: fatto da Luna il 22/12 alle 23:20 guidando Hermes Desktop dall'esterno (Ros lontano dal computer). Creazione rapida di due documenti e «Add to QMD and open» (raccolta di prova con 2 documenti), terzo documento aggiunto, «Update of an existing archive · 1 new», «Update archive», rapporto con «Update search index» e «Not now», poi «Archive updated and search index updated» e «Search index updated in 1 s. Some cards have no vectors: compute them from the dashboard» (raccolta di prova a 3 documenti); ricerca dalla pagina grande, «carbonara guanciale»: «3,9 s · 1 articolo», risultato «carbonara». Osservazioni: «carbonara» da sola dà zero risultati (QMD su raccolte piccole); rileggendo la raccolta personale `qmd update` ha recepito `output/Articolo_Eliza_e_Turing.md` del 21/12, mai indicizzato prima: ora 124 documenti. I vettori del documento nuovo sono stati calcolati il 22/12 alle 23:44 dal backend su indicazione di Ros (embed su CPU: 5 frammenti in 4 min 41 s, nessuno più da calcolare). Al termine: configurazione ai valori di prima, raccolta di prova rimossa, catalogo con la sola `wiki`. La cartella di prova è stata rimossa il 22/12 alle 23:35, su indicazione di Ros.
- [x] Ricerca con il mouse nell'app reale: Ros, 22/12 ore 18:25, «effetto ELIZA» con molti risultati e nodo evidenziato con i collegati. Su sua decisione il clic su un risultato ora apre subito la nota anche per gli articoli (nel modello originale selezionava e centrava soltanto la stella): due gestori del modello, test `tests/pagina.py` 37/37, installato e verificato sulla pagina servita dal gateway.
- [x] Aggiornamento dall’app: Ros, 22/12 ore 17, con 1 fonte nuova e 1 modificata: «Update of an existing archive» con 1 new, 1 changed, 1 unchanged, 0 missing, poi **Update archive** senza errori.
- [ ] Da valutare: nella prova `tests/strumenti.py` il modello di riserva (Gemini) ha risposto due volte su tre senza citazioni `[n]`, regolare alla ripetizione; capire se serve un richiamo più netto quando il fallback cambia modello.
- [ ] Restano aperti dall'app reale: palette, italiano, spia nella barra di stato globale, download dei file; installazione pulita in Fase 4.
- [ ] Aggiornamento incrementale: implementato il 22/12/2026 nel pomeriggio (sezione in testa), da installare nell'app al ritorno di Ros e da collaudare insieme ai percorsi di creazione. Criteri e protezione degli interventi manuali in `PIANO.md`, Fase 3.

### Subito

- [x] Dashboard personale riavviata dopo installazione, porta 9119 HTTP 200.
- [x] Scheda ridotta e vista grande usano lo stesso endpoint SSE. `/chiedi` JSON resta disponibile per compatibilità.
- [x] Nuova schermata `docs/costellazione.png`, 146962 byte, mappa completa.
- [x] Procedura di verifica della chat e dei tempi spostata in un riferimento dedicato.
- [ ] Ros: comprare `costellazione.ai` e `costellazione.legal` (esito della verifica nei registri marchi: skill `trademark-domain-screening`)
- [ ] Ros: decidere se incaricare il consulente per il marchio (EUIPO, classi 9 e 42, circa 900 euro)

### Fasi successive

- [ ] Fase 3: pagina nell'app Desktop di Hermes (palette, spia di stato, it/en). Due incrementi **collaudati nell'app reale** (21-22/12: pagina dello stato; pagina grande con schede Costellazione e Stato). Restano: ricerca Desktop col mouse, palette e italiano nell'app reale, spia nella barra di stato, selettore della cartella, scarico dei file
- [ ] Fase 4: pubblicazione (README con schermate, validate, release, scheda del catalogo, sito minimo; misurare l'embedding su una macchina con GPU)
- [ ] Fase 5: verticali a pagamento (Legale, poi Fisco)

### Chiuse, per memoria

- Giorno zero: incognita A (il modello di Hermes risponde senza chiavi nostre), B (la pagina compare nella scheda) e C (QMD accettato come dipendenza del prodotto) chiuse il 19-20 dicembre 2026.
- Fase 1 (nucleo) completata il 20/12/2026, con un giorno di anticipo sul piano.

## Nota tecnica utile

- Il Python con cui girano gateway e dashboard: `installs\55d3096cc2b8663d\environments\48282f5529ef4fb6aa370651d0e4a282\venv\Scripts\python.exe` (ha fastapi, ruamel). Le sonde: `cache\scratch\sonda_schede.py`, `sonda_schede2.py`.
- Gli script di prova della dashboard (avvio con winpty, scambio del biglietto): `cache\scratch\prova_dashboard.sh`, `scambia_e_prova.sh`.

## Note

- Registro italiano dei marchi (UIBM) non verificato in automatico: lo fa il consulente.
- Il DNS del router di casa risponde in timeout: per i controlli usare 8.8.8.8. Ros vuole occuparsene più avanti.