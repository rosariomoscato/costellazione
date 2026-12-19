# Costellazione: registro dello stato

> Cosa è stato fatto, cosa resta. Si aggiorna a fine di ogni sessione di lavoro.
> Piano di riferimento: `PIANO.md`. Ultimo aggiornamento: 19 dicembre 2026.

## Fase corrente

**Giorno zero in corso** (iniziato il 19/12/2026 dopo il via di Ros).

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

## Decisioni prese

Vedi la tabella 1 di `PIANO.md`. In breve: **Costellazione**, Apache 2.0, open core, verticali Legale e Commercialista, codice su `rosariomoscato/costellazione`.

## Da fare

### Subito

- [ ] Ros: comprare `costellazione.ai` e `costellazione.legal`
- [ ] Ros: decidere se incaricare il consulente per il marchio
- [ ] Ros: dare il via al giorno zero

### Giorno zero

- [ ] 0.1 repository con licenza e README
- [ ] 0.2 plugin vuoto con scheda, strumento e backend
- [ ] 0.3 incognita A: modello di Hermes per la chat
- [ ] 0.4 incognita B: costellazione nella scheda dashboard
- [ ] 0.5 incognita C: QMD come dipendenza
- [ ] 0.6 relazione dello spike e decisione go

### Dopo

- [ ] Fase 1: nucleo
- [ ] Fase 2: plugin
- [ ] Fase 3: app Desktop
- [ ] Fase 4: pubblicazione
- [ ] Fase 5: verticali (dopo il lancio)

## In attesa di Ros

- Via al giorno zero.
- Esito dei domini.

## Note

- Registro italiano dei marchi (UIBM) non verificato in automatico: lo fa il consulente.
- Il DNS del router di casa risponde in timeout: per i controlli usare 8.8.8.8. Ros vuole occuparsene più avanti.
