# Costellazione: registro dello stato

> Cosa è stato fatto, cosa resta. Si aggiorna a fine di ogni sessione di lavoro.
> Piano di riferimento: `PIANO.md`. Ultimo aggiornamento: 19 dicembre 2026.

## Fase corrente

**Giorno zero: scheletro del plugin scritto e validato. Restano le prove dal vivo delle incognite A e B (da fare con Ros davanti al PC) e una decisione sull'incognita C.**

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

## Decisioni prese

Vedi la tabella 1 di `PIANO.md`. In breve: **Costellazione**, Apache 2.0, open core, verticali Legale e Commercialista, codice su `rosariomoscato/costellazione`.

## Da fare

### Subito

- [x] Ros: dare il via al giorno zero (19/12)
- [ ] Ros: comprare `costellazione.ai` e `costellazione.legal`
- [ ] Ros: decidere se incaricare il consulente per il marchio

### Prossima sessione: prove dal vivo del giorno zero

- [ ] attivare il plugin nel profilo di Ros (o in un profilo di prova) e aprire la scheda "Costellazione"
- [ ] 0.3 dal vivo: `/chiedi` risponde con il modello di Hermes, senza chiavi; misurare il tempo
- [ ] 0.4 dal vivo: la pagina servita dal backend compare nella scheda (autenticazione della dashboard nelle due modalità)
- [ ] decidere l'incognita C: QMD con Node 22 installato dall'utente, oppure motore di embedding in puro Python (nessun Node) per il prodotto
- [ ] 0.6 relazione finale del giorno zero e via alla Fase 1

### Fasi successive

- [ ] Fase 1: nucleo
- [ ] Fase 2: plugin
- [ ] Fase 3: app Desktop
- [ ] Fase 4: pubblicazione
- [ ] Fase 5: verticali (dopo il lancio)

## In attesa di Ros

- **Scheda non visibile nella dashboard** (aggiornato alle 13:50). Accertato con una sessione vera su una dashboard isolata (porta 9120, link a uso unico catturato con `winpty` in pseudo-terminale, scambiato con `POST /webapp/window-session`):
  l'API `/api/dashboard/plugins` **consegna il plugin per primo** (scheda `/costellazione` dopo `skills`); il backend risponde (`/stato` ok). Quindi il server è a posto: la scheda che non si vede è un fatto dell'**interfaccia nel browser di Ros** (ipotesi: voce finita nel menu di overflow della barra laterale, oppure stato vecchio dell'interfaccia). Da provare con Ros: barra laterale, menu "…", hard reload (Ctrl+F5).
- **Incognita A, dal vivo**: nel tuo Hermes `plugins.isolation` e' `host`: le API del plugin girano in un processo separato dove il file API viene importato **da solo, senza `ctx`** (`plugin_host_child._import_asgi_app`). Misurato: `/chiedi` rispondeva "contesto dell'host non disponibile". **Correzione scritta** in `dashboard/plugin_api.py` (non ancora committata ne' installata): se `ctx` manca, chiama direttamente `agent.auxiliary_client.call_llm`, cioe' che `ctx.llm.complete` usa sotto il cofano. Da collaudare.
- **Blocco del 13:50**: il comando "copia il backend nel plugin installato + validate + commit + push" ha chiesto approvazione ed e' rimasto senza risposta (Ros fuori casa). Da rieseguire al suo ritorno, in forma semplice e separata (niente `--force-with-lease`).
- Script di prova pronti: `cache\scratch\prova_dashboard.sh` (avvio con winpty), `scambia_e_prova.sh` (scambio del biglietto e chiamate).
- Esito dei domini.
- La decisione sull'incognita C (vedi sotto).

## Nota tecnica utile

- Il Python con cui girano gateway e dashboard: `installs\55d3096cc2b8663d\environments\48282f5529ef4fb6aa370651d0e4a282\venv\Scripts\python.exe` (ha fastapi, ruamel). Le sonde: `cache\scratch\sonda_schede.py`, `sonda_schede2.py`.

## Incognita C: la decisione da prendere

| Strada | Vantaggi | Costi |
|---|---|---|
| **QMD** (come oggi), con Node 22 installato dall'utente | stesso motore provato sul second brain di Ros, ricerca ibrida e reranking già misurati | chiedere a chi installa di mettere Node 22 (su Debian e Ubuntu `apt` ne dà uno più vecchio); un passo in più e una fonte di guasti |
| **Motore di embedding in puro Python** (per esempio `fastembed`, modelli ONNX scaricati al primo avvio) | nessun Node: installazione in un comando solo; adatto al catalogo | da scrivere: indicizzazione, ricerca ibrida e reranking vanno ricostruiti; qualità da misurare contro QMD |

Proposta: misurare nella prima metà della Fase 1 con le 13 domande già usate, e decidere con i numeri.

## Note

- Registro italiano dei marchi (UIBM) non verificato in automatico: lo fa il consulente.
- Il DNS del router di casa risponde in timeout: per i controlli usare 8.8.8.8. Ros vuole occuparsene più avanti.
