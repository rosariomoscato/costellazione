# Costellazione: piano di prodotto

> Il secondo cervello di chi lavora con documenti e note, come plugin di Hermes.
> Questo è il piano di riferimento. Il registro di ciò che è fatto e di ciò che resta è in `STATO.md`.
> Aggiornato il 23 dicembre 2026.

## 1. Le decisioni già prese

| Argomento | Decisione | Perché |
|---|---|---|
| Nome | **Costellazione**; "Second Brain" resta nella descrizione («il tuo Second Brain per i documenti») | "Second Brain" è generico, contestato (Forte Labs) e affollato; "Costellazione" è libero per il software in Europa (EUIPO) ed è già il nome della mappa |
| Licenza | **Apache 2.0** per il nucleo; licenza commerciale per i pacchetti a pagamento | concessione brevetti, marchio non concesso, obbligo di dichiarare le modifiche |
| Modello | **open core**: base gratis, verticali a pagamento | adozione nel catalogo di Hermes + ricavi dai verticali e dal supporto |
| Verticali | **Legale**, poi **Commercialista** | caricamento PDF, Word, scansioni (OCR), citazioni con numero di pagina, archivi separati per cliente o fascicolo |
| Codice | GitHub `rosariomoscato/costellazione`, pubblico | `hermes plugins install rosariomoscato/costellazione` |
| Utente iniziale | chi usa Hermes e ha note in Markdown | è ciò che il prodotto sa fare già oggi |
| Distribuzione | repository GitHub, poi catalogo curato di Hermes | il catalogo chiede sorgente leggibile (regola 17): Apache 2.0 va bene |
| Domini | `costellazione.ai` (principale) e `costellazione.legal` (verticale) | liberi il 19/12/2026; li registra Ros |
| Marchio | ricerca completa del consulente, poi deposito EUIPO classi 9 e 42 (900 €) | lo screening automatico è fatto e favorevole; serve l'parere di un professionista |
| **Motore di ricerca del prodotto** | **QMD completo**: embedding + ricerca lessicale + espansione nativa della query + **reranking**; agli utenti si consiglia una macchina con **GPU** | decisione di Ros del 19/12/2026. Il reranking migliora i primi risultati, che sono quelli che la chat legge, e diventa indispensabile sui corpus grandi dei verticali. Su CPU resta possibile ma lento: per i corpus piccoli basta, per quelli professionali no |
| **Il second brain di Ros** | resta **senza reranking** finché resta piccolo (74 articoli) | sua decisione del 19/12/2026: va bene così; il reranker (Qwen3-Reranker-0.6B) è configurato in QMD ma non scaricato |

## 2. Cosa diventa il materiale che esiste

| Oggi | Nel prodotto |
|---|---|
| `serve_static.py` (servizio, ricerca, chat) | pacchetto `costellazione-core`: ricerca, chat con citazioni, API |
| `costellazione.html` (mappa, chat) | scheda della dashboard di Hermes e pagina dell'app Desktop |
| QMD (motore di ricerca locale) | dipendenza che il plugin installa e gestisce |
| Provider del modello | quello già configurato in Hermes (da confermare nello spike) |
| Cartella delle note | scelta dall'utente con il selettore dell'app |
| Backup, job della posta, Gazzetta | fuori dal prodotto: restano cose di Ros |

## 3. Le fasi

**Avanzamento al 23 dicembre 2026** (i dettagli sono in `STATO.md`):

| Fase | Stato | Quando |
|---|---|---|
| 0. Giorno zero | **completata** | 19/12/2026 |
| 1. Nucleo | **completata** | 20/12/2026, con un giorno di anticipo sul piano |
| 2. Plugin | **chiusa per lo sviluppo**: fatti strumenti per l'agente, nucleo generico, costellazione nella scheda e a tutto schermo (la pagina grande, con ricerca, fonti e chat), installazione guidata di QMD, scelta della cartella, stima dei tempi, riscaldamento del motore, chat a pezzi; Ragionata predefinita (eredita Hermes), Veloce opzionale. Resta il criterio del profilo pulito (rimandato alla Fase 4 con un altro metodo) | 19/12 - 21/12/2026 |
| 3. App Desktop | **completata** il 23/12/2026: stato, mappa e chat, apertura, creazione Rapida/Intelligente, aggiornamento incrementale (prova con 500 fonti), indice di ricerca dopo un aggiornamento, palette, selettore Auto/Italiano/English, spia globale, download fino a 4 MiB, collaudati nell'app reale (dettagli in `STATO.md`) | 21/12/2026 - 23/12/2026 |
| 4. Pubblicazione | da fare (le prime due schermate per il README ci sono già: `docs/`) | |
| 5. Verticali | da fare | |

### Fase 0: giorno zero (1 giorno)

Scopo: togliere il rischio dalle tre incognite prima di investire due settimane.

| Passo | Cosa | Accettazione |
|---|---|---|
| 0.1 | creare `~/costellazione`, `git init`, licenza, README minimo, primo commit, push su `rosariomoscato/costellazione` | repository visibile con licenza e README |
| 0.2 | plugin vuoto con `plugin.yaml`, una scheda dashboard, uno strumento, un backend che risponde | `hermes plugins validate` passa; la scheda compare |
| 0.3 | incognita A: la chat del plugin può usare il modello configurato in Hermes | una risposta ottenuta senza chiave nostra |
| 0.4 | incognita B: la pagina della costellazione entra nella scheda dashboard | mappa e ricerca visibili nella scheda |
| 0.5 | incognita C: QMD come dipendenza (Node) | installazione e indicizzazione di una cartella di prova dal plugin |
| 0.6 | relazione dello spike in `STATO.md` con le tre risposte e i costi misurati | decisione go / aggiustamento |

### Fase 1: il nucleo (3-4 giorni)

Estrarre da `serve_static.py` il pacchetto `costellazione-core`, senza cambiare comportamento.

- ricerca semantica, recupero dei passaggi, chat con citazioni, protezioni (fuori tema, azioni rimesse a Hermes);
- configurazione esplicita: cartella delle note, provider del modello, indirizzo di QMD;
- test: le 13 domande di accettazione e i due fuori tema già usati, più un test della chat;
- criterio: stessi risultati di oggi sul second brain di Ros, che continua a girare com'è.

### Fase 2: il plugin (3-4 giorni)

- strumenti per l'agente (`costellazione_cerca`, `costellazione_chiedi`);
- backend (`dashboard/plugin_api.py`) che espone le API del nucleo;
- installazione di QMD e indicizzazione guidata dalla scheda;
- scheda della dashboard: mappa, ricerca, chat, stato;
- criterio di distribuzione trasferito alla Fase 4, non ancora verificato: su un profilo Hermes pulito, con una cartella di note, il prodotto funziona in dieci minuti senza leggere un manuale.

Fatto nella notte tra il 20 e il 21/12 (lavoro autonomo):

- la **pagina grande della costellazione** dentro la scheda: il modello del second brain usato tal quale, con ricerca,
  legenda, fonti di `raw/` legate agli articoli e chat; "Apri grande";
- la **stima dei tempi** nell'indicizzazione (CPU o GPU, documenti da ricalcolare) e l'avviso quando il motore gira su CPU;
- il **riscaldamento del motore** appena la pagina si apre e il **tempo visibile** mentre il modello scrive.

Chiusura sviluppo Fase 2 (21/12): Ragionata predefinita e Veloce opzionale, senza cambiare la lunghezza.
Entrambe le viste leggono gli eventi progressivi; una risposta già completa viene usata una volta sola.
La riscrittura ha un budget unico di 20 s, separato da QMD. Prima della distribuzione restano il collaudo
su installazione pulita e la verifica delle prestazioni a freddo su hardware di riferimento.

### Fase 3: l'app Desktop (2-3 giorni)

- pagina "Costellazione" con la stessa interfaccia;
- comando dalla palette, spia di stato nella barra, apertura e creazione guidata del Second Brain (collaudo Desktop da completare);
- inglese e italiano;
- Rapida e Intelligente: import di prova con conferma esplicita completato in Desktop il 22/12 (Ros, archivio di prova, chiuso con **Not now**, collezione personale non cambiata);
- criterio: stesso giro di prova dell'app Desktop.

Primo incremento (21/12): `desktop/plugin.js` con comando in palette, voce nella barra e pagina dello stato reale da `/stato` via `ctx.rest`, testi IT/EN; test `tests/desktop.mjs` su SDK simulato, `doctor` e `validate` superati. **Verificato sull'app reale il 21/12** (Desktop 1.0.8+39, inglese): in Agents → Hermes → Plugins il backend è acceso e un interruttore separato **Costellazione** porta la metà desktop On; compare la voce nella barra laterale, la pagina mostra cartella e configurazione dal file con zero avvisi, **Refresh** cambia l'orario. Palette e italiano restano verificati solo nei test.

Secondo incremento (21-22/12), **completato e collaudato nell'app reale**: la pagina grande in iframe `srcdoc` con schede **Costellazione** e **Stato**; rotte JSON `GET /pagina/integra` (l'HTML della pagina) e `POST /pagina/domanda` (gli eventi della chat in una lista, la stessa logica di `/pagina/chiedi`); ponte della pagina verso `ctx.rest` (`window.__COSTELLAZIONE_TRASPORTO__`, che l'ADATTATORE prende prima dell'SDK della dashboard); vista per montaggio del modulo `lib/costellazione_core/pagina.py` (il gateway ricarica `dashboard/` ma non `lib/`); micro-costellazione di attesa accanto al conteggio. Attività residue della fase: ricerca Desktop provata con il mouse, palette e italiano nell'app reale, spia di stato nella barra di stato dell'applicazione (distinta da quella nella pagina), collaudo del selettore della cartella nell’app reale (implementato e testato con SDK simulato), scarico dei file in Desktop.

#### Compilazione incrementale: approvata e implementata il 22/12/2026

Prima collaudare Rapida e Intelligente nell’app su archivi di prova. Poi confrontare le fonti con l’ultima importazione, distinguere i file nuovi, modificati e invariati e mostrare l’impatto prima della conferma. Recuperare gli articoli pertinenti per rilevare legami e divergenze con le nuove fonti. Proteggere le modifiche manuali: mostrare i conflitti, senza sovrascrivere o eliminare note in automatico.

Criterio di accettazione: aggiungendo tre fonti a un archivio di 500, elaborare le tre nuove e aggiornare solo gli articoli interessati. Una seconda esecuzione senza modifiche non deve produrre duplicati né chiamate al modello.

Stato (22/12, pomeriggio): implementata nel nucleo, nelle rotte e in Desktop e provata in automatico (`tests/incrementale.py` 22/22, `tests/incrementale_api.py` 13/13): una fonte nuova fra 125 invariate viene elaborata da sola; una seconda esecuzione senza modifiche non scrive e non chiama il modello. Prova di scala del 23/12: 500 schede preesistenti identiche dopo tre aggiunte, 503 fonti invariate alla seconda passata, nessun duplicato né compilazione (`tests/incrementale.py`, 24/24). Con il modello reale (GLM-5.4) il tema nuovo ha collegato due fonti all'articolo già presente segnalando l'orario in conflitto. Collaudata da Ros nell'app reale il 22/12 (creazione intelligente e aggiornamento con una fonte nuova e una modificata) e pubblicata nel commit `a51aabf`. L'indice di ricerca dopo un aggiornamento è sviluppato il 22/12 sera (paragrafo seguente).

#### Indice di ricerca dopo un aggiornamento: sviluppato il 22 dicembre 2026, sera

Dopo un aggiornamento il rapporto offre, su conferma esplicita, **Aggiorna l'indice di ricerca** per un archivio già aggiunto a QMD (solo `qmd update`, mai i vettori, lavoro in background con esito riportato) oppure **Aggiungi a QMD e apri** per un archivio mai attivato. L'archivio ricorda la propria raccolta nel suo stato; l'attivazione scrive in ordine e si annulla a ritroso se un passo fallisce. Revisione indipendente in due passaggi, prova sul gateway reale con QMD isolato, collaudo nell'app reale il 22/12 notte e pubblicazione (`7de990e`).

Decisione del 23 dicembre: la ricerca lascia indicizzato anche `output/` (documenti prodotti); la regola è aggiornare l'indice quando vi si scrive. Non è una funzione del prodotto: motivo e alternative in `STATO.md`.

### Fase 4: pubblicazione (2-3 giorni)

- README (italiano e inglese), guida rapida, screenshots, `CHANGELOG`;
- scheda del catalogo completa: `image` (2:1) e `screenshots` (fino a 6) come immagini su GitHub, per esempio
  `https://raw.githubusercontent.com/rosariomoscato/costellazione/<sha>/docs/costellazione.png`;
- `hermes plugins validate`, versione `0.1.0`, release su GitHub;
- richiesta di ammissione al catalogo (PR al repository `hermes-agent`, regole 13 e 17);
- sito minimo su `costellazione.ai` (una pagina);
- spia globale: leggere lo stato reale dell'indice al primo avvio (oggi grigia dopo un riavvio finché non c'è un'indicizzazione riuscita);
- pagina statica esportata e servizio web facoltativo (gemello di `serve_static.py`, da pubblicare con Tailscale): in `STATO.md`;
- criterio: installazione documentata ripetuta da zero su un'altra macchina.

### Fase 5: i verticali a pagamento (dopo il lancio, durata da stimare)

**Costellazione Legal**: caricamento di PDF e Word, OCR per le scansioni, citazioni con pagina e comma, archivi separati per cliente o fascicolo, tutto in locale.
**Costellazione Fisco** (commercialisti): lo stesso motore, modelli e linguaggio della professione.
Prezzi e licenza commerciale: da definire con Ros dopo la prova del Legal.

Tempo complessivo per il lancio (fasi 0-4): **11-15 giorni di lavoro**, due o tre settimane a giorni alterni.

## 4. Chi fa cosa

| Ros | Luna |
|---|---|
| compra i due domini | tutto il lavoro tecnico e la documentazione |
| decide se incaricare il consulente per il marchio | relazione a fine fase, con demo e checklist |
| prova ogni fase dal vivo e dà il via alla successiva | aggiorna `STATO.md` a ogni sessione |
| più avanti: documenti professionali campione (anonimizzati) per il verticale | stima tempi e costi prima di ogni fase |

## 5. Regole di lavoro

1. Il second brain di Ros non si tocca: il plugin nasce accanto.
2. Una fase alla volta, con demo e checklist prima di passare alla successiva.
3. Niente chiavi nei file del repository, mai.
4. Ogni sessione di lavoro finisce con l'aggiornamento di `STATO.md`.
5. Se una fase rivela un ostacolo, ci si ferma e si decide insieme: niente cambi di rotta silenziosi.

## 6. Rischi

| Rischio | Probabilità | Mitigazione |
|---|---|---|
| Il plugin non può usare il modello di Hermes | media | lo spike lo misura al giorno zero; ripiego: chiave propria inserita dall'utente |
| La pagina della costellazione va riscritta per la dashboard | media | ripiego: scheda con la pagina servita dal backend del plugin |
| QMD richiede Node e il suo installare è fragile | media | ripiego: motore di embedding interno, più semplice ma meno potente |
| Tempo sottratto ad altri lavori | alta | fasi brevi, punti di sosta, sessioni di mezza giornata |
| Marchio: opposizione o rifiuto | bassa | ricerca del consulente prima del deposito |
| Qualcuno rivende il nucleo gratis | certa | è il modello: il valore sta nei verticali, nel supporto e nel marchio |

## 7. Costi

| Voce | Importo | Quando |
|---|---|---|
| Domini | poche decine di euro l'anno | subito |
| Marchio UE, due classi | 900 € di tasse, più 300-500 € del consulente | dopo la ricerca |
| Modelli per i test | 0 (credito gratuito del gateway) | sempre |
| Infrastruttura | 0 | sempre |