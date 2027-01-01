// Costellazione — metà desktop per Hermes Desktop (Fase 3: primo e secondo incremento).
//
// Un plugin disco è un file ESM che l'app carica **non compilato** e che esporta un
// `HermesPlugin` (guida: developer-guide/desktop-plugin-sdk.md). Niente JSX: l'albero si
// scrive con `jsx()` e `jsxs()`; e solo tre specificatori si risolvono: `@hermes/plugin-sdk`,
// `react` e `react/jsx-runtime`. Installato in `$HERMES_HOME/desktop-plugins/costellazione/`
// (o come `desktop/plugin.js` nel pacchetto del plugin), con la cartella chiamata come `id`.
//
// Che cosa c'è:
// - un comando nella palette (⌘K) e una voce nella barra laterale che aprono `/costellazione`
//   (lo stesso percorso della scheda nella dashboard web: dashboard/manifest.json);
// - la pagina `/costellazione`, con due tab in testa:
//   - **Costellazione** (predefinita): la pagina grande del second brain — la stessa che la scheda web
//     incorpora — letta UNA volta per attivazione da `GET /api/plugins/costellazione/pagina/integra` con
//     `ctx.rest` e montata in un iframe `srcdoc` (stessa origine, sandbox). Le chiamate della pagina
//     passano dal bridge `window.__COSTELLAZIONE_TRASPORTO__` che l'ADATTATORE della pagina cerca in
//     `window.parent`: ogni chiamata diventa un `ctx.rest` (l'app autentica, niente token né segreti qui,
//     niente rete diretta). In Desktop `ctx.rest` bufferizza e non legge un flusso a pezzi: la chat arriva
//     tutta insieme da `/pagina/domanda` e il bridge la ricornifica in un UNICO blocco SSE con un
//     `body.getReader()` che la consegna in una lettura sola, come farebbe il flusso vero;
//   - **Stato**: lo stato reale del Second Brain letto da `ctx.rest('/stato')`, aggiornamento su richiesta;
// - errori in pagina (trasporto assente, backend che rifiuta, `ok: false`, risposta fuori formato) con
//   "Riprova"; testi in italiano e inglese con `ctx.i18n.register` (chiavi come percorso a punti);
// - pulizia: lo stato vive in atomi del plugin e si azzera in `ctx.onDispose`, che toglie anche il bridge;
//   una lettura tardiva (dopo il dispose, o superata da una più recente) non si applica; solo il comando della
//   palette si registra di nuovo al cambio di lingua.
//
// La spia globale apre la tab Stato anche quando la pagina è già montata.
// ctx.rest accetta solo JSON: le fonti arrivano dal backend del plugin in base64.

import {
  Button, ErrorState, ListRow, PALETTE_AREA, ROUTES_AREA, SIDEBAR_NAV_AREA, STATUSBAR_AREAS, StatusDot,
  atom, host, openExternalLink, useValue
} from '@hermes/plugin-sdk'
import { useEffect, useMemo } from 'react'
import { jsx, jsxs } from 'react/jsx-runtime'

const ID = 'costellazione'
const PERCORSO = '/costellazione'
const NAMESPACE = '/api/plugins/costellazione'   // ciò che ctx.rest antepone ai percorsi relativi
const ROTTA_STATO = '/stato'
const ROTTA_PAGINA = '/pagina/integra'
const ROTTA_DOMANDA = '/pagina/domanda'
const TIMEOUT_LETTURA_MS = 15000                 // lo stato: leggero
const TIMEOUT_PAGINA_MS = 60000                   // la pagina grande si costruisce al primo colpo (una ricerca per nota)
const TIMEOUT_DOMANDA_MS = 180000                 // la chat: recupero più la scrittura del modello
const TIMEOUT_BRIDGE_MS = 60000                   // le altre chiamate della pagina (stato, riscaldamento, ricerca, preferenze)
const SANDBOX_PAGINA = 'allow-scripts allow-same-origin allow-forms allow-popups'
const BRIDGE = '__COSTELLAZIONE_TRASPORTO__'     // il nome che l'ADATTATORE della pagina cerca in window.parent
const PAROLE_CHIAVE = ['costellazione', 'constellation', 'second brain', 'stato', 'state', 'status', 'note', 'notes']
const TAB_COSTELLAZIONE = 'costellazione'
const TAB_STATO = 'stato'

const TESTI = {
  it: {
    lingua: 'it', selettore: 'Lingua di Costellazione',
    bridge: { chiamata: 'chiamata non prevista',
      trasporto: 'ctx.rest non è disponibile in questa versione di Hermes Desktop', errore: 'errore sconosciuto' },
    spia: { good: 'Pronta', warn: 'Indice da aggiornare, in corso o vettori mancanti', bad: 'Errore', muted: 'Non configurata o stato ignoto' },
    nav: { etichetta: 'Costellazione' },
    scelta: { demo: 'Prova con i dati dimostrativi', benvenuto: 'Benvenuto in Costellazione. Prova la mappa con una copia locale delle note di astronomia oppure scegli la tua cartella Markdown. Non serve QMD.',
      raccolta: 'Raccolta QMD', salvaNome: 'Salva raccolta', soloNome: 'Usa il nome di una raccolta esistente. Non crea né aggiorna l’indice.', salvata: 'Raccolta salvata.', nonSalvata: 'Raccolta non salvata',
      apri: 'Apri un Second Brain esistente', nuovo: 'Crea un nuovo Second Brain',
      guida: 'Apri la cartella che contiene raw/ e wiki/, non una delle due. Va bene anche una raccolta Markdown.',
      importazione: 'Per creare, scegli le fonti (MD, TXT, DOCX; PDF con pdftotext o pypdf). Solo agente locale. Gli originali restano intatti.',
      destinazione: 'Scegli destinazione', crea: 'Crea archivio', attiva: 'Aggiungi a QMD e apri',
      dove: 'Scegli una cartella separata. Al suo interno verrà creata la sottocartella Second Brain.',
      riepilogo: 'Documenti da copiare', esclusi: 'Esclusi', chiudi: 'Non ora',
      rapida: 'Rapida', intelligente: 'Intelligente', invia: 'Invia a Hermes e crea',
      consenso: 'Sintesi, concetti e confronto. Tutto il testo estratto verrà inviato al modello Hermes e, se necessario, ai provider di fallback. Non inviare materiale riservato. Una richiesta logica, possibili tentativi aggiuntivi.',
      volume: 'Caratteri', stima: 'Token stimati in ingresso / massimo in uscita',
      costo: 'Stima sul modello principale, senza fallback', incluso: 'incluso nel piano', ignoto: 'costo non disponibile',
      limite: 'Intelligente: fino a 6 documenti e 24.000 caratteri in totale.', temi: 'Temi trasversali',
      conferma: 'Una scheda per documento, con collegamenti per parole comuni. Nessun invio a modelli AI. L’archivio attivo non cambia.',
      creato: 'Archivio creato. Puoi fermarti qui. Se prosegui, QMD aggiunge una collezione locale e Costellazione cambia archivio anche nella dashboard. Solo indice testuale, senza vettori.',
      attivato: 'Archivio aperto. Per la ricerca semantica completa gli embedding nella dashboard.',
      aggiorna: 'Aggiorna archivio', inviaAggiorna: 'Invia a Hermes e aggiorna',
      riepilogoAggiorna: 'Aggiornamento di un archivio esistente', nuove: 'nuove', modificate: 'modificate',
      daRivedere: 'di cui da rivedere a mano', invariate: 'invariate', scomparse: 'scomparse (schede conservate)',
      nessuna: 'Nessuna novità: tutte le fonti sono già nell’archivio.',
      confermaAggiorna: 'Vengono aggiunte le schede delle fonti nuove e riscritte quelle cambiate, salvo quelle modificate a mano. Nulla viene cancellato. L’indice di ricerca si aggiorna dopo, solo su tua conferma.',
      aggiornato: 'Archivio aggiornato. Per rendere cercabili le schede nuove o cambiate, aggiorna l’indice di ricerca: QMD rilegge tutte le raccolte registrate, senza calcolare i vettori.',
      aggiornatoDaAttivare: 'Archivio aggiornato. Per rendere cercabili le schede, aggiungi questo archivio a QMD: Costellazione cambierà archivio anche nella dashboard. Solo indice testuale, senza vettori.',
      aggiornatoIndiceIgnoto: 'Archivio aggiornato. Per rendere cercabili le schede nuove o cambiate, aggiorna l’indice QMD dalla dashboard.',
      aggiornaIndice: 'Aggiorna l’indice di ricerca', indiceInCorso: 'Aggiorno l’indice di ricerca…',
      indiceAggiornato: (secondi, vettori) => `Indice di ricerca aggiornato in ${secondi} s.` + (vettori ? ' Alcune schede non hanno vettori: per la ricerca semantica completa calcolali dalla dashboard.' : ''),
      indiceErrore: 'Indice di ricerca non aggiornato', indiceTimeout: 'sta impiegando troppo: verifica dalla dashboard.',
      indiceRicaricato: 'il servizio è stato ricaricato durante il lavoro: verifica dalla dashboard.',
      aggiornatoIndiceFatto: 'Archivio aggiornato e indice di ricerca aggiornato: le schede nuove sono cercabili.',
      attesa: 'Operazione in corso…', salva: 'Salva cartella', annulla: 'Annulla',
      avviso: 'Conferma solo per un agente su questo dispositivo. La cartella cambia anche nella dashboard. L’indice QMD non cambia: verifica la collezione prima di cercare.',
      errore: 'Cartella non salvata', fatto: 'Cartella salvata. Verifica la raccolta QMD in Stato.' },
    palette: { apri: 'Costellazione: apri la pagina' },
    pagina: {
      titolo: 'Costellazione',
      sottotitolo: 'La costellazione delle tue note e lo stato del Second Brain, dal backend del plugin.',
      tabs: { costellazione: 'Costellazione', stato: 'Stato' },
      carico: 'Leggo lo stato…',
      aggiorna: 'Aggiorna',
      riprova: 'Riprova',
      aggiornato: ora => `Aggiornato alle ${ora}`,
      scarica: 'Scarica il file',
      errore: {
        file: 'File non disponibile. Riprova o usa la dashboard web.',
        dimensione: 'Oltre 4 MiB: usa la dashboard web per scaricare il file.',
        titolo: 'Non riesco a leggere lo stato',
        trasporto: 'Questa versione di Hermes Desktop non espone ctx.rest ai plugin: aggiorna l\'app per leggere lo stato qui.',
        backend: 'Il backend del plugin ha segnalato un errore',
        nonValida: 'Il backend ha risposto in un formato non previsto.',
        generico: 'Il backend del plugin non ha risposto'
      }
    },
    mappa: {
      carico: 'Preparo la costellazione…',
      ricarica: 'Ricarica',
      linguaInSospeso: 'Ricarica per applicare la nuova lingua alla mappa. Perderai la chat corrente.',
      cornice: 'La costellazione delle tue note',
      nonDisponibile: 'Il backend non ha restituito la pagina.',
      gruppoPagina: 'Pagina',
      apriBrowser: 'Apri nel browser',
      copiaIndirizzo: 'Copia indirizzo',
      indirizzoCopiato: 'Indirizzo copiato',
      copiaErrore: 'Indirizzo non copiato',
      aperturaErrore: 'Non sono riuscito ad aprire il browser: usa Copia indirizzo',
      esportaPagina: 'Esporta pagina',
      esportaFatto: (percorso, kb) => `Pagina aggiornata: ${percorso} (${kb} KB)`,
      esportaErrore: 'Pagina non esportata',
      errore: { titolo: 'Non riesco a preparare la costellazione' }
    },
    riga: {
      versione: 'Versione',
      fase: fase => `API fase ${fase}`,
      host: 'Contesto dell\'host',
      hostSi: 'presente: il backend riceve il contesto di Hermes',
      hostNo: 'assente: il backend gira senza il contesto di Hermes',
      cartella: 'Cartella delle note',
      configurazione: 'Configurazione',
      sorgente: { file: 'dal file', ambiente: 'dall\'ambiente', predefiniti: 'predefiniti' },
      avvisi: 'Avvisi della configurazione',
      nessunAvviso: 'nessuno',
      qmd: 'Motore di ricerca (QMD)',
      chat: 'Chat',
      chatValore: (passaggi, token) => `${passaggi} passaggi · ${token} token al massimo`,
      assente: 'non impostato'
    }
  },
  en: {
    lingua: 'en', selettore: 'Costellazione language',
    bridge: { chiamata: 'unexpected request',
      trasporto: 'ctx.rest is unavailable in this version of Hermes Desktop', errore: 'unknown error' },
    spia: { good: 'Ready', warn: 'Index pending, updating or missing vectors', bad: 'Error', muted: 'Not configured or unknown status' },
    nav: { etichetta: 'Costellazione' },
    scelta: { demo: 'Try with sample data', benvenuto: 'Welcome to Costellazione. Explore the map with a local copy of the astronomy notes or choose your Markdown folder. No QMD required.',
      raccolta: 'QMD collection', salvaNome: 'Save collection', soloNome: 'Use an existing collection name. This does not create or update the index.', salvata: 'Collection saved.', nonSalvata: 'Collection not saved',
      apri: 'Open an existing Second Brain', nuovo: 'Create a new Second Brain',
      guida: 'Open the folder containing raw/ and wiki/, not either subfolder. A Markdown collection also works.',
      importazione: 'To create, select sources (MD, TXT, DOCX; PDF with pdftotext or pypdf). Local agent only. Originals stay intact.',
      destinazione: 'Choose destination', crea: 'Create archive', attiva: 'Add to QMD and open',
      dove: 'Pick a separate folder. A new Second Brain subfolder will be created inside it.',
      riepilogo: 'Documents to copy', esclusi: 'Skipped', chiudi: 'Not now',
      rapida: 'Quick', intelligente: 'Intelligent', invia: 'Send to Hermes and create',
      consenso: 'Summaries, concepts and comparisons. All extracted text will be sent to the Hermes model and, if needed, fallback providers. Do not send sensitive material. One logical request, possible retries.',
      volume: 'Characters', stima: 'Estimated input / maximum output tokens',
      costo: 'Primary model estimate, excluding fallback', incluso: 'included in plan', ignoto: 'cost unavailable',
      limite: 'Intelligent: up to 6 documents and 24,000 characters in total.', temi: 'Cross-document topics',
      conferma: 'One note per document, linked by common words. No AI calls. The active archive stays unchanged.',
      creato: 'Archive created. You can stop here. Continuing adds a local QMD collection and switches the dashboard too. Text index only, no embeddings.',
      attivato: 'Archive opened. For semantic search, finish embedding in the dashboard.',
      aggiorna: 'Update archive', inviaAggiorna: 'Send to Hermes and update',
      riepilogoAggiorna: 'Update of an existing archive', nuove: 'new', modificate: 'changed',
      daRivedere: 'of which edited by hand', invariate: 'unchanged', scomparse: 'missing (cards kept)',
      nessuna: 'Nothing new: every source is already in the archive.',
      confermaAggiorna: 'Cards are added for new sources and rewritten for changed ones, except those edited by hand. Nothing is deleted. The search index is updated afterwards, only on your confirmation.',
      aggiornato: 'Archive updated. To make new or changed cards searchable, update the search index: QMD re-indexes every registered collection, without computing vectors.',
      aggiornatoDaAttivare: 'Archive updated. To make the cards searchable, add this archive to QMD: Costellazione will switch the dashboard too. Text index only, no embeddings.',
      aggiornatoIndiceIgnoto: 'Archive updated. To make new or changed cards searchable, refresh the QMD index from the dashboard.',
      aggiornaIndice: 'Update search index', indiceInCorso: 'Updating the search index…',
      indiceAggiornato: (secondi, vettori) => `Search index updated in ${secondi} s.` + (vettori ? ' Some cards have no vectors: compute them from the dashboard for full semantic search.' : ''),
      indiceErrore: 'Search index not updated', indiceTimeout: 'is taking too long: check it from the dashboard.',
      indiceRicaricato: 'the service was reloaded during the work: check it from the dashboard.',
      aggiornatoIndiceFatto: 'Archive updated and search index updated: the new cards are searchable.',
      attesa: 'Working…', salva: 'Save folder', annulla: 'Cancel',
      avviso: 'Confirm only for an agent on this device. This also changes the dashboard folder. The QMD index is unchanged: check the collection before searching.',
      errore: 'Folder not saved', fatto: 'Folder saved. Check the QMD collection in Status.' },
    palette: { apri: 'Costellazione: open the page' },
    pagina: {
      titolo: 'Costellazione',
      sottotitolo: 'The constellation of your notes and the Second Brain status, from the plugin backend.',
      tabs: { costellazione: 'Costellazione', stato: 'Status' },
      carico: 'Reading the status…',
      aggiorna: 'Refresh',
      riprova: 'Retry',
      aggiornato: ora => `Updated at ${ora}`,
      scarica: 'Download file',
      errore: {
        file: 'File unavailable. Retry or use the web dashboard.',
        dimensione: 'Over 4 MiB: use the web dashboard to download this file.',
        titolo: 'Cannot read the status',
        trasporto: 'This version of Hermes Desktop does not expose ctx.rest to plugins: update the app to read the status here.',
        backend: 'The plugin backend reported an error',
        nonValida: 'The backend answered in an unexpected format.',
        generico: 'The plugin backend did not answer'
      }
    },
    mappa: {
      carico: 'Preparing the constellation…',
      ricarica: 'Reload',
      linguaInSospeso: 'Reload to apply the new language to the map. You will lose your chat history.',
      cornice: 'The constellation of your notes',
      nonDisponibile: 'The backend did not return the page.',
      gruppoPagina: 'Page',
      apriBrowser: 'Open in browser',
      copiaIndirizzo: 'Copy address',
      indirizzoCopiato: 'Address copied',
      copiaErrore: 'Address not copied',
      aperturaErrore: 'Could not open the browser: use Copy address',
      esportaPagina: 'Export page',
      esportaFatto: (percorso, kb) => `Page updated: ${percorso} (${kb} KB)`,
      esportaErrore: 'Page not exported',
      errore: { titolo: 'Cannot prepare the constellation' }
    },
    riga: {
      versione: 'Version',
      fase: fase => `API phase ${fase}`,
      host: 'Host context',
      hostSi: 'present: the backend receives the Hermes context',
      hostNo: 'absent: the backend runs without the Hermes context',
      cartella: 'Notes folder',
      configurazione: 'Configuration',
      sorgente: { file: 'from file', ambiente: 'from the environment', predefiniti: 'defaults' },
      avvisi: 'Configuration warnings',
      nessunAvviso: 'none',
      qmd: 'Search engine (QMD)',
      chat: 'Chat',
      chatValore: (passages, tokens) => `${passages} passages · ${tokens} tokens at most`,
      assente: 'not set'
    }
  }
}

// Lo stato delle due viste: del plugin, non dei componenti. `vuota` -> `carico` -> `pronta` | `errore`.
const INIZIALE = () => ({ stato: 'vuota', dati: null, errore: null, quando: 0 })
const INIZIALE_MAPPA = () => ({ stato: 'vuota', html: null, errore: null })
const INIZIALE_ESPORTA = () => ({ inCorso: false, esito: null, copiato: false })
const $vista = atom(INIZIALE())      // la tab Stato
const $mappa = atom(INIZIALE_MAPPA())  // la tab Costellazione
const $esporta = atom(INIZIALE_ESPORTA())  // esito di Esporta pagina / Copia indirizzo
const $tab = atom(TAB_COSTELLAZIONE)
let lettura = 0          // numero della lettura dello stato più recente: una risposta più vecchia non si applica
let letturaPagina = 0    // idem per la pagina grande
let letturaIndice = 0    // il controllo periodico dello stato dell'indice: una risposta più vecchia non si applica
let timerIndice = null

// Solo il plugin: Auto delega al catalogo SDK, che ripiega su en.
const $preferenza = atom('auto')
const $lingua = atom('en')
const normalizzaLingua = v => v === 'it' || v === 'en' ? v : 'auto'
function traduci(lingua, chiave, ...args) {
  const valore = chiave.split('.').reduce((n, k) => n?.[k], TESTI[lingua])
  return typeof valore === 'function' ? valore(...args) : valore ?? chiave
}
const traduttore = () => (chiave, ...args) => traduci($lingua.get(), chiave, ...args)
function useTraduttore() {
  const lingua = useValue($lingua)
  return (chiave, ...args) => traduci(lingua, chiave, ...args)
}

// Il motivo di un fallimento: l'errore del trasporto (`.message`) o quello del backend (`errore`), corto.
function motivo(e) {
  const testo = typeof e === 'string' ? e
    : e && typeof e === 'object' && typeof e.errore === 'string' ? e.errore
      : e && typeof e === 'object' && typeof e.message === 'string' ? e.message : ''
  return testo.trim().slice(0, 300)
}

// La risposta di /stato diventa lo stato della pagina. Tre modi di fallire, tutti visibili:
// il backend dice `ok: false` (la convenzione delle altre rotte), oppure non è un oggetto.
function valuta(risposta) {
  const errore = testo => ({ stato: 'errore', dati: null, errore: testo, quando: Date.now() })
  if (!risposta || typeof risposta !== 'object' || Array.isArray(risposta)) return errore({ chiave: 'pagina.errore.nonValida' })
  if (risposta.ok !== true) {
    const perche = motivo(risposta)
    return errore({ chiave: 'pagina.errore.backend', dettaglio: perche })
  }
  return { stato: 'pronta', dati: risposta, errore: null, quando: Date.now() }
}

// Legge lo stato con la porta dell'SDK. Chi la chiama non aspetta nulla: il risultato arriva
// nell'atomo, e solo se questa è ancora la lettura più recente (dopo il dispose, o dopo una
// lettura più recente, una risposta tardiva si scarta).
async function leggiStato(ctx) {
  const nr = ++lettura
  const fallisci = testo => { if (nr === lettura) $vista.set({ stato: 'errore', dati: null, errore: testo, quando: Date.now() }) }
  if (typeof ctx.rest !== 'function') return fallisci({ chiave: 'pagina.errore.trasporto' })
  $vista.set({ ...$vista.get(), stato: 'carico', errore: null })   // i dati precedenti restano finché arrivano i nuovi
  try {
    const risposta = await ctx.rest(ROTTA_STATO, { timeoutMs: TIMEOUT_LETTURA_MS })
    if (nr === lettura) $vista.set(valuta(risposta))
  } catch (e) {
    fallisci({ chiave: 'pagina.errore.generico', dettaglio: motivo(e) })
  }
}

// L'indirizzo della pagina statica da aprire: solo http/https con un nome di macchina (come il backend: niente
// javascript:, data:, spazi o punteggiatura da attributo HTML). Vera validazione con new URL, non un prefisso.
function urlPagina(valore) {
  if (typeof valore !== 'string') return null
  const testo = valore.trim()
  if (!testo || testo.length > 2048 || /[\s<>"`\\'{}]/.test(testo)) return null
  try {
    const u = new URL(testo)
    return (u.protocol === 'http:' || u.protocol === 'https:') && u.hostname ? testo : null
  } catch {
    return null
  }
}

// La pagina grande: una lettura per attivazione (o su "Ricarica" / "Riprova"); l'HTML resta nell'atomo
// finché il plugin vive, così cambiare tab non ricostruisce la costellazione.
async function leggiPagina(ctx) {
  const nr = ++letturaPagina
  const fallisci = errore => { if (nr === letturaPagina) $mappa.set({ stato: 'errore', html: null, errore }) }
  if (typeof ctx.rest !== 'function') return fallisci({ chiave: 'pagina.errore.trasporto' })
  $mappa.set({ ...$mappa.get(), stato: 'carico', errore: null })
  try {
    const risposta = await ctx.rest(ROTTA_PAGINA, { timeoutMs: TIMEOUT_PAGINA_MS })
    if (nr !== letturaPagina) return
    if (!risposta || typeof risposta !== 'object' || Array.isArray(risposta)) return fallisci({ chiave: 'pagina.errore.nonValida' })
    if (risposta.ok !== true) {
      const perche = motivo(risposta)
      return fallisci({ chiave: 'pagina.errore.backend', dettaglio: perche })
    }
    if (risposta.primo_avvio === true) {
      $mappa.set(INIZIALE_MAPPA())
      $tab.set(TAB_STATO)
      return
    }
    if (typeof risposta.html !== 'string' || !risposta.html) return fallisci({ chiave: 'mappa.nonDisponibile' })
    const paginaUrl = urlPagina(risposta.pagina_url)
    $mappa.set({ stato: 'pronta', html: risposta.html, lingua: $lingua.get(), paginaUrl, errore: null })
  } catch (e) {
    fallisci({ chiave: 'pagina.errore.generico', dettaglio: motivo(e) })
  }
}

const MAX_FILE_DESKTOP = 4 * 1024 * 1024
const TIPI_FILE = { pdf: 'application/pdf', png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg', gif: 'image/gif', webp: 'image/webp' }

async function leggiFile(ctx, url, metodo, fallimento) {
  const t = traduttore()
  const errore = () => fallimento(400, t('pagina.errore.file'))
  const query = new URLSearchParams(url.slice(url.indexOf('?')))
  const nome = query.get('percorso')?.replaceAll('\\', '/')
  if (metodo !== 'GET' || query.size !== 1 || !nome || nome.startsWith('/') || nome.includes(':') || nome.split('/').includes('..')) return errore()
  try {
    const dati = await ctx.rest('/pagina/file-json', { method: 'POST', body: { percorso: nome }, timeoutMs: TIMEOUT_BRIDGE_MS })
    if (dati?.errore === 'dimensione') return fallimento(413, t('pagina.errore.dimensione'))
    if (dati?.ok !== true || !Number.isInteger(dati.dimensione) || dati.dimensione < 0 || dati.dimensione > MAX_FILE_DESKTOP ||
        typeof dati.base64 !== 'string' || dati.base64.length !== 4 * Math.ceil(dati.dimensione / 3)) return errore()
    const binario = atob(dati.base64)
    if (binario.length !== dati.dimensione) return errore()
    const bytes = new Uint8Array(binario.length)
    for (let i = 0; i < bytes.length; i++) bytes[i] = binario.charCodeAt(i)
    const hash = await crypto.subtle.digest('SHA-256', bytes)
    if (Array.from(new Uint8Array(hash), b => b.toString(16).padStart(2, '0')).join('') !== dati.sha256) return errore()
    const est = nome.split('.').pop().toLowerCase()
    const tipo = Object.hasOwn(TIPI_FILE, est) ? TIPI_FILE[est] : 'application/octet-stream'
    return new Response(bytes, { headers: { 'Content-Type': tipo } })
  } catch {
    return fallimento(500, t('pagina.errore.file'))
  }
}

// Il bridge della pagina grande: l'ADATTATORE (lib/costellazione_core/pagina.py) lo cerca in window.parent
// e lo usa al posto di fetch, con lo stesso contratto (url, {method, headers, body, signal} -> Response).
// Ogni chiamata diventa un ctx.rest: percorso relativo al namespace, corpo JSON sciolto, timeout per tipo.
// Risponde sempre (mai una rejection): se ctx.rest manca o lancia, una Response non ok con l'errore in json().
// In Desktop `ctx.rest` bufferizza: per la chat gli eventi arrivano tutti insieme da /pagina/domanda e qui
// si ricornificano in un unico blocco SSE, consegnato da body.getReader() in una lettura sola e poi done.
function creaBridge(ctx) {
  const t = traduttore()
  const risposta = (status, dati, testo) => {
    const corpo = testo ?? (dati === undefined ? '' : JSON.stringify(dati))
    return {
      ok: status >= 200 && status < 300,
      status,
      json: async () => dati ?? JSON.parse(corpo),
      text: async () => corpo,
      blob: async () => new Blob([corpo], { type: 'application/json' }),
      body: null
    }
  }
  const fallimento = (status, errore) => risposta(status, { ok: false, errore })
  const corniceSSE = eventi => eventi.map(e => {
    const { tipo, ...campi } = e && typeof e === 'object' ? e : {}
    return `event: ${tipo ?? 'messaggio'}\ndata: ${JSON.stringify(campi)}\n\n`
  }).join('')

  return async function authedFetch(url, opzioni) {
    const u = String(url)
    if (!u.startsWith(NAMESPACE)) return fallimento(404, `${t('bridge.chiamata')}: ${u}`)
    const percorso = u.slice(NAMESPACE.length).split('?')[0]
    const metodo = String((opzioni && opzioni.method) || 'GET').toUpperCase()
    if (percorso === '/pagina/file') return leggiFile(ctx, u, metodo, fallimento)
    let corpo = opzioni && opzioni.body
    if (typeof corpo === 'string') {
      try {
        corpo = JSON.parse(corpo)
      } catch {
        // non è JSON: passa tale quale, lo stesso farebbe la dashboard
      }
    }
    if (typeof ctx.rest !== 'function') return fallimento(500, t('bridge.trasporto'))
    const opzioniRest = { method: metodo }
    if (corpo !== undefined && corpo !== null) opzioniRest.body = corpo
    try {
      if (percorso === '/pagina/chiedi') {
        const dati = await ctx.rest(ROTTA_DOMANDA, { ...opzioniRest, body: { domanda: (corpo && corpo.domanda) || '' }, timeoutMs: TIMEOUT_DOMANDA_MS })
        // Come nel flusso vero, che non "fallisce" mai: un backend che dice ok:false diventa l'evento errore.
        const eventi = dati && dati.ok === false ? [{ tipo: 'errore', errore: dati.errore }] : (dati && Array.isArray(dati.eventi) ? dati.eventi : [])
        const testo = corniceSSE(eventi)
        const r = risposta(200, dati, testo)
        let consegnato = false
        r.body = {
          getReader: () => ({
            read: async () => (consegnato ? { value: undefined, done: true } : (consegnato = true, { value: new TextEncoder().encode(testo), done: false })),
            releaseLock: () => {},
            cancel: async () => {}
          })
        }
        return r
      }
      const dati = await ctx.rest(percorso, { ...opzioniRest, timeoutMs: TIMEOUT_BRIDGE_MS })
      return risposta(200, dati)   // lo stesso status della dashboard: l'esito sta nel payload (ok, errore)
    } catch (e) {
      return fallimento(500, motivo(e) || t('bridge.errore'))
    }
  }
}

const ora = quando => new Date(quando).toLocaleTimeString($lingua.get(), { hour: '2-digit', minute: '2-digit' })

// Le righe dello stato: solo i campi che la risposta porta davvero, letti senza fidarsi delle forme.
function righe(dati, t) {
  const grezza = dati.configurazione
  const cfg = grezza && typeof grezza === 'object' && !Array.isArray(grezza) ? grezza : {}
  const testo = v => (typeof v === 'string' || typeof v === 'number') && String(v) !== '' ? String(v) : null
  const sorgente = testo(cfg.sorgente)
  const sorgenti = { file: t('riga.sorgente.file'), ambiente: t('riga.sorgente.ambiente'), predefiniti: t('riga.sorgente.predefiniti') }
  const file = testo(cfg.file)
  const avvisi = Array.isArray(cfg.avvisi) ? cfg.avvisi.map(testo).filter(Boolean) : []
  const versione = testo(dati.versione)
  const fase = testo(dati.fase)
  const passaggi = testo(cfg.passaggi)
  const token = testo(cfg.max_token)

  const riga = (titolo, descrizione, sotto) =>
    descrizione || sotto ? jsx(ListRow, { title: titolo, description: descrizione ?? undefined, below: sotto }) : null
  const elencoAvvisi = avvisi.length
    ? jsx('ul', { className: 'mt-1 list-disc pl-4 text-(--ui-text-secondary)', children: avvisi.map(a => jsx('li', { key: a, children: a })) })
    : undefined

  return [
    versione ? riga(t('riga.versione'), fase ? `${versione} · ${t('riga.fase', fase)}` : versione) : null,
    typeof dati.modello_host === 'boolean'
      ? riga(t('riga.host'), dati.modello_host ? t('riga.hostSi') : t('riga.hostNo'))
      : null,
    riga(t('riga.cartella'), testo(cfg.cartella)),
    riga(t('riga.configurazione'),
      sorgente ? `${sorgenti[sorgente] ?? sorgente}${file ? ` · ${file}` : ''}` : file),
    riga(t('riga.avvisi'), avvisi.length ? undefined : t('riga.nessunAvviso'), elencoAvvisi),
    riga(t('riga.qmd'), testo(cfg.qmd_url) ?? t('riga.assente')),
    passaggi || token ? riga(t('riga.chat'), t('riga.chatValore', passaggi ?? '—', token ?? '—')) : null
  ].filter(Boolean)
}

// L'errore condiviso dalle due viste: stesso pannello, stesso "Riprova".
function pannelloErrore(titolo, { chiave, dettaglio }, t, leggi) {
  const descrizione = dettaglio ? `${t(chiave)} (${dettaglio})` : t(chiave)
  return jsx('div', {
    className: 'flex flex-1 items-center justify-center',
    children: jsx(ErrorState, {
      title: titolo,
      description: descrizione,
      children: jsx(Button, { variant: 'outline', size: 'sm', onClick: leggi, children: t('pagina.riprova') })
    })
  })
}

const $scelta = atom({})

// La concessione del picker non modifica il TOML. Scriviamo solo dopo conferma.
// L'indice di ricerca dopo un aggiornamento: la conferma, poi lo stato letto ogni secondo finché QMD non ha finito.
async function aggiornaIndice(ctx, scelta, attuale) {
  const r = await ctx.rest('/brain/indice', { method: 'POST', body: { gettone: scelta.aggiornato.gettone_indice }, timeoutMs: 120000 })
  if (!attuale()) return
  if (!r?.ok) {      // rifiutato (indice occupato, QMD non risponde, raccolta scomparsa): rapporto e conferma restano
    const diNuovo = Boolean(r?.attiva && r.gettone)
    const chiuso = Boolean(r?.definitiva) && !diNuovo      // definitivo (conferma scaduta): il bottone non resta
    $scelta.set({ aggiornato: { ...scelta.aggiornato, indice: diNuovo ? 'attiva' : chiuso ? null : scelta.aggiornato.indice,
                                gettone_indice: diNuovo ? r.gettone : chiuso ? undefined : scelta.aggiornato.gettone_indice },
                  errore: true, titoloErrore: 'indiceErrore', dettaglio: motivo(r) })
    return
  }
  letturaIndice += 1
  const nr = letturaIndice
  indiceDaAggiornare = false
  $tonoIndice.set('warn')
  $scelta.set({ aggiornato: scelta.aggiornato, indiceInCorso: true })
  const guarda = tentativi => {
    timerIndice = setTimeout(async () => {
      if (nr !== letturaIndice || !$scelta.get().indiceInCorso) return      // chiuso o ricaricato: nessuna lettura
      let s = null
      try { s = await ctx.rest('/indicizza', { timeoutMs: 30000 }) } catch (e) { s = null }
      if (nr !== letturaIndice) return                       // il risultato non si applica
      const ora = $scelta.get()
      if (!ora.indiceInCorso) return
      const archivio = { ...ora.aggiornato, gettone_indice: undefined, indice: null }
      if (s?.stato === 'pronta') {
        $tonoIndice.set(tonoIndice(s))
        $scelta.set({ aggiornato: archivio, fatto: 'indiceAggiornato', secondi: s.secondi?.update ?? '—', vettori: Boolean(s.vettori) })
        return
      }
      const fallito = (dettaglio, chiave) => {
        $tonoIndice.set('bad')
        $scelta.set({ aggiornato: archivio, errore: true, titoloErrore: 'indiceErrore', dettaglio, chiave })
      }
      if (s?.stato === 'errore') { fallito(motivo(s)); return }
      if (s?.stato === 'ferma') { fallito(null, 'indiceRicaricato'); return }      // il servizio è stato ricaricato: il lavoro è perduto
      if (tentativi <= 0) { fallito(null, 'indiceTimeout'); return }
      guarda(tentativi - 1)
    }, 1000)
  }
  guarda(900)      // un quarto d'ora al massimo
}

function Selettore({ ctx, primo }) {
  const t = useTraduttore()
  const scelta = useValue($scelta)
  if (!ctx.files?.requestFolder || !ctx.rest) return null
  const tr = (id, ...args) => t('scelta.' + id, ...args)
  const scegli = async azione => {
    if ($scelta.get().occupato) return
    const inCorso = { occupato: true }
    $scelta.set(inCorso)
    const attuale = () => $scelta.get() === inCorso
    const post = async (rotta, body) => {
      const r = await ctx.rest(rotta, { method: 'POST', body, timeoutMs: body.intelligente ? 300000 : 120000 })
      if (!r?.ok || !r.cartella) throw new Error(motivo(r))
      return r
    }
    try {
      if (['apri', 'nuovo', 'destinazione'].includes(azione)) {
        const r = await ctx.files.requestFolder()
        if (!attuale()) return
        if (!r?.ok) throw new Error(r?.message || '')
        const path = r.folder?.path
        if (!path) { $scelta.set({}); return }
        if (azione === 'apri') { $scelta.set({ percorso: path }); return }
        if (azione === 'nuovo') { $scelta.set({ fonti: path }); return }
        const piano = await post('/brain/anteprima', { fonti: scelta.fonti, destinazione: path })
        if (attuale()) $scelta.set({ piano, origine: scelta.fonti })
        return
      }
      if (azione === 'crea' || azione === 'invia') {
        const body = { gettone: scelta.piano.gettone }
        if (azione === 'invia') body.intelligente = true
        const archivio = await post('/brain/crea', body)
        if (attuale()) $scelta.set({ archivio })
        return
      }
      if (azione === 'aggiorna' || azione === 'inviaAggiorna') {
        const body = { gettone: scelta.piano.gettone }
        if (azione === 'inviaAggiorna') body.intelligente = true
        const r = await ctx.rest('/brain/aggiorna', { method: 'POST', body, timeoutMs: body.intelligente ? 300000 : 120000 })
        if (!r?.ok) throw new Error(motivo(r))
        if (!attuale()) return
        letturaPagina += 1
        $mappa.set(INIZIALE_MAPPA())
        if (r.indice === 'aggiorna' || r.indice === 'attiva') {
          indiceDaAggiornare = true
          $tonoIndice.set('warn')
        }
        $scelta.set({ aggiornato: r })
        await leggiStato(ctx)
        if ($tab.get() === TAB_COSTELLAZIONE) void leggiPagina(ctx)
        return
      }
      if (azione === 'aggiornaIndice') { await aggiornaIndice(ctx, scelta, attuale); return }
      if (azione === 'attiva') {
        const r = await ctx.rest('/brain/attiva', { method: 'POST', body: { gettone: scelta.archivio?.gettone ?? scelta.aggiornato?.gettone_indice }, timeoutMs: 120000 })
        if (!attuale()) return
        if (!r?.ok && scelta.aggiornato) {      // da un rapporto di aggiornamento l'esito resta qui: definitivo o da riprovare
          const chiuso = Boolean(r.definitiva)
          $scelta.set({ aggiornato: { ...scelta.aggiornato, indice: chiuso ? null : scelta.aggiornato.indice, gettone_indice: chiuso ? undefined : scelta.aggiornato.gettone_indice },
                        errore: true, titoloErrore: '', dettaglio: motivo(r) })
          return
        }
        if (!r?.ok || !r.cartella) throw new Error(motivo(r))
      } else if (azione === 'demo') await post('/impostazioni/demo', {})
      else await post('/impostazioni/cartella', { cartella: scelta.percorso })
      if (!attuale()) return
      letturaPagina += 1
      $mappa.set(INIZIALE_MAPPA())
      indiceDaAggiornare = false
      $scelta.set({ fatto: azione === 'attiva' ? 'attivato' : 'fatto' })
      await leggiStato(ctx)
      if (azione === 'demo' && $scelta.get().fatto) { $tab.set(TAB_COSTELLAZIONE); return }
      if ($tab.get() === TAB_COSTELLAZIONE && $scelta.get().fatto) void leggiPagina(ctx)
    } catch (e) {
      // da un rapporto di aggiornamento l'errore non lo cancella: la conferma resta e si può riprovare
      if (attuale()) $scelta.set({ ...(scelta.aggiornato ? { aggiornato: scelta.aggiornato, titoloErrore: '' } : {}), errore: true, dettaglio: motivo(e),
                                   percorsoCreato: scelta.archivio?.cartella || scelta.aggiornato?.cartella })
    }
  }
  const { piano, archivio, percorso, fonti } = scelta
  const stima = piano?.stima
  const ai = scelta.ai && stima?.disponibile
  const modo = (id, valore) => jsx(Button, { variant: 'outline', size: 'sm',
    'aria-pressed': Boolean(ai) === valore, disabled: valore && !stima?.disponibile,
    onClick: () => $scelta.set({ ...scelta, ai: valore }),
    children: tr(id) })
  const prezzo = stima?.incluso ? tr('incluso') : typeof stima?.usd === 'number' ? `≈ $${stima.usd.toPrecision(3)}` : tr('ignoto')
  const aggiornamento = piano?.modo === 'aggiorna'
  const niente = aggiornamento && !piano.numero
  const aggiornato = scelta.aggiornato
  const fase = aggiornato || niente ? null
    : percorso ? 'salva' : fonti ? 'destinazione' : aggiornamento ? 'aggiorna' : piano ? 'crea' : archivio ? 'attiva' : null
  const bottone = id => jsx(Button, { variant: 'outline', size: 'sm', onClick: () => scegli(id), children: tr(id) })
  const descrizione = aggiornato ? (scelta.fatto === 'indiceAggiornato' ? 'aggiornatoIndiceFatto'
    : aggiornato.indice === 'attiva' ? 'aggiornatoDaAttivare' : aggiornato.indice === 'aggiorna' ? 'aggiornato' : 'aggiornatoIndiceIgnoto')
    : aggiornamento ? 'confermaAggiorna'
    : percorso ? 'avviso' : fonti ? 'dove' : piano ? 'conferma' : archivio ? 'creato' : 'guida'
  if (scelta.occupato) return jsx('p', { role: 'status', children: tr('attesa') })
  return jsxs('div', { className: 'flex flex-wrap items-center gap-2 rounded-lg border p-3', children: [
    jsx('strong', { className: 'w-full break-all', children: percorso || fonti || aggiornato?.cartella || piano?.cartella || archivio?.cartella || scelta.percorsoCreato }),
    piano && !aggiornamento ? jsx('p', { className: 'w-full break-all', children: `${scelta.origine} · ${tr('riepilogo')}: ${piano.numero} · ${tr('esclusi')}: ${piano.esclusi} ${Object.entries(piano.motivi || {}).map(([k,v]) => k+': '+v).join(', ')}` }) : null,
    aggiornamento ? jsxs('p', { className: 'w-full break-all', children: [
      `${tr('riepilogoAggiorna')} · ${piano.nuove} ${tr('nuove')} · ${piano.modificate} ${tr('modificate')} (${piano.manuali || 0} ${tr('daRivedere')}) · ${piano.invariate} ${tr('invariate')} · ${(piano.assenti || []).length} ${tr('scomparse')}`,
      (piano.assenti || []).length ? `: ${(piano.assenti || []).join(', ')}` : '',
      piano.esclusi ? ` · ${tr('esclusi')}: ${piano.esclusi}` : ''
    ] }) : null,
    piano && !niente ? modo('rapida', false) : null,
    piano && !niente ? modo('intelligente', true) : null,
    piano && !niente && !stima?.disponibile ? jsx('span', { children: tr('limite') }) : null,
    ai ? jsx('p', { className: 'w-full text-sm', children: `${tr('volume')}: ${stima.caratteri} · ${tr('stima')}: ${stima.token_input} / ${stima.token_output} · ${tr('costo')} (${stima.modello || 'Hermes'}): ${prezzo}` }) : null,
    archivio?.modello ? jsx('p', { className: 'w-full', children: `${archivio.modello} · ${tr('temi')}: ${archivio.temi}` }) : null,
    aggiornato ? jsx('p', { className: 'w-full', children: `${tr('nuove')}: ${aggiornato.nuove ?? 0} · ${tr('modificate')}: ${aggiornato.modificate ?? 0} (${aggiornato.manuali ?? 0} ${tr('daRivedere')}) · ${tr('temi')}: ${aggiornato.temi ?? 0}${aggiornato.modello ? ' · ' + aggiornato.modello : ''}` }) : null,
    jsx('p', { className: 'w-full text-sm', children: tr(niente ? 'nessuna' : scelta.indiceInCorso ? 'indiceInCorso' : ai ? 'consenso' : descrizione) }),
    !fase && !aggiornamento && !aggiornato ? jsx('p', { className: 'w-full text-sm', children: tr('importazione') }) : null,
    primo && !fase && !aggiornamento && !aggiornato ? bottone('demo') : null,
    niente || aggiornato || scelta.indiceInCorso ? null : bottone(ai ? (aggiornamento ? 'inviaAggiorna' : 'invia') : fase || 'apri'),
    aggiornato?.gettone_indice && !scelta.indiceInCorso ? bottone(aggiornato.indice === 'attiva' ? 'attiva' : 'aggiornaIndice') : null,
    fase || aggiornamento || aggiornato
      ? jsx(Button, { variant: 'outline', size: 'sm', onClick: () => $scelta.set({}), children: tr(archivio || aggiornato ? 'chiudi' : 'annulla') })
      : bottone('nuovo'),
    scelta.errore ? jsx('span', { role: 'alert', children: [scelta.titoloErrore === '' ? '' : tr(scelta.titoloErrore ?? 'errore'), scelta.chiave ? tr(scelta.chiave) : scelta.dettaglio].filter(Boolean).join(': ') }) : null,
    scelta.fatto ? jsx('span', { role: 'status', children: tr(scelta.fatto, scelta.secondi, scelta.vettori) }) : null
  ] })
}

function Raccolta({ ctx, nome }) {
  const t = useTraduttore()
  const scelta = useValue($scelta)
  const salva = async ev => {
    ev.preventDefault()
    if ($scelta.get().occupato) return
    const collezione = ev.currentTarget.elements.collezione.value.trim()
    const attesa = { occupato: true }
    $scelta.set(attesa)
    try {
      const r = await ctx.rest('/impostazioni/collezione', { method: 'POST', body: { collezione } })
      if (!r?.ok) throw new Error(motivo(r))
      if ($scelta.get() !== attesa) return
      $scelta.set({ fatto: 'salvata' })
      await leggiStato(ctx)
    } catch (e) {
      if ($scelta.get() === attesa) $scelta.set({ errore: true, titoloErrore: 'nonSalvata', dettaglio: motivo(e) })
    }
  }
  if (scelta.piano || scelta.archivio || scelta.percorso || scelta.fonti || scelta.aggiornato) return null
  return jsxs('form', { onSubmit: salva, className: 'flex flex-wrap items-center gap-2 rounded-lg border p-3', children: [
    jsxs('label', { children: [t('scelta.raccolta'), ' ', jsx('input', { name: 'collezione', required: true,
      className: 'rounded border p-1', defaultValue: nome, maxLength: 40, pattern: '[A-Za-z0-9_\\-]{1,40}' }, nome)] }),
    jsx('button', { type: 'submit', className: 'rounded border p-2', disabled: scelta.occupato, children: t('scelta.salvaNome') }),
    jsx('small', { children: t('scelta.soloNome') })
  ] })
}

function VistaStato({ ctx }) {
  const t = useTraduttore()
  const vista = useValue($vista)
  const inCorso = vista.stato === 'carico'
  const dati = vista.stato === 'errore' ? null : vista.dati

  // All'apertura della tab legge lo stato; niente da smontare qui: lo stato è del plugin (ctx.onDispose).
  useEffect(() => {
    void leggiStato(ctx)
  }, [ctx])

  const leggi = () => { void leggiStato(ctx) }

  let corpo
  if (vista.stato === 'errore') {
    corpo = pannelloErrore(t('pagina.errore.titolo'), vista.errore, t, leggi)
  } else if (dati) {
    corpo = jsxs('div', { className: 'flex flex-col', children: righe(dati, t) })
  } else {
    corpo = jsx('div', { className: 'text-(--ui-text-tertiary)', children: t('pagina.carico') })
  }

  return jsxs('div', {
    className: 'flex min-h-0 flex-1 flex-col gap-3',
    children: [
      dati || inCorso
        ? jsxs('div', {
            className: 'flex items-center justify-end gap-3',
            children: [
              dati && vista.quando
                ? jsx('span', { className: 'text-(--ui-text-tertiary)', children: t('pagina.aggiornato', ora(vista.quando)) })
                : null,
              jsx(Button, { variant: 'outline', size: 'sm', disabled: inCorso, onClick: leggi, children: t('pagina.aggiorna') })
            ]
          })
        : null,
      dati?.configurazione?.primo_avvio ? jsx('p', { className: 'text-base', children: t('scelta.benvenuto') }) : null,
      jsx(Selettore, { ctx, primo: dati?.configurazione?.primo_avvio }),
      dati?.configurazione?.collezione && !dati.configurazione.primo_avvio
        ? jsx(Raccolta, { ctx, nome: dati.configurazione.collezione }) : null,
      corpo
    ]
  })
}

// pagina.html monta il modello e l’adattatore italiani. Traduciamo soltanto
// le loro diciture fisse, mai il JSON delle note o i dati ricevuti dal bridge.
const MAPPA_EN = [
  ['<html lang="it">', '<html lang="en">'],
  ['le tue note, collegate', 'your notes, connected'],
  ['la chat può inviare brani al modello', 'Chat may send excerpts to your model provider.'],
  ['Riduci il pannello', 'Collapse panel'],
  ['Scatta una foto della costellazione (PNG)', 'Save a snapshot of the constellation (PNG)'],
  ['aggiornata <span', 'updated <span'],
  ['Cerca un articolo…', 'Search for an article…'],
  ['ricerca locale', 'local search'],
  ['Chiedi al Second Brain: la risposta usa solo i passaggi della knowledge base', 'Ask your Second Brain: answers use only passages from your knowledge base'],
  ["Chiedi al Second Brain: serve il servizio sul PC (apri la pagina dall\\'indirizzo Tailscale)", 'Ask your Second Brain: the local service is required'],
  ['Chiedi al Second Brain', 'Ask your Second Brain'],
  ['>Chiedi<', '>Ask<'],
  ["Cambia disposizione e ripete l'entrata", 'Change the layout and replay the animation'],
  ['Rimescola', 'Shuffle'],
  ['Adatta la costellazione alla finestra', 'Fit the constellation to the window'],
  ['>Adatta<', '>Fit<'],
  ['Mostra o nasconde i titoli dei punti più collegati', 'Toggle titles for the most connected nodes'],
  ['Etichette: sì', 'Labels: yes'],
  ['Etichette: ', 'Labels: '],
  ['Attiva o ferma gli effetti in movimento', 'Toggle motion effects'],
  ['Effetti: sì', 'Effects: yes'],
  ['Effetti: ', 'Effects: '],
  ["'sì' : 'no'", "'yes' : 'no'"],
  ['Riapri il pannello', 'Reopen panel'],
  ['rotella o pizzico: zoom', 'scroll or pinch to zoom'],
  ['trascina lo sfondo: sposta', 'drag the background to pan'],
  ['trascina un punto: lo muove', 'drag a node to move it'],
  ['clic su un punto: evidenzia i vicini', 'click a node to highlight its neighbors'],
  ['clic sul vuoto o Esc: toglie', 'click empty space or press Esc to clear'],
  ['Trascina per allargare o stringere (doppio clic: larghezza standard)', 'Drag to resize (double-click to reset width)'],
  ["Torna all'articolo precedente", 'Back to previous article'],
  ['Chiudi (Esc)', 'Close (Esc)'],
  ['Che cosa vuoi sapere? Rispondo solo con gli articoli della knowledge base', 'What would you like to know? Answers use only articles from your knowledge base'],
  ['Errore: ', 'Error: '],
  [' (riga ', ' (line '],
  ['fonte in raw', 'source in raw'],
  ['Fonte in raw · usata da ', 'Source in raw · used by '],
  ["' articoli", "' articles"],
  [' link in entrata', ' incoming links'],
  ["' collegamento in entrata'", "' incoming link'"],
  ["' vicini'", "' neighbors'"],
  ["' collegamenti'", "' links'"],
  ["' fonti'", "' sources'"],
  ['Documento in <code>', 'Document in <code>'],
  ["sfuggi(f.genere || 'file')", "sfuggi(f.genere === 'immagine' ? 'image' : f.genere === 'testo' ? 'text' : f.genere === 'documento' ? 'document' : f.genere || 'file')"],
  [', citato da ', ', cited by '],
  ["' articol' + (usata.length === 1 ? 'o' : 'i')", "' article' + (usata.length === 1 ? '' : 's')"],
  ['anteprima del documento', 'document preview'],
  ['Apri il file', 'Open file'],
  ['Testo in una scheda', 'Open text in a tab'],
  ['Mostra qui', 'Show here'],
  ['Nascondi', 'Hide'],
  ['Articoli correlati', 'Related articles'],
  ['<h4>Fonti</h4>', '<h4>Sources</h4>'],
  ['Il browser ha bloccato la nuova scheda: consentila e riprova.', 'The browser blocked the new tab. Allow it and try again.'],
  ['Fonti in raw', 'Sources in raw'],
  ['Le note, i libri e i documenti da cui nascono gli articoli', 'Notes, books and documents used to write the articles'],
  ['Cerca un articolo o fai una domanda…', 'Search for an article or ask a question…'],
  ['ricerca semantica · Invio', 'semantic search · Enter'],
  ['Scrivi una domanda e premi Invio: risponde il motore di ricerca sul PC. Mentre scrivi, il filtro guarda titoli e descrizioni.', 'Type a question and press Enter to search on your computer. As you type, the filter checks titles and descriptions.'],
  ['Il servizio sul PC non risponde (file aperto da disco o PC spento): la ricerca guarda solo titoli e descrizioni.', 'The local service is unavailable. Search only checks titles and descriptions.'],
  ['Ricerca semantica non disponibile (', 'Semantic search unavailable ('],
  ['): ecco il filtro locale.', '): showing local matches.'],
  ["'Articoli'", "'Articles'"],
  ['Nulla di pertinente nella knowledge base.', 'No relevant results in the knowledge base.'],
  ["'articolo', 'articoli'", "'article', 'articles'"],
  ["'fonte', 'fonti'", "'source', 'sources'"],
  ['cerco nella knowledge base…', 'searching the knowledge base…'],
  ['riscaldamento del motore di ricerca…', 'warming up the search engine…'],
  ['il servizio non ha risposto', 'the service did not respond'],
  ['il servizio sul PC non risponde', 'the local service is not responding'],
  ['passaggi trovati in ', 'passages found in '],
  [' s: ora scrivo la risposta', ' s: writing the answer'],
  ['Non riesco a rispondere: ', 'Unable to answer: '],
  ["'restano '", "'remaining: '"],
  [' $ nel mese', ' $ this month'],
  ['scrivi una domanda di almeno 3 caratteri', 'enter a question with at least 3 characters'],
  ["La chat ha bisogno del servizio sul PC: apri la pagina dall\\'indirizzo del servizio (quello Tailscale), non dal file salvato.", 'Chat requires the local service. Open the service page instead of the saved file.'],
  ['preparo la risposta…', 'preparing the answer…'],
  ['cerco i passaggi…', 'finding passages…'],
  ['scrivo la risposta…', 'writing the answer…'],
  [".replace('.', ',')", ''],
  ['chiamata non prevista: ', 'unexpected request: '],
  ['Apri la dashboard web per scaricare il file', 'Open the web dashboard to download the file'],
  ['File non disponibile. Riprova', 'File unavailable. Try again'],
  ['Risposta: non salvata', 'Answer: not saved'],
  ['Risposta: ', 'Answer: '],
  ["Veloce: il modello risponde subito, senza ragionare prima. Ragionata: pensa prima di rispondere, con l'impostazione di Hermes. La scelta resta salvata nella configurazione del plugin.", 'Fast: the model answers immediately without reasoning first. Reasoned: the model thinks before answering, using the Hermes setting. Your choice is saved in the plugin settings.'],
  ['"veloce"', '"fast"'],
  ['"ragionata"', '"reasoned"']
]

function paginaInglese(html) {
  // Il backend inserisce JSON compatto su una riga, anche per note multilinea.
  // Se il formato cambia, non tentare sostituzioni su dati non delimitati.
  const inizio = html.indexOf('\nconst DATI = ')
  const fine = html.indexOf('\n', inizio + 1)
  if (inizio < 0 || fine < 0 || !html.slice(inizio, fine).trimEnd().endsWith('};')) return html
  const traduciModello = s => {
    for (const [it, en] of MAPPA_EN) s = s.replaceAll(it, en)
    return s
  }
  return traduciModello(html.slice(0, inizio)) + html.slice(inizio, fine) + traduciModello(html.slice(fine))
}

// "Esporta pagina": chiede al backend la pagina statica in <radice>/output/costellazione.html e mostra l'esito
// in una riga di stato; il bottone resta disabilitato finché il lavoro non finisce.
async function esportaPagina(ctx) {
  if ($esporta.get().inCorso) return
  $esporta.set({ inCorso: true, esito: null, copiato: false })
  const fallisci = dettaglio => $esporta.set({ inCorso: false, esito: { tipo: 'errore', dettaglio: dettaglio || '' }, copiato: false })
  if (typeof ctx.rest !== 'function') return fallisci('')
  try {
    const r = await ctx.rest('/pagina/esporta', { method: 'POST', timeoutMs: TIMEOUT_PAGINA_MS })
    if (!r || typeof r !== 'object' || Array.isArray(r) || r.ok !== true || typeof r.percorso !== 'string' ||
        typeof r.bytes !== 'number' || !Number.isFinite(r.bytes) || r.bytes < 0) {
      return fallisci(motivo(r))
    }
    $esporta.set({ inCorso: false, esito: { tipo: 'fatto', percorso: r.percorso, kb: (r.bytes / 1024).toFixed(1) }, copiato: false })
  } catch (e) {
    fallisci(motivo(e))
  }
}

function VistaCostellazione({ ctx }) {
  const t = useTraduttore()
  const mappa = useValue($mappa)
  const esporta = useValue($esporta)
  // La lingua del documento resta fissa: modificare srcDoc azzererebbe anche la chat.
  const lingua = mappa.lingua
  const srcDoc = useMemo(() => lingua === 'en' && mappa.html ? paginaInglese(mappa.html) : mappa.html,
    [lingua, mappa.html])

  // Una lettura per attivazione: se la pagina c'è già resta (cambiare tab non ricostruisce la costellazione).
  // Il bridge è installato da register(): l'iframe lo trova in window.parent appena si monta.
  useEffect(() => {
    if ($mappa.get().stato !== 'pronta') void leggiPagina(ctx)
  }, [ctx])

  const leggi = () => { void leggiPagina(ctx) }
  const copia = async () => {
    if (!mappa.paginaUrl) return
    try {
      await navigator.clipboard.writeText(mappa.paginaUrl)
      $esporta.set({ ...$esporta.get(), copiato: true, esito: null })
    } catch {
      $esporta.set({ ...$esporta.get(), copiato: false, esito: { tipo: 'copiaErrore' } })
    }
  }
  // Il browser di fuori lo apre l'host, con i mezzi dell'SDK e senza toccare il bridge nativo dell'app (regola 8
  // del catalogo). In Hermes Desktop openExternalLink è la via giusta (collaudata il 23/12: un <a target="_blank">
  // qui è muto, e ctx.openExternal in 1.0.8 non esiste). Dove l'SDK non la offre, si chiede all'host con
  // ctx.openExternal; in mancanza, window.open (per esempio nella Webapp).
  const apriBrowser = async () => {
    if (!mappa.paginaUrl) return
    let aperto = false
    try {
      if (typeof openExternalLink === 'function') {
        openExternalLink(mappa.paginaUrl)
        aperto = true
      } else if (typeof ctx.openExternal === 'function') {
        aperto = (await ctx.openExternal(mappa.paginaUrl)) !== false
      } else if (typeof window !== 'undefined' && typeof window.open === 'function') {
        window.open(mappa.paginaUrl, '_blank', 'noopener')
        aperto = true
      }
    } catch {
      aperto = false
    }
    $esporta.set({ ...$esporta.get(), copiato: false, esito: aperto ? null : { tipo: 'apertura' } })
  }
  const esitoPagina = esporta.esito
    ? esporta.esito.tipo === 'fatto' ? t('mappa.esportaFatto', esporta.esito.percorso, esporta.esito.kb)
      : esporta.esito.tipo === 'errore'
        ? t('mappa.esportaErrore') + (esporta.esito.dettaglio ? ': ' + esporta.esito.dettaglio : '')
        : esporta.esito.tipo === 'apertura' ? t('mappa.aperturaErrore')
          : t('mappa.copiaErrore')
    : esporta.copiato ? t('mappa.indirizzoCopiato') : null

  let corpo
  if (mappa.stato === 'errore') {
    corpo = pannelloErrore(t('mappa.errore.titolo'), mappa.errore, t, leggi)
  } else if (mappa.html) {
    corpo = jsx('div', {
      className: 'flex min-h-0 flex-1 flex-col',
      children: jsx('iframe', {
        srcDoc,
        sandbox: SANDBOX_PAGINA,
        title: t('mappa.cornice'),
        style: { width: '100%', height: '100%', border: 0 }
      })
    })
  } else {
    corpo = jsx('div', { className: 'text-(--ui-text-tertiary)', children: t('mappa.carico') })
  }

  return jsxs('div', {
    className: 'flex min-h-0 flex-1 flex-col gap-3',
    children: [
      mappa.html
        ? jsxs('div', {
            className: 'flex flex-wrap items-center justify-end gap-3',
            children: [
              lingua !== t('lingua') ? jsx('span', { role: 'status', children: t('mappa.linguaInSospeso') }) : null,
              jsxs('div', {
                role: 'group', 'aria-label': t('mappa.gruppoPagina'), className: 'flex items-center gap-2',
                children: [
                  mappa.paginaUrl ? jsx(Button, { variant: 'outline', size: 'sm', onClick: () => { void apriBrowser() },
                    children: t('mappa.apriBrowser') }) : null,
                  mappa.paginaUrl ? jsx(Button, { variant: 'outline', size: 'sm', onClick: copia, children: t('mappa.copiaIndirizzo') }) : null,
                  jsx(Button, { variant: 'outline', size: 'sm', disabled: esporta.inCorso,
                    onClick: () => { void esportaPagina(ctx) }, children: t('mappa.esportaPagina') })
                ]
              }),
              jsx(Button, { variant: 'outline', size: 'sm', disabled: mappa.stato === 'carico', onClick: leggi, children: t('mappa.ricarica') }),
              esitoPagina ? jsx('span', { role: 'status', className: 'w-full text-right text-xs', children: esitoPagina }) : null
            ]
          })
        : null,
      corpo
    ]
  })
}

// A servizio appena avviato, 'ferma' può includere la diagnosi dei vettori QMD.
const $tonoIndice = atom('muted')
let indiceDaAggiornare = false  // /indicizza non sa se l'archivio è cambiato dopo l'ultimo lavoro
function tonoIndice(s) {
  if (s?.ok === false || s?.stato === 'errore') return 'bad'
  if (s?.ok !== true) return 'muted'
  if (s.stato === 'in_corso' || s.vettori === true) return 'warn'
  return (s.stato === 'pronta' || s.stato === 'ferma') && s.vettori === false ? 'good' : 'muted'
}

function Spia({ ctx }) {
  const t = useTraduttore()
  const vista = useValue($vista)
  const indice = useValue($tonoIndice)
  const cfg = vista.dati?.configurazione
  const configurata = typeof cfg?.cartella === 'string' && cfg.cartella.trim() && ['file', 'ambiente'].includes(cfg.sorgente)
  useEffect(() => {
    if (vista.stato === 'vuota' && $vista.get() === vista) void leggiStato(ctx)
    if (vista.stato !== 'pronta' || !configurata) return
    let attiva = true
    const nr = letturaIndice
    const aggiorna = tono => {
      if (attiva && vista === $vista.get() && nr === letturaIndice && !$scelta.get().indiceInCorso) {
        $tonoIndice.set(indiceDaAggiornare && tono !== 'bad' ? 'warn' : tono)
      }
    }
    aggiorna('muted')
    ctx.rest('/indicizza', { timeoutMs: TIMEOUT_LETTURA_MS }).then(s => aggiorna(tonoIndice(s)), () => aggiorna('bad'))
    return () => { attiva = false }
  }, [ctx, vista])
  const tono = vista.stato === 'errore' ? 'bad' : vista.stato === 'pronta' && configurata ? indice : 'muted'
  const titolo = `${t('nav.etichetta')} · ${t('pagina.tabs.stato')}: ${t('spia.' + tono)}`
  return jsxs('button', {
    type: 'button', title: titolo, 'aria-label': titolo,
    className: 'inline-flex h-full items-center gap-1 px-1.5 hover:bg-(--chrome-action-hover)',
    onClick: () => { $tab.set(TAB_STATO); host.navigate(PERCORSO) },
    children: [jsx(StatusDot, { tone: tono, style: tono === 'good' ? { backgroundColor: 'var(--ui-success)' } : undefined }), t('nav.etichetta')]
  })
}

function Pagina({ ctx, cambiaLingua }) {
  const preferenza = useValue($preferenza)
  const t = useTraduttore()
  const tab = useValue($tab)
  const vista = useValue($vista)
  const mappa = useValue($mappa)
  const stato = tab === TAB_STATO ? vista.stato : mappa.stato
  const spia = stato === 'pronta' ? 'good' : stato === 'errore' ? 'bad' : 'muted'
  const tabBottone = (id, etichetta) =>
    jsx(Button, {
      'aria-pressed': tab === id,
      variant: tab === id ? 'secondary' : 'ghost',
      size: 'sm',
      onClick: () => $tab.set(id),
      children: etichetta
    })

  return jsxs('div', {
    className: 'flex h-full flex-col gap-4 overflow-y-auto p-4 text-sm',
    children: [
      jsxs('div', {
        className: 'flex flex-wrap items-center justify-between gap-2',
        children: [
          jsxs('div', {
            className: 'flex min-w-0 flex-col gap-0.5',
            children: [
              jsxs('h1', {
                className: 'flex items-center gap-2 text-base font-semibold',
                children: [jsx('img', { alt: '', width: 24, height: 24, src: 'data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSI5NiIgaGVpZ2h0PSI5NiIgdmlld0JveD0iMCAwIDk2IDk2Ij48cmVjdCB3aWR0aD0iOTYiIGhlaWdodD0iOTYiIHJ4PSIyMSIgZmlsbD0iIzEwMUYzMyIvPjxwYXRoIGQ9Ik03MCAyNiA0NCAxNyAyMCAzNiAyMiA2MyA0OCA3OSA3NCA2NiIgZmlsbD0ibm9uZSIgc3Ryb2tlPSIjOEZENkZBIiBzdHJva2Utd2lkdGg9IjEwIiBzdHJva2UtbGluZWpvaW49InJvdW5kIiBzdHJva2UtbGluZWNhcD0icm91bmQiLz48Y2lyY2xlIGN4PSI0NCIgY3k9IjE3IiByPSI4IiBmaWxsPSIjRjhGNUVCIi8+PGNpcmNsZSBjeD0iMjAiIGN5PSIzNiIgcj0iNyIgZmlsbD0iI0Y4RjVFQiIvPjxjaXJjbGUgY3g9IjIyIiBjeT0iNjMiIHI9IjciIGZpbGw9IiNGOEY1RUIiLz48Y2lyY2xlIGN4PSI0OCIgY3k9Ijc5IiByPSI4IiBmaWxsPSIjRjhGNUVCIi8+PGNpcmNsZSBjeD0iNzQiIGN5PSI2NiIgcj0iOCIgZmlsbD0iI0Y4RjVFQiIvPjxwYXRoIHRyYW5zZm9ybT0idHJhbnNsYXRlKDcwIDI2KSBzY2FsZSgwLjk1KSIgZmlsbD0iI0ZGQkE3NyIgZD0iTTAgLTIxIFEzIC00IDIwIDAgUTMgNCAwIDIxIFEtMyA0IC0yMCAwIFEtMyAtNCAwIC0yMVoiLz48L3N2Zz4=' }), jsx(StatusDot, { tone: spia }), t('pagina.titolo')]
              }),
              jsx('div', { className: 'text-(--ui-text-tertiary)', children: t('pagina.sottotitolo') })
            ]
          }),
          jsxs('div', {
            className: 'flex items-center gap-1',
            children: [
              jsx('div', {
                role: 'group', 'aria-label': t('selettore'), className: 'flex items-center gap-1 mr-2',
                children: Object.entries({ auto: 'Auto', it: 'Italiano', en: 'English' }).map(([value, nome]) =>
                  jsx(Button, { 'aria-pressed': preferenza === value, size: 'sm',
                    variant: preferenza === value ? 'secondary' : 'ghost',
                    onClick: () => cambiaLingua(value), children: nome }, value))
              }),
              tabBottone(TAB_COSTELLAZIONE, t('pagina.tabs.costellazione')),
              tabBottone(TAB_STATO, t('pagina.tabs.stato'))
            ]
          })
        ]
      }),
      tab === TAB_STATO ? jsx(VistaStato, { ctx }) : jsx(VistaCostellazione, { ctx })
    ]
  })
}

export default {
  id: ID,
  name: 'Costellazione',
  description: 'The constellation of your notes and the Second Brain status, with search and chat.',
  register(ctx) {
    $vista.set(INIZIALE())
    $mappa.set(INIZIALE_MAPPA())
    $esporta.set(INIZIALE_ESPORTA())
    $scelta.set({})
    indiceDaAggiornare = false
    $tonoIndice.set('muted')
    $tab.set(TAB_COSTELLAZIONE)
    lettura += 1
    letturaPagina += 1
    letturaIndice += 1
    if (timerIndice) clearTimeout(timerIndice)
    timerIndice = null
    if (ctx.i18n && typeof ctx.i18n.register === 'function') ctx.i18n.register(TESTI)   // l'host lo toglie col plugin

    // Il bridge della pagina grande: l'iframe (srcdoc, stessa origine) lo legge da window.parent.
    if (typeof window !== 'undefined') {
      const authedFetch = creaBridge(ctx)
      const t = traduttore()
      window[BRIDGE] = {
        authedFetch,
        etichettaFile: () => t('pagina.scarica'),
        // Un <a target="_blank"> nella pagina (iframe sandbox) e' muto in Hermes Desktop (visto il 23/12 e il
        // 31/12: la firma in fondo non faceva nulla): i link esterni li apre il plugin con i mezzi dell'SDK.
        async apriEsterno(url) {
          let u
          try { u = new URL(String(url)) } catch { return false }
          if (u.protocol !== 'http:' && u.protocol !== 'https:') return false
          try {
            if (typeof openExternalLink === 'function') { openExternalLink(u.href); return true }
            if (typeof ctx.openExternal === 'function') return (await ctx.openExternal(u.href)) !== false
            if (typeof window !== 'undefined' && typeof window.open === 'function') {
              window.open(u.href, '_blank', 'noopener')
              return true
            }
          } catch {
            return false
          }
          return false
        },
        async scarica(url) {
          try {
            if (!url.startsWith(NAMESPACE + '/pagina/file?percorso=')) return t('pagina.errore.file')
            const r = await authedFetch(url)
            if (!r.ok) return (await r.json()).errore
            const blob = await r.blob()
            if (window[BRIDGE] !== this) return t('pagina.errore.file')
            // Il documento del plugin può scaricare senza allargare la sandbox della pagina.
            const link = document.createElement('a')
            const nome = new URLSearchParams(url.slice(url.indexOf('?'))).get('percorso').split(/[\\/]/).pop()
              .replace(/[\x00-\x1f<>:"|?*\u202a-\u202e\u2066-\u2069]/g, '_')
            link.download = /\.(pdf|png|jpe?g|gif|webp|md|txt|docx|xlsx|pptx|epub)$/i.test(nome) ? nome : nome + '.bin'
            link.href = URL.createObjectURL(blob)
            try { link.click() } finally { setTimeout(() => URL.revokeObjectURL(link.href), 30000) }
            return ''
          } catch {
            return t('pagina.errore.file')
          }
        }
      }
    }

    // Aggiorna solo la palette: la pagina deve restare montata.
    let rimuoviComando
    const sincronizza = () => {
      const scelta = $preferenza.get()
      const lingua = scelta === 'auto' ? (ctx.i18n?.t?.('lingua') === 'it' ? 'it' : 'en') : scelta
      if (rimuoviComando && lingua === $lingua.get()) return
      $lingua.set(lingua)
      rimuoviComando?.()
      rimuoviComando = ctx.register({
        id: 'apri', area: PALETTE_AREA,
        data: { id: `${ID}.apri`, label: traduci(lingua, 'palette.apri'), keywords: PAROLE_CHIAVE, run: () => host.navigate(PERCORSO) }
      })
    }
    function cambiaLingua(valore) {
      const scelta = normalizzaLingua(valore)
      ctx.storage?.set('lingua', scelta)
      $preferenza.set(scelta)
      sincronizza()
    }
    $preferenza.set(normalizzaLingua(ctx.storage?.get('lingua', 'auto')))
    sincronizza()
    const scollega = ctx.i18n?.onLocaleChange?.(sincronizza)
    const t = traduttore()
    const disposa = ctx.registerMany([
      { id: 'spia', area: STATUSBAR_AREAS.right, render: () => jsx(Spia, { ctx }) },
      { id: 'pagina', area: ROUTES_AREA, title: t('nav.etichetta'), data: { path: PERCORSO },
        render: () => jsx(Pagina, { ctx, cambiaLingua }) },
      { id: 'nav', area: SIDEBAR_NAV_AREA,
        data: { path: PERCORSO, label: t('nav.etichetta'), codicon: 'sparkle' } }
    ])
    ctx.onDispose(() => {
      scollega?.()
      rimuoviComando()
      disposa()
      $scelta.set({})
      lettura += 1             // una lettura in corso non si applica più
      letturaPagina += 1
      letturaIndice += 1             // il controllo dell'indice non riparte
      if (timerIndice) clearTimeout(timerIndice)
      timerIndice = null
      indiceDaAggiornare = false
      $tonoIndice.set('muted')
      $vista.set(INIZIALE())
      $mappa.set(INIZIALE_MAPPA())
      $esporta.set(INIZIALE_ESPORTA())
      if (typeof window !== 'undefined') delete window[BRIDGE]
    })
  }
}