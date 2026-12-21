// Costellazione — metà desktop per Hermes Desktop (Fase 3, primo incremento).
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
// - la pagina `/costellazione`: lo stato **reale** del Second Brain, letto con `ctx.rest('/stato')`,
//   cioè GET /api/plugins/costellazione/stato (la rotta sta in dashboard/plugin_api.py).
//   `ctx.rest` è la porta dell'SDK autenticata dall'app e limitata al namespace del plugin:
//   qui non arrivano token né segreti, e non c'è nessuna chiamata di rete diretta;
// - l'aggiornamento è **su richiesta** (bottone), con l'ora dell'ultima lettura: niente polling;
// - gli errori si vedono in pagina (trasporto assente, backend che rifiuta, `ok: false`,
//   risposta fuori formato) con "Riprova";
// - pulizia: lo stato vive in un atomo del plugin e si azzera in `ctx.onDispose`; una lettura
//   tardiva (arrivata dopo il dispose, o superata da una più recente) non si applica; le voci
//   con testo fisso (palette, pagina, barra) si registrano di nuovo al cambio di lingua;
// - testi in italiano e inglese con `ctx.i18n.register`, letti da `usePluginI18n` (in React)
//   e `ctx.i18n.t` (fuori da React). Le chiavi sono percorsi a punti dentro l'albero dei testi.
//
// Fuori da questo incremento (Fase 3): la mappa e la chat nella pagina, la spia nella barra
// di stato, il selettore della cartella.

import {
  Button, ErrorState, ListRow, PALETTE_AREA, ROUTES_AREA, SIDEBAR_NAV_AREA, StatusDot,
  atom, host, usePluginI18n, useValue
} from '@hermes/plugin-sdk'
import { useEffect } from 'react'
import { jsx, jsxs } from 'react/jsx-runtime'

const ID = 'costellazione'
const PERCORSO = '/costellazione'
const ROTTA_STATO = '/stato'          // relativo al namespace: ctx.rest lo porta su /api/plugins/costellazione/stato
const TIMEOUT_LETTURA_MS = 15000
const PAROLE_CHIAVE = ['costellazione', 'constellation', 'second brain', 'stato', 'state', 'status', 'note', 'notes']

const TESTI = {
  it: {
    nav: { etichetta: 'Costellazione' },
    palette: { apri: 'Costellazione: apri la pagina' },
    pagina: {
      titolo: 'Costellazione',
      sottotitolo: 'Stato del Second Brain, letto dal backend del plugin.',
      carico: 'Leggo lo stato…',
      aggiorna: 'Aggiorna',
      riprova: 'Riprova',
      aggiornato: ora => `Aggiornato alle ${ora}`,
      errore: {
        titolo: 'Non riesco a leggere lo stato',
        trasporto: 'Questa versione di Hermes Desktop non espone ctx.rest ai plugin: aggiorna l\'app per leggere lo stato qui.',
        backend: 'Il backend del plugin ha segnalato un errore',
        nonValida: 'Il backend ha risposto in un formato non previsto.',
        generico: 'Il backend del plugin non ha risposto'
      }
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
    nav: { etichetta: 'Costellazione' },
    palette: { apri: 'Costellazione: open the page' },
    pagina: {
      titolo: 'Costellazione',
      sottotitolo: 'Second Brain status, read from the plugin backend.',
      carico: 'Reading the status…',
      aggiorna: 'Refresh',
      riprova: 'Retry',
      aggiornato: ora => `Updated at ${ora}`,
      errore: {
        titolo: 'Cannot read the status',
        trasporto: 'This version of Hermes Desktop does not expose ctx.rest to plugins: update the app to read the status here.',
        backend: 'The plugin backend reported an error',
        nonValida: 'The backend answered in an unexpected format.',
        generico: 'The plugin backend did not answer'
      }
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

// Lo stato della pagina: del plugin, non del componente. `vuota` -> `carico` -> `pronta` | `errore`.
const INIZIALE = () => ({ stato: 'vuota', dati: null, errore: null, quando: 0 })
const $vista = atom(INIZIALE())
let lettura = 0   // numero della lettura più recente: una risposta più vecchia non si applica

const traduttore = ctx => (chiave, ...args) => {
  const i18n = ctx.i18n
  return i18n && typeof i18n.t === 'function' ? i18n.t(chiave, ...args) : chiave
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
function valuta(risposta, t) {
  const errore = testo => ({ stato: 'errore', dati: null, errore: testo, quando: Date.now() })
  if (!risposta || typeof risposta !== 'object' || Array.isArray(risposta)) return errore(t('pagina.errore.nonValida'))
  if (risposta.ok !== true) {
    const perche = motivo(risposta)
    return errore(perche ? `${t('pagina.errore.backend')} (${perche})` : t('pagina.errore.backend'))
  }
  return { stato: 'pronta', dati: risposta, errore: null, quando: Date.now() }
}

// Legge lo stato con la porta dell'SDK. Chi la chiama non aspetta nulla: il risultato arriva
// nell'atomo, e solo se questa è ancora la lettura più recente (after dispose, o dopo una
// lettura più recente, una risposta tardiva si scarta).
async function leggiStato(ctx) {
  const t = traduttore(ctx)
  const nr = ++lettura
  const fallisci = testo => { if (nr === lettura) $vista.set({ stato: 'errore', dati: null, errore: testo, quando: Date.now() }) }
  if (typeof ctx.rest !== 'function') return fallisci(t('pagina.errore.trasporto'))
  $vista.set({ ...$vista.get(), stato: 'carico', errore: null })   // i dati precedenti restano finché arrivano i nuovi
  try {
    const risposta = await ctx.rest(ROTTA_STATO, { timeoutMs: TIMEOUT_LETTURA_MS })
    if (nr === lettura) $vista.set(valuta(risposta, t))
  } catch (e) {
    fallisci(`${t('pagina.errore.generico')} (${motivo(e)})`)
  }
}

const ora = quando => new Date(quando).toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })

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

function Pagina({ ctx }) {
  const t = usePluginI18n(ID)
  const vista = useValue($vista)
  const inCorso = vista.stato === 'carico'
  const dati = vista.stato === 'errore' ? null : vista.dati

  // All'apertura legge lo stato; niente da smontare qui: lo stato è del plugin (ctx.onDispose).
  useEffect(() => {
    void leggiStato(ctx)
  }, [ctx])

  const spia = vista.stato === 'pronta' ? 'good' : vista.stato === 'errore' ? 'bad' : 'muted'
  const leggi = () => { void leggiStato(ctx) }

  let corpo
  if (vista.stato === 'errore') {
    corpo = jsx('div', {
      className: 'flex flex-1 items-center justify-center',
      children: jsx(ErrorState, {
        title: t('pagina.errore.titolo'),
        description: vista.errore,
        children: jsx(Button, { variant: 'outline', size: 'sm', onClick: leggi, children: t('pagina.riprova') })
      })
    })
  } else if (dati) {
    corpo = jsxs('div', { className: 'flex flex-col', children: righe(dati, t) })
  } else {
    corpo = jsx('div', { className: 'text-(--ui-text-tertiary)', children: t('pagina.carico') })
  }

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
                children: [jsx(StatusDot, { tone: spia }), t('pagina.titolo')]
              }),
              jsx('div', { className: 'text-(--ui-text-tertiary)', children: t('pagina.sottotitolo') })
            ]
          }),
          dati || inCorso
            ? jsxs('div', {
                className: 'flex items-center gap-3',
                children: [
                  dati && vista.quando
                    ? jsx('span', { className: 'text-(--ui-text-tertiary)', children: t('pagina.aggiornato', ora(vista.quando)) })
                    : null,
                  jsx(Button, { variant: 'outline', size: 'sm', disabled: inCorso, onClick: leggi, children: t('pagina.aggiorna') })
                ]
              })
            : null
        ]
      }),
      corpo
    ]
  })
}

export default {
  id: ID,
  name: 'Costellazione',
  description: 'Stato del Second Brain: cartella delle note, configurazione, motore di ricerca.',
  register(ctx) {
    $vista.set(INIZIALE())
    lettura += 1
    if (ctx.i18n && typeof ctx.i18n.register === 'function') ctx.i18n.register(TESTI)   // l'host lo toglie col plugin

    // Le voci con testo fisso si registrano di nuovo al cambio di lingua (stessa id: sostituiscono).
    const registra = () => {
      const t = traduttore(ctx)
      return ctx.registerMany([
        {
          id: 'apri',
          area: PALETTE_AREA,
          data: { id: `${ID}.apri`, label: t('palette.apri'), keywords: PAROLE_CHIAVE, run: () => host.navigate(PERCORSO) }
        },
        {
          id: 'pagina',
          area: ROUTES_AREA,
          title: t('nav.etichetta'),
          data: { path: PERCORSO },
          render: () => jsx(Pagina, { ctx })
        },
        {
          id: 'nav',
          area: SIDEBAR_NAV_AREA,
          data: { path: PERCORSO, label: t('nav.etichetta'), codicon: 'sparkle' }
        }
      ])
    }
    let disposa = registra()
    ctx.onDispose(() => {
      disposa()
      lettura += 1             // una lettura in corso non si applica più
      $vista.set(INIZIALE())
    })
    if (ctx.i18n && typeof ctx.i18n.onLocaleChange === 'function') {
      ctx.i18n.onLocaleChange(() => {
        disposa()
        disposa = registra()
      })
    }
  }
}
