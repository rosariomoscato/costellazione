// Test della metà desktop di Costellazione (`desktop/plugin.js`), senza dipendenze:
// l'SDK di Hermes Desktop e React sono simulati qui e il plugin viene importato come
// modulo ESM con i suoi tre specificatori ridiretti sui finti (niente installazioni).
//
// Copre: comando nella palette e apertura della pagina, stato vero letto da /stato con
// ctx.rest (la porta autenticata dell'SDK), aggiornamento su richiesta senza polling,
// errori (trasporto assente, backend che rifiuta, ok:false, risposta fuori formato),
// testi in italiano e inglese, pulizia (dispose e risposta tardiva).
// Nessuna rete, nessun segreto: la risposta di /stato è un esempio a forma di quella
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
  'niente rete diretta: lo stato passa da ctx.rest, che autentica l\'SDK')

// L'id del plugin è il namespace di ctx.rest (/api/plugins/<id>): deve coincidere col
// nome nel manifest della dashboard e nel plugin.yaml.
const manifest = JSON.parse(await file('../dashboard/manifest.json'))
const pluginYaml = await file('../plugin.yaml')
assert.match(pluginYaml, new RegExp(`^name:\\s*${manifest.name}\\s*$`, 'm'), 'plugin.yaml e manifest hanno lo stesso nome')
const ID = manifest.name

// ---------- 2. SDK e React simulati ----------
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
let albero, visto

// ---------- 4. Registrazione: comando nella palette, pagina, voce nella barra ----------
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

// ---------- 5. La pagina mostra lo stato vero, letto da /stato con ctx.rest ----------
// Esempio a forma della risposta di GET /api/plugins/costellazione/stato (dashboard/plugin_api.py).
const STATO = {
  ok: true, versione: '0.1.0', fase: '1', modello_host: true,
  configurazione: {
    cartella: 'C:/Users/esempio/second-brain', sorgente: 'file', file: 'C:/Users/esempio/.hermes/costellazione.toml',
    avvisi: ['chiavi ignorate: colore'], qmd_url: 'http://localhost:8181/query', passaggi: '6', max_token: '900'
  }
}
risponde = async () => STATO
albero = rendi()                                                   // montaggio: la pagina chiede lo stato
assert.deepEqual(chiamate.map(c => c.percorso), ['/stato'], 'una lettura sola, relativa al namespace del plugin (ctx.rest lo prefissa)')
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

// ---------- 6. Aggiornamento su richiesta ----------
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

// ---------- 7. Errori in pagina, con Riprova ----------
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

// Trasporto assente (host senza ctx.rest): limite dichiarato in pagina, nessuna chiamata.
const prima = chiamate.length
plugin.register(contesto({ rest: undefined }))
smonta(); rendi(); await tick(); albero = rendi()
assert.ok(testo(errore(albero)).includes('non espone ctx.rest'), 'dice che manca il trasporto')
assert.equal(chiamate.length, prima, 'senza trasporto nessuna chiamata')

// ---------- 8. Inglese, e ritorno all'italiano ----------
lingua = 'en'
for (const fn of ascoltoLingua) fn()
assert.equal(palette().data.label, 'Costellazione: open the page', 'la palette si registra di nuovo al cambio di lingua')
assert.equal(area('palette').length, 1, 'la voce si sostituisce, non si raddoppia')
assert.equal(nav().data.label, 'Costellazione')
plugin.register(ctx)                                 // torna l'host col trasporto; una nuova registrazione riparte da capo
smonta(); rendi(); await tick(); albero = rendi()
visto = testo(albero)
for (const atteso of ['Notes folder', 'from file', 'C:/Users/esempio/second-brain', 'Updated at', 'Refresh']) {
  assert.ok(visto.includes(atteso), `inglese: ${atteso}`)
}
lingua = 'it'
for (const fn of ascoltoLingua) fn()
assert.equal(palette().data.label, 'Costellazione: apri la pagina')

// ---------- 9. Pulizia: dispose e risposta tardiva ----------
const renderPagina = pagina().render
let risolviPromessa
risponde = () => new Promise(r => { risolviPromessa = r })
albero = rendi()
premi(albero, 'Aggiorna')
const letture = chiamate.length
for (const fn of dispose) fn()                        // l'host scarica il plugin (disable, reload)
assert.equal(area('routes').length, 0, 'le contribuzioni sono tolte')
risolviPromessa(STATO); await tick()                          // la lettura in corso arriva dopo il dispose
albero = renderizza(renderPagina())
assert.ok(testo(albero).includes('Leggo lo stato') && !testo(albero).includes('C:/Users/esempio/second-brain') && !testo(albero).includes('costellazione.toml'), 'lo stato è azzerato e la risposta tardiva non si applica')
assert.equal(chiamate.length, letture, 'nessuna lettura dopo il dispose')

console.log('OK desktop: palette, pagina, stato da /stato, aggiornamento su richiesta, errori, inglese, pulizia')
