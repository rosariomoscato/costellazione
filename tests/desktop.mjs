// Test della metà desktop di Costellazione (`desktop/plugin.js`), senza dipendenze:
// l'SDK di Hermes Desktop e React sono simulati qui e il plugin viene importato come
// modulo ESM con i suoi tre specificatori ridiretti sui finti (niente installazioni).
//
// Copre: comando nella palette e apertura della pagina; le due tab (Costellazione, Stato); la pagina
// grande letta una volta per attivazione da /pagina/integra con ctx.rest e montata in un iframe srcdoc;
// il bridge `window.__COSTELLAZIONE_TRASPORTO__` che porta le chiamate dell'ADATTATORE a ctx.rest (la
// chat di /pagina/chiedi diventa un unico blocco SSE letto da body.getReader()); lo stato vero letto da
// /stato con aggiornamento su richiesta; gli errori (trasporto assente, backend che rifiuta, ok:false,
// risposta fuori formato, file non disponibili); testi in italiano e inglese; pulizia (dispose, bridge
// rimosso, risposte tardive). Nessuna rete, nessun segreto: le risposte sono esempi a forma di quelle
// che costruisce dashboard/plugin_api.py.
//
// Dalla radice del repository:  node tests/desktop.mjs   (Node 22 o superiore)

import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'

const tick = () => new Promise(resolve => setImmediate(resolve))
const file = percorso => readFile(new URL(percorso, import.meta.url), 'utf8')

// ---------- 1. Il file è un plugin disco: tre specificatori, niente rete diretta ----------
const sorgente = await file('../desktop/plugin.js')
const specificatori = [...sorgente.matchAll(/\bfrom\s*['"]([^'"]+)['"]/g)].map(m => m[1]).sort()
assert.deepEqual(specificatori, ['@hermes/plugin-sdk', 'react', 'react/jsx-runtime'],
  'un plugin disco puo\' importare solo @hermes/plugin-sdk, react e react/jsx-runtime')
assert.ok(!/\bimport\s*\(/.test(sorgente), 'niente import dinamici: il caricatore li rifiuta')
assert.ok(!/\bfetch\s*\(/.test(sorgente) && !/XMLHttpRequest|WebSocket/.test(sorgente),
  'niente rete diretta: tutto passa da ctx.rest, che autentica l\'SDK')

// L'id del plugin è il namespace di ctx.rest (/api/plugins/<id>): deve coincidere col
// nome nel manifest della dashboard e nel plugin.yaml.
const manifest = JSON.parse(await file('../dashboard/manifest.json'))
const pluginYaml = await file('../plugin.yaml')
assert.match(pluginYaml, new RegExp(`^name:\\s*${manifest.name}\\s*$`, 'm'), 'plugin.yaml e manifest hanno lo stesso nome')
const ID = manifest.name
const NS = `/api/plugins/${ID}`   // ciò che ctx.rest antepone ai percorsi relativi

// ---------- 2. SDK, React e window simulati ----------
globalThis.window = {}            // il plugin installa il bridge della pagina grande su window
const aree = new Map()            // area -> contribuzioni (id namespaced `<id>:<locale>`, come fa l'host)
const dispose = []                // funzioni date a ctx.onDispose
const chiamate = []               // ogni ctx.rest(percorso, opzioni)
const navigazioni = []            // host.navigate(percorso)
const ascoltoLingua = new Set()   // ctx.i18n.onLocaleChange
const testi = new Map()           // id -> bundle registrati con ctx.i18n.register
let lingua = 'it'
let risponde = async () => ({})   // ciò che fa ctx.rest: ogni scenario lo cambia

function atom(valore) {
  const ascoltatori = new Set()
  return {
    get: () => valore,
    set: prossimo => { valore = prossimo; for (const a of ascoltatori) a(valore) },
    listen: a => { ascoltatori.add(a); return () => ascoltatori.delete(a) }
  }
}

// Stessa risoluzione dell'SDK (i18n/runtime.ts, translateFrom): lingua attiva -> inglese -> chiave,
// con le chiavi lette come percorso a punti dentro l'albero dei testi.
function traduci(id, chiave, args) {
  for (const loc of [lingua, 'en']) {
    const v = chiave.split('.').reduce((n, p) => (n && typeof n === 'object' ? n[p] : undefined), testi.get(id)?.[loc])
    if (typeof v === 'string') return v
    if (typeof v === 'function') return v(...args)
  }
  return chiave
}

function contesto(extra = {}) {
  const ctx = {
    source: `plugin:${ID}`,
    register(c) {
      const area = aree.get(c.area) ?? []
      const voce = { ...c, source: ctx.source, id: `${ID}:${c.id}` }
      const i = area.findIndex(v => v.id === voce.id)
      if (i < 0) area.push(voce); else area[i] = voce      // stessa id -> sostituisce
      aree.set(c.area, area)
      return () => { const j = area.findIndex(v => v.id === voce.id); if (j >= 0) area.splice(j, 1) }
    },
    registerMany(cs) { const d = cs.map(c => ctx.register(c)); return () => d.forEach(f => f()) },
    onDispose: fn => dispose.push(fn),
    rest: async (percorso, opzioni) => { chiamate.push({ percorso, opzioni }); return risponde(percorso, opzioni) },
    i18n: {
      register: bundle => { testi.set(ID, bundle); return () => testi.delete(ID) },
      t: (chiave, ...args) => traduci(ID, chiave, args),
      onLocaleChange: fn => { ascoltoLingua.add(fn); return () => ascoltoLingua.delete(fn) }
    },
    ...extra
  }
  return ctx
}

const host = { navigate: percorso => navigazioni.push(percorso) }

// React minimo: useEffect con dipendenze (per componente), jsx/jsxs come oggetti piani.
let componenteCorrente = null
const effetti = new Map()
function useEffect(fn, deps) {
  const v = effetti.get(componenteCorrente)
  if (v && deps && v.deps.length === deps.length && deps.every((d, i) => Object.is(d, v.deps[i]))) return
  v?.pulizia?.()
  effetti.set(componenteCorrente, { deps, pulizia: fn() })
}
const smonta = () => { for (const e of effetti.values()) e.pulizia?.(); effetti.clear() }
const jsx = (type, props, key) => ({ type, props: props ?? {}, key })

const SDK = {
  host, atom,
  useValue: a => a.get(),
  usePluginI18n: id => (chiave, ...args) => traduci(id, chiave, args),
  Button: 'Button', ErrorState: 'ErrorState', ListRow: 'ListRow', StatusDot: 'StatusDot',   // componenti dell'host: bastano come nomi
  PALETTE_AREA: 'palette', ROUTES_AREA: 'routes', SIDEBAR_NAV_AREA: 'sidebar.nav'
}
globalThis.__COSTELLAZIONE_FINTO__ = { SDK, react: { useEffect, jsx } }

const modulo = corpo => `data:text/javascript;charset=utf-8,${encodeURIComponent(corpo)}`
const F = 'globalThis.__COSTELLAZIONE_FINTO__'
const sdkUrl = modulo(`const f = ${F}.SDK; export const { ${Object.keys(SDK).join(', ')} } = f;`)
const reactUrl = modulo(`const f = ${F}.react; export const { useEffect } = f;`)
const jsxUrl = modulo(`const f = ${F}.react; export const jsx = f.jsx; export const jsxs = f.jsx;`)

const plugin = (await import(modulo(sorgente
  .replace(`'@hermes/plugin-sdk'`, JSON.stringify(sdkUrl))
  .replace(`'react/jsx-runtime'`, JSON.stringify(jsxUrl))
  .replace(`from 'react'`, `from ${JSON.stringify(reactUrl)}`)))).default

// ---------- 3. Albero come testo: chiama i componenti del plugin, lascia quelli dell'host come nomi ----------
function renderizza(nodo) {
  if (nodo == null || typeof nodo === 'boolean') return null
  if (typeof nodo !== 'object') return String(nodo)
  if (Array.isArray(nodo)) return nodo.map(renderizza).filter(n => n !== null)
  if (typeof nodo.type === 'function') {
    componenteCorrente = nodo.type
    const out = renderizza(nodo.type(nodo.props))
    componenteCorrente = null
    return out
  }
  const { children, below, action, ...rest } = nodo.props
  return { tipo: nodo.type, props: nodo.props, figli: renderizza([children, below, action]), piatti: rest }
}
function tutti(nodo, pred = () => true) {
  if (nodo == null || typeof nodo !== 'object') return []
  if (Array.isArray(nodo)) return nodo.flatMap(n => tutti(n, pred))
  return [...(pred(nodo) ? [nodo] : []), ...tutti(nodo.figli, pred)]
}
function testo(nodo) {
  if (nodo == null || typeof nodo === 'boolean') return ''
  if (typeof nodo !== 'object') return String(nodo)
  if (Array.isArray(nodo)) return nodo.map(testo).filter(Boolean).join(' ')
  const piatti = Object.entries(nodo.piatti).filter(([k, v]) => k !== 'className' && (typeof v === 'string' || typeof v === 'number'))
  return [testo(nodo.figli), ...piatti.map(([, v]) => String(v))].filter(Boolean).join(' ')
}
const trova = (nodo, pred) => tutti(nodo, pred)[0] ?? null
const errore = albero => trova(albero, n => n.tipo === 'ErrorState')
const iframe = albero => trova(albero, n => n.tipo === 'iframe')
const tab = (albero, nome) => trova(albero, n => n.tipo === 'Button' && testo(n.figli) === nome)
function premi(albero, etichetta) {
  const b = trova(albero, n => n.tipo === 'Button' && testo(n.figli) === etichetta)
  assert.ok(b, `manca il bottone «${etichetta}»`)
  b.props.onClick()
  return b
}
const foglie = (o, p = '') => Object.entries(o).flatMap(([k, v]) => (v && typeof v === 'object' ? foglie(v, `${p}${k}.`) : [`${p}${k}`]))
const area = nome => aree.get(nome) ?? []
const palette = () => area('palette')[0]
const pagina = () => area('routes').find(c => c.data.path === manifest.tab.path)
const nav = () => area('sidebar.nav')[0]
const rendi = () => renderizza(pagina().render())
// Cambio di tab come fa l'app: il clic, la vista vecchia smontata, la nuova montata (il suo effetto riparte).
const vai = (albero, nome) => { premi(albero, nome); smonta(); return rendi() }
const decodi = pezzo => new TextDecoder().decode(pezzo)
let albero, visto

// ---------- 4. Registrazione: comando nella palette, pagina, voce nella barra, bridge ----------
const ctx = contesto()
plugin.register(ctx)
assert.equal(plugin.id, ID, "l'id è il nome del pacchetto: la cartella desktop-plugins/<id> deve chiamarsi così")
assert.ok(dispose.length >= 1, 'register registra una pulizia con ctx.onDispose')
assert.ok(testi.get(ID)?.it && testi.get(ID)?.en, 'testi registrati in italiano e inglese')
assert.deepEqual(foglie(testi.get(ID).it).sort(), foglie(testi.get(ID).en).sort(), 'stesse chiavi in italiano e inglese')

assert.ok(palette()?.data.label && typeof palette().data.run === 'function', 'comando nella palette')
assert.equal(palette().data.label, 'Costellazione: apri la pagina')
palette().data.run()
assert.deepEqual(navigazioni, [manifest.tab.path], 'il comando apre la stessa pagina della scheda web')
assert.ok(typeof pagina()?.render === 'function', 'la pagina è registrata con un render')
assert.equal(nav()?.data.path, manifest.tab.path, 'voce nella barra laterale verso la pagina')
assert.equal(typeof window.__COSTELLAZIONE_TRASPORTO__?.authedFetch, 'function', 'il bridge della pagina grande è installato su window')

// ---------- 5. La tab Costellazione (predefinita): la pagina grande in un iframe ----------
const HTML = '<!doctype html><html lang="it"><head><title>Costellazione</title></head><body><canvas id="cielo"></canvas></body></html>'
const integra = async percorso => (percorso === '/pagina/integra' ? { ok: true, html: HTML } : {})
risponde = integra
albero = rendi()                                                   // montaggio: la pagina grande si legge una volta
assert.deepEqual(chiamate.map(c => [c.percorso, c.opzioni.timeoutMs]), [['/pagina/integra', 60000]],
  'la pagina grande: una lettura per attivazione, via ctx.rest, col tempo della pagina')
assert.ok(testo(albero).includes('Preparo la costellazione'), 'mentre prepara mostra l\'attesa')
assert.equal(iframe(albero), null, 'nessun iframe prima dell\'HTML')
await tick()
albero = rendi()
assert.ok(iframe(albero), 'l\'iframe della pagina grande')
assert.equal(iframe(albero).props.srcDoc, HTML, 'l\'HTML arriva da srcDoc')
assert.equal(iframe(albero).props.sandbox, 'allow-scripts allow-same-origin allow-forms allow-popups')
assert.equal(typeof iframe(albero).props.title, 'string', 'l\'iframe ha un titolo')
assert.equal(iframe(albero).props.style.height, '100%')
assert.equal(iframe(albero).props.style.border, 0)
rendi(); await tick(); rendi()
assert.equal(chiamate.length, 1, 'nessuna seconda lettura: niente polling')

// le due tab in testa, con aria-pressed
assert.equal(tab(albero, 'Costellazione').props['aria-pressed'], true, 'Costellazione è la tab predefinita')
assert.equal(tab(albero, 'Stato').props['aria-pressed'], false)

// Ricarica: un errore toglie l'iframe e lo dice, Riprova lo riporta
risponde = async () => { throw new Error('HTTP 500: Internal Server Error') }
premi(albero, 'Ricarica'); await tick(); albero = rendi()
assert.equal(iframe(albero), null, 'dopo un errore niente iframe')
assert.ok(testo(errore(albero)).includes('Non riesco a preparare la costellazione'))
assert.ok(testo(errore(albero)).includes('Il backend del plugin non ha risposto (HTTP 500: Internal Server Error)'), 'il motivo del trasporto arriva all\'utente')
risponde = integra
premi(albero, 'Riprova'); await tick(); albero = rendi()
assert.equal(iframe(albero)?.props.srcDoc, HTML, 'Riprova riporta la pagina')

// ---------- 6. La tab Stato: lo stato vero, letto da /stato con ctx.rest ----------
// Esempio a forma della risposta di GET /api/plugins/costellazione/stato (dashboard/plugin_api.py).
const STATO = {
  ok: true, versione: '0.1.0', fase: '1', modello_host: true,
  configurazione: {
    cartella: 'C:/Users/esempio/second-brain', sorgente: 'file', file: 'C:/Users/esempio/.hermes/costellazione.toml',
    avvisi: ['chiavi ignorate: colore'], qmd_url: 'http://localhost:8181/query', passaggi: '6', max_token: '900'
  }
}
chiamate.length = 0
risponde = async () => STATO
albero = vai(albero, 'Stato')
assert.equal(tab(albero, 'Stato').props['aria-pressed'], true, 'il clic cambia tab')
assert.equal(tab(albero, 'Costellazione').props['aria-pressed'], false)
assert.deepEqual(chiamate.map(c => c.percorso), ['/stato'], 'sullo stato una lettura sola, relativa al namespace del plugin (ctx.rest lo prefissa)')
assert.ok(testo(albero).includes('Leggo lo stato'), 'mentre legge mostra l\'attesa')
await tick()
albero = rendi()
visto = testo(albero)
assert.ok(!visto.includes('Leggo lo stato'), 'arrivato lo stato')
for (const atteso of ['0.1.0', 'API fase 1', 'C:/Users/esempio/second-brain', 'dal file', 'costellazione.toml',
                      'chiavi ignorate: colore', 'localhost:8181/query', '6 passaggi', '900 token']) {
  assert.ok(visto.includes(atteso), `la pagina mostra: ${atteso}`)
}
assert.equal(errore(albero), null)
rendi(); await tick(); await tick(); rendi()
assert.equal(chiamate.length, 1, 'nessun polling: si aggiorna solo su richiesta')

// ---------- 7. Aggiornamento su richiesta ----------
risponde = async () => ({ ...STATO, configurazione: { ...STATO.configurazione, cartella: 'D:/altre-note', avvisi: [] } })
albero = rendi()
premi(albero, 'Aggiorna')
assert.equal(chiamate.length, 2)
albero = rendi()
assert.ok(testo(albero).includes('C:/Users/esempio/second-brain'), 'durante la lettura restano i dati precedenti')
assert.equal(trova(albero, n => n.tipo === 'Button' && n.props.disabled === true)?.props.children, 'Aggiorna', 'il bottone è disattivato mentre legge')
await tick()
albero = rendi()
visto = testo(albero)
assert.ok(visto.includes('D:/altre-note') && !visto.includes('C:/Users/esempio/second-brain'), 'i dati nuovi sostituiscono i vecchi')
assert.ok(visto.includes('C:/Users/esempio/.hermes/costellazione.toml'), 'il file di configurazione, non cambiato, resta')
assert.ok(visto.includes('Avvisi della configurazione') && visto.includes('nessuno') && !visto.includes('chiavi ignorate'), 'senza avvisi lo dice')
assert.ok(visto.includes('Aggiornato alle'), 'l\'ora dell\'ultima lettura')

// ---------- 8. Errori in pagina, con Riprova ----------
risponde = async () => { throw new Error('HTTP 500: Internal Server Error') }   // /stato non ha try/except: può alzare un 500
premi(albero, 'Aggiorna'); await tick(); albero = rendi()
assert.ok(errore(albero), 'mostra lo stato di errore')
assert.ok(testo(errore(albero)).includes('Non riesco a leggere lo stato'))
assert.ok(testo(errore(albero)).includes('Il backend del plugin non ha risposto (HTTP 500: Internal Server Error)'), 'il motivo del trasporto arriva all\'utente')
assert.ok(!testo(albero).includes('D:/altre-note'), 'dopo un errore non restano dati vecchi')

risponde = async () => ({ ok: false, errore: 'ValueError: configurazione non leggibile' })   // la convenzione delle altre rotte
premi(albero, 'Riprova'); await tick(); albero = rendi()
assert.ok(testo(errore(albero)).includes('Il backend del plugin ha segnalato un errore (ValueError: configurazione non leggibile)'))

risponde = async () => 'ok'                                                      // fuori formato
premi(albero, 'Riprova'); await tick(); albero = rendi()
assert.ok(testo(errore(albero)).includes('formato non previsto'))

risponde = async () => STATO                                                      // recupero
premi(albero, 'Riprova'); await tick(); albero = rendi()
assert.equal(errore(albero), null)
assert.ok(testo(albero).includes('C:/Users/esempio/second-brain'))

// Tornando alla tab Costellazione la pagina c'è ancora: nessuna rilettura
const primaDelRitorno = chiamate.length
albero = vai(albero, 'Costellazione')
assert.equal(iframe(albero)?.props.srcDoc, HTML, 'cambiare tab non ricostruisce la costellazione')
assert.equal(chiamate.length, primaDelRitorno, 'nessuna lettura della pagina al ritorno sulla tab')

// Trasporto assente (host senza ctx.rest): limite dichiarato in entrambe le viste, nessuna chiamata
const prima = chiamate.length
plugin.register(contesto({ rest: undefined }))
smonta(); rendi(); await tick(); albero = rendi()
assert.ok(testo(errore(albero)).includes('non espone ctx.rest'), 'la pagina grande dice che manca il trasporto')
assert.equal(iframe(albero), null)
albero = vai(albero, 'Stato')
assert.ok(testo(albero).includes('Leggo lo stato'), 'mentre legge mostra l\'attesa anche senza trasporto')
await tick()                                       // l'effetto della vista scrive nell'atomo dopo l'albero: si rilegge
albero = rendi()
assert.ok(testo(errore(albero)).includes('non espone ctx.rest'), 'lo stato dice che manca il trasporto')
assert.equal(chiamate.length, prima, 'senza trasporto nessuna chiamata')
let r = await window.__COSTELLAZIONE_TRASPORTO__.authedFetch(`${NS}/pagina/stato`, { method: 'GET' })
assert.equal(r.ok, false); assert.equal(r.status, 500)
assert.equal((await r.json()).ok, false); assert.ok(typeof (await r.json()).errore === 'string', 'il bridge senza trasporto risponde, non rifiuta')

// ---------- 9. Inglese, e ritorno all'italiano ----------
lingua = 'en'
ctx.files = { requestFolder: async () => ({ok:true, folder:null}) }
for (const fn of ascoltoLingua) fn()
assert.equal(palette().data.label, 'Costellazione: open the page', 'la palette si registra di nuovo al cambio di lingua')
assert.equal(area('palette').length, 1, 'la voce si sostituisce, non si raddoppia')
assert.equal(nav().data.label, 'Costellazione')
plugin.register(ctx)                                 // torna l'host col trasporto; una nuova registrazione riparte dalla tab predefinita
risponde = async percorso => (percorso === '/pagina/integra' ? { ok: true, html: HTML } : STATO)
smonta(); rendi(); await tick(); albero = rendi()
assert.equal(iframe(albero)?.props.title, 'The constellation of your notes', 'inglese: titolo dell\'iframe')
assert.ok(tab(albero, 'Status') && tab(albero, 'Status').props['aria-pressed'] === false, 'inglese: la seconda tab si chiama Status')
assert.ok(tab(albero, 'Reload'), 'inglese: Ricarica')
albero = vai(albero, 'Status')
assert.ok(testo(albero).includes('Reading the status'), 'inglese: mentre legge mostra l\'attesa')
await tick()
albero = rendi()
visto = testo(albero)
assert.ok(tab(albero,'Open an existing Second Brain') && tab(albero,'Create a new Second Brain'))
assert.ok(!visto.includes('Reading the status'), 'arrivato lo stato in inglese')
for (const atteso of ['Notes folder', 'from file', 'C:/Users/esempio/second-brain', 'Updated at', 'Refresh']) {
  assert.ok(visto.includes(atteso), `inglese: ${atteso}`)
}
lingua = 'it'
for (const fn of ascoltoLingua) fn()
assert.equal(palette().data.label, 'Costellazione: apri la pagina')

// ---------- 10. Il bridge della pagina grande: le chiamate dell'ADATTATORE diventano ctx.rest ----------
const bridge = window.__COSTELLAZIONE_TRASPORTO__
assert.equal(typeof bridge.authedFetch, 'function')
chiamate.length = 0
const EVENTI = [
  { tipo: 'passaggi', citazioni: [{ n: 1, titolo: 'Alfa', id: 'g1/alfa' }], tempo_recupero: 1 },
  { tipo: 'pezzo', t: 'È' },
  { tipo: 'attesa', s: 2 },
  { tipo: 'fine', secondi: 2.5, modello: 'prova' }
]
risponde = async percorso => (percorso === '/pagina/domanda' ? { ok: true, eventi: EVENTI } : { ok: true, segno: percorso })

r = await bridge.authedFetch(`${NS}/pagina/stato`, { method: 'GET' })
assert.deepEqual(chiamate[0], { percorso: '/pagina/stato', opzioni: { method: 'GET', timeoutMs: 60000 } }, 'GET: percorso relativo al namespace, sessanta secondi')
assert.equal(r.ok, true); assert.equal(r.status, 200)
assert.deepEqual(await r.json(), { ok: true, segno: '/pagina/stato' })
assert.equal(await r.text(), '{"ok":true,"segno":"/pagina/stato"}', 'text() coerente con json()')
assert.ok((await r.blob()).size > 0)

r = await bridge.authedFetch(`${NS}/pagina/riscalda`, { method: 'POST', keepalive: true })
assert.deepEqual(chiamate[1], { percorso: '/pagina/riscalda', opzioni: { method: 'POST', timeoutMs: 60000 } }, 'POST senza corpo')

r = await bridge.authedFetch(`${NS}/pagina/cerca`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ domanda: 'alfa' }) })
assert.deepEqual(chiamate[2], { percorso: '/pagina/cerca', opzioni: { method: 'POST', body: { domanda: 'alfa' }, timeoutMs: 60000 } }, 'POST: il corpo JSON diventa oggetto')

r = await bridge.authedFetch(`${NS}/pagina/chiedi`, { method: 'POST', body: JSON.stringify({ domanda: 'che cosa dice alfa?' }) })
assert.deepEqual(chiamate[3], { percorso: '/pagina/domanda', opzioni: { method: 'POST', body: { domanda: 'che cosa dice alfa?' }, timeoutMs: 180000 } },
  'la chat va a /pagina/domanda in un colpo solo, col tempo della chat')
assert.equal(r.ok, true)
const lettore = r.body.getReader()
const primo = await lettore.read()
const secondo = await lettore.read()
assert.equal(primo.done, false); assert.equal(secondo.done, true, 'una lettura sola, poi done')
assert.equal(decodi(primo.value),
  'event: passaggi\ndata: {"citazioni":[{"n":1,"titolo":"Alfa","id":"g1/alfa"}],"tempo_recupero":1}\n\n' +
  'event: pezzo\ndata: {"t":"È"}\n\nevent: attesa\ndata: {"s":2}\n\n' +
  'event: fine\ndata: {"secondi":2.5,"modello":"prova"}\n\n',
  'gli eventi in un UNICO blocco SSE, nello stesso ordine, nel formato della pagina')
assert.deepEqual(await r.json(), { ok: true, eventi: EVENTI })

// un backend che dice ok: false sulla chat diventa l'evento errore nel flusso, come nel SSE vero
risponde = async () => ({ ok: false, errore: 'RuntimeError: motore giù' })
r = await bridge.authedFetch(`${NS}/pagina/chiedi`, { method: 'POST', body: JSON.stringify({ domanda: 'x' }) })
assert.equal(r.ok, true)
assert.equal(decodi((await r.body.getReader().read()).value), 'event: errore\ndata: {"errore":"RuntimeError: motore giù"}\n\n')

// ctx.rest che lancia: Response non ok, json con l'errore, testo coerente, mai una rejection
risponde = async () => { throw new Error('HTTP 500: Internal Server Error') }
r = await bridge.authedFetch(`${NS}/pagina/cerca`, { method: 'POST', body: JSON.stringify({ domanda: 'x' }) })
assert.equal(r.ok, false); assert.equal(r.status, 500)
assert.deepEqual(await r.json(), { ok: false, errore: 'HTTP 500: Internal Server Error' })
assert.equal(await r.text(), '{"ok":false,"errore":"HTTP 500: Internal Server Error"}')
assert.ok((await r.blob()).size > 0, 'blob() risolve, non rifiuta')

// i file delle note: in Desktop non c'è il download, e nessuna chiamata parte
const primaFile = chiamate.length
r = await bridge.authedFetch(`${NS}/pagina/file?percorso=raw%2Flibro.md`)
assert.equal(r.ok, false); assert.equal(r.status, 501)
assert.equal((await r.json()).ok, false); assert.ok(typeof (await r.json()).errore === 'string')
assert.equal(chiamate.length, primaFile, 'per i file nessuna chiamata')

// fuori dal namespace del plugin: rifiutato, senza chiamata
r = await bridge.authedFetch('/api/sessions', {})
assert.equal(r.ok, false); assert.equal(r.status, 404)
assert.equal(chiamate.length, primaFile)

// Il selettore non scrive finché non viene confermata la cartella.
let scelta = { ok: true, folder: null }
ctx.files = { requestFolder: async () => scelta }
const primaScelta = chiamate.length
premi(rendi(), 'Apri un Second Brain esistente'); await tick()
assert.equal(chiamate.length, primaScelta)
scelta = { ok: true, folder: { path: 'D:/nuove-note', id: 'opaque' } }
premi(rendi(), 'Apri un Second Brain esistente'); await tick()
assert.ok(testo(rendi()).includes('D:/nuove-note') && testo(rendi()).includes('QMD'))
premi(rendi(), 'Annulla')
assert.equal(chiamate.length, primaScelta)
premi(rendi(), 'Apri un Second Brain esistente'); await tick()
risponde = async () => ({ ok: false, errore: 'nessun Markdown' })
premi(rendi(), 'Salva cartella'); await tick()
assert.ok(testo(rendi()).includes('nessun Markdown'))
assert.deepEqual(chiamate.at(-1).opzioni.body, { cartella: 'D:/nuove-note' })
assert.equal(chiamate.at(-1).percorso, '/impostazioni/cartella')
risponde = async percorso => percorso === '/pagina/integra' ? { ok: true, html: HTML } :
  percorso === '/stato' ? { ...STATO, configurazione: { ...STATO.configurazione, cartella: 'D:/nuove-note' } } : {ok:true,cartella:'D:/nuove-note'}
premi(rendi(), 'Apri un Second Brain esistente'); await tick(); premi(rendi(), 'Salva cartella'); await tick()
assert.ok(testo(rendi()).includes('D:/nuove-note'))
albero = vai(rendi(), 'Costellazione'); assert.equal(iframe(albero), null)
await tick(); assert.equal(chiamate.at(-1).percorso, '/pagina/integra')
albero = vai(rendi(), 'Stato'); await tick()

assert.ok(testo(rendi()).includes('raw/') && testo(rendi()).includes('wiki/'))
const inizio = chiamate.length
scelta = {ok:true,folder:{path:'D:/fonti'}}
premi(rendi(),'Crea un nuovo Second Brain'); await tick()
assert.equal(chiamate.length,inizio)
assert.ok(testo(rendi()).includes('D:/fonti'))
scelta = {ok:true,folder:{path:'D:/archivi'}}
const nuova = {ok:true,cartella:'D:/archivi/Second Brain', numero:3, esclusi:1, gettone:'a', stima:{disponibile:true, caratteri:900, token_input:400, token_output:3200,usd:null}}
risponde = async percorso => percorso==='/brain/anteprima' ? nuova : percorso==='/brain/crea' ? {...nuova,gettone:'b'} : percorso==='/brain/attiva' ? {...nuova,collezione:'brain-123'} : STATO
premi(rendi(),'Scegli destinazione'); await tick()
assert.deepEqual(chiamate.at(-1).opzioni.body,{fonti:'D:/fonti',destinazione:'D:/archivi'})
assert.ok(testo(rendi()).includes('D:/archivi/Second Brain'))
const primaAI=chiamate.length
premi(rendi(),'Intelligente'); await tick()
assert.equal(chiamate.length,primaAI)
assert.ok(testo(rendi()).includes('900') && testo(rendi()).includes('400') && testo(rendi()).includes('fallback'))
premi(rendi(),'Rapida'); await tick()
premi(rendi(),'Crea archivio'); await tick()
assert.deepEqual(chiamate.at(-1).opzioni.body,{gettone:'a'})
assert.equal(chiamate.at(-1).percorso,'/brain/crea')
premi(rendi(),'Aggiungi a QMD e apri'); await tick()
assert.deepEqual(chiamate.at(-2).opzioni.body,{gettone:'b'})
assert.equal(chiamate.at(-2).percorso,'/brain/attiva')
risponde = async percorso => percorso==='/pagina/integra' ? {ok:true,html:HTML} : STATO
albero = vai(rendi(),'Costellazione'); await tick(); albero = vai(rendi(),'Stato'); await tick()

risponde = async percorso => percorso==='/brain/anteprima' ? nuova : {...nuova, modello:'test-modello',temi:1}
premi(rendi(),'Crea un nuovo Second Brain'); await tick()
premi(rendi(),'Scegli destinazione'); await tick()
premi(rendi(),'Intelligente'); await tick()
premi(rendi(),'Invia a Hermes e crea'); await tick()
assert.deepEqual(chiamate.at(-1).opzioni.body,{gettone:'a',intelligente:true})
assert.ok(testo(rendi()).includes('test-modello'))
premi(rendi(),'Non ora'); await tick()
// Aggiornamento di un archivio esistente: riepilogo, aggiornamento rapido, vuoto e intelligente
const aggiornamento = { ok: true, modo: 'aggiorna', cartella: 'D:/archivi/Second Brain', numero: 2, nuove: 1, modificate: 1, manuali: 1, invariate: 3, assenti: ['vecchio.txt'], esclusi: 0, motivi: {}, stima: { disponibile: true, caratteri: 900, token_input: 400, token_output: 3200, usd: null }, gettone: 'c' }
const rapporto = { ...STATO, ok: true, cartella: aggiornamento.cartella, nuove: 1, modificate: 1, manuali: 1, invariate: 3, assenti: 1, temi: 0 }
risponde = async percorso => percorso === '/brain/anteprima' ? aggiornamento : percorso === '/brain/aggiorna' ? rapporto : STATO
scelta = { ok: true, folder: { path: 'D:/fonti' } }; premi(rendi(), 'Crea un nuovo Second Brain'); await tick()
scelta = { ok: true, folder: { path: 'D:/archivi' } }; premi(rendi(), 'Scegli destinazione'); await tick()
visto = testo(rendi())
assert.ok(visto.includes('Aggiornamento di un archivio esistente') && visto.includes('1 nuove') && visto.includes('1 modificate') && visto.includes('da rivedere a mano') && visto.includes('vecchio.txt'), 'aggiornamento: riepilogo con nuove, modificate, manuali e scomparse')
assert.ok(tab(rendi(), 'Aggiorna archivio') && !tab(rendi(), 'Crea archivio') && !tab(rendi(), 'Aggiungi a QMD e apri'), 'aggiornamento: bottone dedicato, nessuna attivazione QMD')
premi(rendi(), 'Aggiorna archivio'); await tick()
let fatta = chiamate.filter(c => c.percorso === '/brain/aggiorna').at(-1)
assert.deepEqual(fatta.opzioni.body, { gettone: 'c' }, 'aggiornamento rapido: solo il gettone')
assert.equal(chiamate.at(-1).percorso, '/stato', 'dopo l’aggiornamento rilegge lo stato')
assert.ok(testo(rendi()).includes('Archivio aggiornato') && testo(rendi()).includes('indice QMD'), 'aggiornamento: rapporto e avviso sull’indice')
premi(rendi(), 'Non ora'); await tick()
risponde = async percorso => percorso === '/brain/anteprima' ? { ...aggiornamento, numero: 0, nuove: 0, modificate: 0, manuali: 0, invariate: 5, assenti: [], stima: { disponibile: false, caratteri: 0 }, gettone: null } : STATO
scelta = { ok: true, folder: { path: 'D:/fonti' } }; premi(rendi(), 'Crea un nuovo Second Brain'); await tick()
scelta = { ok: true, folder: { path: 'D:/archivi' } }; premi(rendi(), 'Scegli destinazione'); await tick()
assert.ok(testo(rendi()).includes('Nessuna novità') && !tab(rendi(), 'Aggiorna archivio') && !tab(rendi(), 'Intelligente'), 'aggiornamento a vuoto: nessuna azione possibile')
const primaDelVuoto = chiamate.length
premi(rendi(), 'Annulla'); await tick()
assert.equal(chiamate.length, primaDelVuoto, 'aggiornamento a vuoto: nessuna chiamata')
risponde = async percorso => percorso === '/brain/anteprima' ? aggiornamento : { ...rapporto, temi: 1, modello: 'test-modello' }
scelta = { ok: true, folder: { path: 'D:/fonti' } }; premi(rendi(), 'Crea un nuovo Second Brain'); await tick()
scelta = { ok: true, folder: { path: 'D:/archivi' } }; premi(rendi(), 'Scegli destinazione'); await tick()
premi(rendi(), 'Intelligente'); await tick()
assert.ok(testo(rendi()).includes('fallback'), 'aggiornamento intelligente: avviso sul consenso')
premi(rendi(), 'Invia a Hermes e aggiorna'); await tick()
fatta = chiamate.filter(c => c.percorso === '/brain/aggiorna').at(-1)
assert.deepEqual(fatta.opzioni.body, { gettone: 'c', intelligente: true }, 'aggiornamento intelligente: gettone e consenso')
assert.ok(testo(rendi()).includes('Temi trasversali: 1'), 'aggiornamento intelligente: modello e temi nel rapporto')
premi(rendi(), 'Non ora'); await tick()
risponde = async percorso => percorso === '/pagina/integra' ? { ok: true, html: HTML } : STATO
albero = vai(rendi(), 'Costellazione'); await tick(); albero = vai(rendi(), 'Stato'); await tick()

// ---------- 11. Pulizia: dispose, bridge rimosso, risposte tardive ----------
const renderPagina = pagina().render
const coda = []
risponde = percorso => new Promise(r => { coda.push({ percorso, r }) })
albero = rendi()                                   // tab Stato (dallo scenario inglese)
premi(albero, 'Aggiorna')                          // lettura dello stato in corso
albero = vai(albero, 'Costellazione')              // tab della mappa: la pagina c'è già
premi(albero, 'Ricarica')                          // rilettura della pagina in corso
albero = rendi()
assert.equal(iframe(albero)?.props.srcDoc, HTML, 'durante la rilettura la pagina resta visibile')
const letture = chiamate.length
assert.deepEqual(chiamate.slice(-2).map(c => c.percorso), ['/stato', '/pagina/integra'])
for (const fn of dispose) fn()                     // l'host scarica il plugin (disable, reload)
assert.equal(area('routes').length, 0, 'le contribuzioni sono tolte')
assert.equal(window.__COSTELLAZIONE_TRASPORTO__, undefined, 'il bridge è rimosso da window')
coda.forEach(({ percorso, r: risolvi }) => risolvi(percorso === '/pagina/integra' ? { ok: true, html: HTML } : STATO))
await tick()                                       // le due letture in corso arrivano dopo il dispose
albero = renderizza(renderPagina())
assert.ok(testo(albero).includes('Preparo la costellazione') && iframe(albero) === null, 'la pagina è azzerata e la risposta tardiva non si applica')
assert.equal(chiamate.length, letture, 'nessuna lettura dopo il dispose')
premi(albero, 'Stato')                             // qui la vista dello stato si rimonta solo per guardarlo: la sua lettura resta in sospeso
albero = renderizza(renderPagina())
assert.ok(testo(albero).includes('Leggo lo stato') && !testo(albero).includes('C:/Users/esempio/second-brain') && !testo(albero).includes('costellazione.toml'),
  'lo stato è azzerato e la sua risposta tardiva non si applica')

console.log('OK desktop: palette, pagina grande in iframe, bridge verso ctx.rest, tab, stato da /stato, aggiornamento su richiesta, errori, inglese, pulizia')
