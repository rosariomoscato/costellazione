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
import { Script } from 'node:vm'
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
assert.ok(!/hermesDesktop/.test(sorgente), 'mai il bridge nativo dell\'app Desktop (regola 8 del catalogo): si usa l\'SDK')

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
const aperti = []                 // ogni ctx.openExternal(url)
const apertiLink = []             // ogni openExternalLink(url) dell'SDK
let esitoApertura = true          // true: l'host apre il browser; false: l'host risponde di no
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
    openExternal: async url => { aperti.push(url); return esitoApertura },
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
  host, atom, STATUSBAR_AREAS: { left: 'statusBar.left', right: 'statusBar.right' },
  useValue: a => a.get(),
  usePluginI18n: id => (chiave, ...args) => traduci(id, chiave, args),
  Button: 'Button', ErrorState: 'ErrorState', ListRow: 'ListRow', StatusDot: 'StatusDot',   // componenti dell'host: bastano come nomi
  openExternalLink: url => { apertiLink.push(url) },
  PALETTE_AREA: 'palette', ROUTES_AREA: 'routes', SIDEBAR_NAV_AREA: 'sidebar.nav'
}
globalThis.__COSTELLAZIONE_FINTO__ = { SDK, react: { useEffect, jsx } }

const modulo = corpo => `data:text/javascript;charset=utf-8,${encodeURIComponent(corpo)}`
const F = 'globalThis.__COSTELLAZIONE_FINTO__'
const sdkUrl = modulo(`const f = ${F}.SDK; export const { ${Object.keys(SDK).join(', ')} } = f;`)
// Un secondo modulo SDK con lo stesso contenuto ma testo diverso (chiavi in ordine inverso): l'URL del modulo
// deve distinguersi da sdkUrl, altrimenti l'import ESM restituisce il modulo già in cache e non la seconda istanza.
const sdkLinkVuoto = modulo(`const f = ${F}.SDK; export const { ${Object.keys(SDK).reverse().join(', ')} } = f;`)
const reactUrl = modulo(`const f = ${F}.react; export const useMemo = fn => fn(); export const { useEffect } = f;`)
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
const memoria = new Map()
const ctx = contesto({ storage: memoria })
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

// La spia è una contribuzione globale, non il pallino nel titolo della pagina.
const spia = () => renderizza(area('statusBar.right')[0].render())
const clicSpia = () => trova(spia(), n => n.tipo === 'button').props.onClick()
assert.equal(area('statusBar.right').length, 1, 'spia globale nella barra di stato')
risponde = async () => ({ ok: true })
clicSpia()
assert.equal(navigazioni.at(-1), manifest.tab.path)
assert.equal(tab(rendi(), 'Stato').props['aria-pressed'], true, 'anche a pagina aperta passa a Stato')
await tick()
albero = vai(rendi(), 'Costellazione'); await tick()

// Montaggio a pagina chiusa: solo le due letture economiche, mai diagnosi o mappa.
smonta(); plugin.register(ctx)
let statoBarra = STATO, indiceBarra = { ok: true, stato: 'pronta', vettori: false }
risponde = async percorso => percorso === '/indicizza' ? indiceBarra : statoBarra
const tono = () => trova(spia(), n => n.tipo === 'StatusDot').props.tone
const inizioBarra = chiamate.length
assert.equal(tono(), 'muted')
await tick(); spia(); await tick()
assert.equal(tono(), 'good', 'indice pronto')
assert.deepEqual(chiamate.slice(inizioBarra).map(c => c.percorso), ['/stato', '/indicizza'])
assert.match(spia().props['aria-label'], /Stato.*pronta/i)
clicSpia(); rendi(); await tick(); spia(); await tick()
assert.equal(tab(rendi(), 'Stato').props['aria-pressed'], true)
assert.equal(iframe(rendi()), null)
for (const [indice, atteso] of [
  [{ stato: 'ferma', vettori: false }, 'good'], [{ stato: 'ferma', vettori: true }, 'warn'],
  [{ stato: 'pronta', vettori: true }, 'warn'], [{ stato: 'in_corso' }, 'warn'],
  [{ stato: 'errore' }, 'bad'], [{ stato: 'ferma' }, 'muted'], [{}, 'muted']
]) {
  indiceBarra = { ok: true, ...indice }
  premi(rendi(), 'Aggiorna'); await tick(); spia(); await tick()
  assert.equal(tono(), atteso, JSON.stringify(indice))
}
indiceBarra = { ok: true, stato: 'pronta', vettori: false }
statoBarra = { ok: true, configurazione: { cartella: 'predefinita', sorgente: 'predefiniti' } }
premi(rendi(), 'Aggiorna'); await tick(); spia(); await tick()
assert.equal(tono(), 'muted', 'nessun archivio configurato')
statoBarra = { ok: false }
premi(rendi(), 'Aggiorna'); await tick()
assert.equal(tono(), 'bad')
smonta()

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
assert.ok(testo(errore(rendi())).includes('does not expose ctx.rest'), 'anche un errore già visibile cambia lingua')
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
assert.equal(area('statusBar.right').length, 1)
assert.match(spia().props.title, /Status/)
await tick()
assert.ok(!visto.includes('Reading the status'), 'arrivato lo stato in inglese')
for (const atteso of ['Notes folder', 'from file', 'C:/Users/esempio/second-brain', 'Updated at', 'Refresh']) {
  assert.ok(visto.includes(atteso), `inglese: ${atteso}`)
}
lingua = 'it'
for (const fn of ascoltoLingua) fn()
assert.equal(palette().data.label, 'Costellazione: apri la pagina')

// La preferenza riguarda solo Costellazione, anche tra due registrazioni.
const selettoreLingua = () => trova(rendi(), n => n.props?.role === 'group' && n.props['aria-label']?.includes('Costellazione'))
const cambiaLingua = value => tab(selettoreLingua(), { auto: 'Auto', it: 'Italiano', en: 'English' }[value]).props.onClick()
assert.equal(tab(selettoreLingua(), 'Auto')?.props['aria-pressed'], true)
assert.match(testo(selettoreLingua()), /Auto.*Italiano.*English/)
const primaLingua = chiamate.length
cambiaLingua('en')
assert.equal(lingua, 'it')
assert.equal(memoria.get('lingua'), 'en')
assert.equal(palette().data.label, 'Costellazione: open the page')
assert.ok(tab(rendi(), 'Status') && testo(rendi()).includes('Notes folder'))
assert.equal(chiamate.length, primaLingua)
// Il contratto di pagina.html: JSON compatto su una riga, separato dal modello.
const modello = await file('../dashboard/pagina/costellazione-modello.html')
const adattatore = (await file('../lib/costellazione_core/pagina.py')).split('ADATTATORE = """')[1].split('"""')[0].replaceAll('\\\\', '\\')
const datiMappa = JSON.stringify({ titolo: 'Chiedi', testo: 'Etichette: sì\nMostra qui; Fonti in raw · ricerca locale\u2028Rimescola' })
const originale = modello.replace('@@DATI@@', datiMappa).replace('<head>', '<head>' + adattatore)
risponde = async percorso => percorso === '/pagina/integra' ? { ok: true, html: originale } : STATO
plugin.register(ctx); smonta(); rendi(); await tick()
const inglese = iframe(rendi()).props.srcDoc
assert.ok(inglese.includes("' incoming link'"), 'singolare inglese per una sola citazione')
for (const s of ['<html lang="en">', '>Ask</button>', '>Shuffle</button>', 'Answer: ', 'semantic search', 'preparing the answer', 'Related articles', 'Sources in raw', 'Labels: ', 'Effects: ', "'document'", `const DATI = ${datiMappa};`]) {
  assert.ok(inglese.includes(s), `mappa inglese: ${s}`)
}
for (const [, script] of inglese.matchAll(/<script>([\s\S]*?)<\/script>/g)) assert.doesNotThrow(() => new Script(script))
const primaMappa = chiamate.length
assert.equal(tab(selettoreLingua(), 'English').props['aria-pressed'], true)
const fileNonDisponibile = await window.__COSTELLAZIONE_TRASPORTO__.authedFetch(`${NS}/pagina/file?percorso=x`)
assert.match((await fileNonDisponibile.json()).errore, /File unavailable/)
assert.equal(chiamate.length, primaMappa + 1, 'richiesta del file al backend')
const dopoFile = chiamate.length
assert.ok(tab(rendi(), 'Reload'))
lingua = 'fr'
for (const fn of ascoltoLingua) fn()
cambiaLingua('it')
assert.ok(iframe(rendi()).props.srcDoc === inglese, 'cambiare lingua non deve sostituire la mappa e la chat')
assert.match(testo(rendi()), /Ricarica.*lingua.*perderai la chat/i)
assert.equal(chiamate.length, dopoFile)
assert.match(spia().props.title, /Stato/)
assert.equal(window.__COSTELLAZIONE_TRASPORTO__.etichettaFile(), 'Scarica il file')
premi(rendi(), 'Ricarica'); await tick()
assert.ok(iframe(rendi()).props.srcDoc === originale, 'Ricarica applica l’italiano')
assert.doesNotMatch(testo(rendi()), /perderai la chat/i)
lingua = 'en'
for (const fn of ascoltoLingua) fn()
assert.ok(tab(rendi(), 'Stato'), 'la scelta esplicita ignora Hermes')
lingua = 'fr'
for (const fn of ascoltoLingua) fn()
assert.ok(tab(rendi(), 'Stato'))
assert.equal(palette().data.label, 'Costellazione: apri la pagina')
cambiaLingua('auto')
assert.equal(memoria.get('lingua'), 'auto')
assert.ok(tab(rendi(), 'Status'), 'Auto: lingua non supportata → inglese')
assert.ok(iframe(rendi()).props.srcDoc === originale, 'Auto conserva la pagina italiana')
assert.match(testo(rendi()), /Reload.*language.*lose your chat/i)
premi(rendi(), 'Reload'); await tick()
assert.ok(iframe(rendi()).props.srcDoc === inglese, 'Reload applica la lingua di Auto')
assert.doesNotMatch(testo(rendi()), /lose your chat/i)
lingua = 'it'
for (const fn of ascoltoLingua) fn()
assert.ok(iframe(rendi()).props.srcDoc === inglese, 'Auto conserva la pagina al cambio lingua di Hermes')
assert.match(testo(rendi()), /perderai la chat/i)
premi(rendi(), 'Ricarica'); await tick()
assert.ok(iframe(rendi()).props.srcDoc === originale, 'Auto applica la nuova lingua di Hermes')
assert.ok(tab(rendi(), 'Stato'))
assert.equal(area('palette').length, 1)

risponde = async percorso => percorso === '/pagina/integra' ? { ok: true, html: HTML } : STATO
vai(rendi(), 'Stato'); await tick()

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

// I byte non passano mai per UTF-8. Il percorso si decodifica una volta sola.
const fileURL = nome => `${NS}/pagina/file?percorso=${encodeURIComponent(nome)}`
async function pacchetto(bytes) {
  const sha = await crypto.subtle.digest('SHA-256', bytes)
  return { ok: true, dimensione: bytes.length, base64: bytes.toString('base64'), sha256: Buffer.from(sha).toString('hex') }
}
for (const [nome, tipo, bytes] of [
  ['raw/è + # %20.pdf', 'application/pdf', Buffer.from('%PDF-1.7\n\x00\xff', 'latin1')],
  ['raw/foto.PNG', 'image/png', Buffer.from([137,80,78,71,13,10,26,10,0,255])]
]) {
  risponde = async () => pacchetto(bytes)
  r = await bridge.authedFetch(fileURL(nome))
  assert.equal(r.status, 200)
  assert.deepEqual(chiamate.at(-1), { percorso: '/pagina/file-json', opzioni: { method: 'POST', body: { percorso: nome }, timeoutMs: 60000 } })
  const blob = await r.blob()
  assert.equal(blob.type, tipo)
  assert.deepEqual(Buffer.from(await blob.arrayBuffer()), bytes)
}
const buono = await pacchetto(Buffer.from([0,255]))
for (const errato of [{ ...buono, base64: 'AAA=' }, { ...buono, dimensione: 3 }, { ...buono, base64: '?' },
    { ...buono, ok: false }, null, { ...buono, dimensione: 4194305 }]) {
  risponde = async () => errato
  r = await bridge.authedFetch(fileURL('raw/a.pdf'))
  assert.equal(r.ok, false, 'mai consegnare un file corrotto')
  assert.match((await r.json()).errore, /File non disponibile/)
}
lingua = 'en'
for (const fn of ascoltoLingua) fn()
risponde = async () => { throw new Error('HTTP 404: private') }
r = await bridge.authedFetch(fileURL('raw/a.pdf'))
assert.match((await r.json()).errore, /^File unavailable/)
risponde = async () => ({ ok: false, errore: 'dimensione' })
r = await bridge.authedFetch(fileURL('raw/a.pdf'))
assert.equal(r.status, 413)
assert.match((await r.json()).errore, /4 MiB.*web dashboard/)
lingua = 'it'
for (const fn of ascoltoLingua) fn()
const primaFile = chiamate.length
for (const nome of ['../fuori', 'raw/..\\fuori', '/foo', 'C:/foo', '', 'raw/a:stream']) {
  assert.equal((await bridge.authedFetch(fileURL(nome))).ok, false)
}
assert.equal((await bridge.authedFetch(fileURL('a') + '&percorso=b')).ok, false)
assert.equal((await bridge.authedFetch(fileURL('a'), { method: 'POST' })).ok, false)
assert.equal(chiamate.length, primaFile)

// Il clic usa il documento del plugin, non apre contenuto attivo nell'iframe.
let salvato, revocato
const urlOriginale = URL.revokeObjectURL
const timerOriginale = globalThis.setTimeout
globalThis.document = { createElement(tag) {
  assert.equal(tag, 'a')
  return { click() { salvato = { nome: this.download, blob: fetch(this.href).then(r => r.blob()) } } }
} }
URL.revokeObjectURL = url => { revocato = url; urlOriginale(url) }
globalThis.setTimeout = fn => fn()
try {
  risponde = async () => buono
  assert.equal(bridge.etichettaFile(), 'Scarica il file')
  assert.equal(await bridge.scarica(fileURL('raw/è + # %20.pdf')), '')
  assert.equal(salvato.nome, 'è + # %20.pdf')
  assert.deepEqual(Buffer.from(await (await salvato.blob).arrayBuffer()), Buffer.from([0,255]))
  assert.match(revocato, /^blob:/)
  await bridge.scarica(fileURL('raw/nota.html'))
  assert.equal(salvato.nome, 'nota.html.bin')
  cambiaLingua('en')
  assert.equal(bridge.etichettaFile(), 'Download file')
  salvato = null
  risponde = async () => ({ ok: false })
  assert.match(await bridge.scarica(fileURL('raw/missing.pdf')), /File unavailable/)
  assert.equal(salvato, null)
} finally {
  cambiaLingua('auto')
  delete globalThis.document
  URL.revokeObjectURL = urlOriginale
  globalThis.setTimeout = timerOriginale
}
// i link esterni della pagina (la firma in fondo): li apre il plugin, perche' nell'iframe sandbox un
// <a target="_blank"> e' muto (visto sul Bosgame il 31/12)
const primaFirma = apertiLink.length
assert.equal(await bridge.apriEsterno('https://rosmoscato.xyz'), true)
assert.equal(await bridge.apriEsterno('javascript:alert(1)'), false)
assert.equal(await bridge.apriEsterno('nota.md'), false)
assert.deepEqual(apertiLink.slice(primaFirma), ['https://rosmoscato.xyz/'],
  'la firma va a openExternalLink; altri protocolli e percorsi relativi restano chiusi')
const primaEsterna = chiamate.length
// fuori dal namespace del plugin: rifiutato, senza chiamata
r = await bridge.authedFetch('/api/sessions', {})
assert.equal(r.ok, false); assert.equal(r.status, 404)
assert.equal(chiamate.length, primaEsterna)

// Il selettore non scrive finché non viene confermata la cartella.
let scelta = { ok: true, folder: null }
ctx.files = { requestFolder: async () => scelta }
risponde = async percorso => percorso === '/pagina/integra' ? { ok: true, primo_avvio: true } :
  { ...STATO, configurazione: { primo_avvio: true, cartella: 'predefinita' } }
albero = vai(rendi(), 'Costellazione')
premi(albero, 'Ricarica'); await tick(); smonta(); rendi(); await tick()
assert.ok(testo(rendi()).includes('Prova con i dati dimostrativi'))
risponde = async percorso => percorso === '/pagina/integra' ? { ok: true, html: HTML } :
  percorso === '/stato' ? { ...STATO, configurazione: { ...STATO.configurazione, collezione: 'astronomy' } } : {ok:true,cartella:'demo'}
premi(rendi(), 'Prova con i dati dimostrativi'); await tick()
assert.ok(chiamate.some(c => c.percorso === '/impostazioni/demo'))
smonta(); rendi(); await tick(); assert.ok(iframe(rendi()))
vai(rendi(), 'Stato'); await tick()
assert.equal(tab(rendi(), 'Prova con i dati dimostrativi'), null)
const campoQmd = trova(rendi(), n => n.tipo === 'input' && n.props.defaultValue === 'astronomy')
assert.ok(campoQmd)
const formQmd = trova(rendi(), n => n.tipo === 'form')
await formQmd.props.onSubmit({preventDefault(){}, currentTarget:{elements:{collezione:{value:'astro_2'}}}})
assert.ok(chiamate.some(c => c.percorso === '/impostazioni/collezione' && c.opzioni.body.collezione === 'astro_2'))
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

// ---------- 10b. L'indice di ricerca dopo un aggiornamento: su conferma, con l'esito in arrivo ----------
const attesa = ms => new Promise(r => setTimeout(r, ms))
const attivato = { ...rapporto, indice: 'aggiorna', gettone_indice: 'i1' }
let indiceFinto = { ok: true, stato: 'in_corso' }
const aggiornaArchivio = async () => {
  scelta = { ok: true, folder: { path: 'D:/fonti' } }; premi(rendi(), 'Crea un nuovo Second Brain'); await tick()
  scelta = { ok: true, folder: { path: 'D:/archivi' } }; premi(rendi(), 'Scegli destinazione'); await tick()
  premi(rendi(), 'Aggiorna archivio'); await tick()
}
risponde = async percorso => percorso === '/brain/anteprima' ? aggiornamento : percorso === '/brain/aggiorna' ? attivato
  : percorso === '/brain/indice' ? { ok: true, stato: 'in_corso' } : percorso === '/indicizza' ? indiceFinto : STATO
await aggiornaArchivio()
let esitoVecchio
const rispondeIndice = risponde
risponde = percorso => percorso === '/indicizza' ? new Promise(resolve => { esitoVecchio = resolve }) : rispondeIndice(percorso)
assert.equal(tono(), 'warn', 'archivio modificato: indice da aggiornare prima della conferma')
risponde = rispondeIndice
visto = testo(rendi())
assert.ok(visto.includes('Archivio aggiornato') && visto.includes('indice di ricerca') && visto.includes('senza calcolare i vettori'),
  'archivio attivato: il rapporto propone l’aggiornamento dell’indice e dice che i vettori no')
assert.ok(tab(rendi(), 'Aggiorna l’indice di ricerca') && tab(rendi(), 'Non ora') && !tab(rendi(), 'Aggiungi a QMD e apri'),
  'archivio attivato: bottone per l’indice e Not now, nessuna attivazione')
const primaIndice = chiamate.length
premi(rendi(), 'Aggiorna l’indice di ricerca'); await tick()
assert.deepEqual(chiamate.slice(primaIndice).map(c => [c.percorso, c.opzioni.body]), [['/brain/indice', { gettone: 'i1' }]],
  'aggiornamento dell’indice: solo il gettone, e solo su conferma')
visto = testo(rendi())
assert.ok(visto.includes('Aggiorno l’indice di ricerca') && visto.includes('nuove: 1') && !tab(rendi(), 'Aggiorna l’indice di ricerca') && tab(rendi(), 'Non ora'),
  'mentre lavora: attesa dentro il rapporto, il bottone non c’è, Not now resta')
indiceFinto = { ok: true, stato: 'pronta', secondi: { update: 3 }, vettori: false }
await attesa(1600)
visto = testo(rendi())
assert.ok(visto.includes('Indice di ricerca aggiornato in 3 s') && !visto.includes('calcolali') && visto.includes('nuove: 1') && !tab(rendi(), 'Aggiorna l’indice di ricerca'),
  'indice aggiornato: esito con i secondi, rapporto conservato, nessun bottone')
assert.equal(tono(), 'good', 'fine lavoro: indice aggiornato senza vettori mancanti')
esitoVecchio({ ok: true, stato: 'errore' }); await tick()
assert.equal(tono(), 'good', 'un vecchio GET non prevale sul risultato del lavoro')
const dopoEsito = chiamate.length
await attesa(2200)
assert.equal(chiamate.length, dopoEsito, 'indice aggiornato: il controllo dello stato si ferma')
assert.ok(testi.get(ID).it.scelta.indiceAggiornato(3, true).includes('calcolali') && testi.get(ID).en.scelta.indiceAggiornato(3, true).includes('vectors'),
  'se mancano vettori l’esito lo dice, in italiano e in inglese')
premi(rendi(), 'Non ora'); await tick()

// L'indice non si aggiorna: detto in chiaro, il bottone non resta
indiceFinto = { ok: true, stato: 'in_corso' }
await aggiornaArchivio()
premi(rendi(), 'Aggiorna l’indice di ricerca'); await tick()
indiceFinto = { ok: true, stato: 'errore', errore: 'qmd è terminato con codice 2' }
await attesa(1600)
visto = testo(rendi())
assert.equal(tono(), 'bad', 'errore durante il lavoro')
assert.ok(visto.includes('Indice di ricerca non aggiornato') && visto.includes('codice 2') && !tab(rendi(), 'Aggiorna l’indice di ricerca') && tab(rendi(), 'Non ora'),
  'errore dell’indice: detto in chiaro, nessun bottone, Not ora per chiudere')
premi(rendi(), 'Non ora'); await tick()

// La raccolta QMD non c'è più: si può aggiungere di nuovo, con la conferma arrivata dall'errore
risponde = async percorso => percorso === '/brain/anteprima' ? aggiornamento : percorso === '/brain/aggiorna' ? attivato
  : percorso === '/brain/indice' ? { ok: false, errore: 'La raccolta QMD di questo archivio non c’è più: aggiungila di nuovo.', attiva: true, gettone: 'i2' }
  : percorso === '/brain/attiva' ? { ok: true, cartella: aggiornamento.cartella, collezione: 'brain-9' } : STATO
await aggiornaArchivio()
premi(rendi(), 'Aggiorna l’indice di ricerca'); await tick()
visto = testo(rendi())
assert.ok(visto.includes('non c’è più') && tab(rendi(), 'Aggiungi a QMD e apri') && !tab(rendi(), 'Aggiorna l’indice di ricerca'),
  'raccolta scomparsa: detto in chiaro e si può aggiungere di nuovo')
premi(rendi(), 'Aggiungi a QMD e apri'); await tick()
assert.deepEqual([chiamate.at(-2).percorso, chiamate.at(-2).opzioni.body], ['/brain/attiva', { gettone: 'i2' }], 'attivazione dopo l’aggiornamento: la conferma arrivata dal backend')
assert.ok(testo(rendi()).includes('Archivio aperto') && !testo(rendi()).includes('Indice di ricerca non aggiornato'), 'attivazione dopo l’aggiornamento: stesso esito della creazione, l’errore precedente sparisce')

// Archivio mai attivato: dopo l'aggiornamento si aggiunge a QMD, non si aggiorna nessun indice
risponde = async percorso => percorso === '/brain/anteprima' ? aggiornamento
  : percorso === '/brain/aggiorna' ? { ...rapporto, indice: 'attiva', gettone_indice: 'i3' } : STATO
await aggiornaArchivio()
visto = testo(rendi())
assert.ok(visto.includes('aggiungi questo archivio a QMD') && tab(rendi(), 'Aggiungi a QMD e apri') && !tab(rendi(), 'Aggiorna l’indice di ricerca'),
  'archivio mai attivato: si aggiunge a QMD, nessun aggiornamento di indice')
premi(rendi(), 'Non ora'); await tick()
assert.equal(testi.get(ID).en.scelta.aggiornaIndice, 'Update search index')

// Rifiuto temporaneo (indice occupato): rapporto e bottone restano, l'errore ha la sua etichetta
risponde = async percorso => percorso === '/brain/anteprima' ? aggiornamento : percorso === '/brain/aggiorna' ? attivato
  : percorso === '/brain/indice' ? { ok: false, errore: 'Indice occupato: riprova al termine.' } : STATO
await aggiornaArchivio()
premi(rendi(), 'Aggiorna l’indice di ricerca'); await tick()
visto = testo(rendi())
assert.ok(visto.includes('Indice di ricerca non aggiornato') && visto.includes('Indice occupato') && !visto.includes('Cartella non salvata')
  && visto.includes('nuove: 1') && tab(rendi(), 'Aggiorna l’indice di ricerca') && tab(rendi(), 'Non ora'),
  'rifiuto temporaneo: rapporto e bottone restano, l’errore ha la sua etichetta')
premi(rendi(), 'Non ora'); await tick()

// Attivazione rifiutata (mappa in costruzione): rapporto e bottone restano, si può riprovare
risponde = async percorso => percorso === '/brain/anteprima' ? aggiornamento
  : percorso === '/brain/aggiorna' ? { ...rapporto, indice: 'attiva', gettone_indice: 'i4' }
  : percorso === '/brain/attiva' ? { ok: false, errore: 'Mappa in costruzione: riprova al termine.' } : STATO
await aggiornaArchivio()
premi(rendi(), 'Aggiungi a QMD e apri'); await tick()
visto = testo(rendi())
assert.ok(visto.includes('Mappa in costruzione') && !visto.includes('Cartella non salvata') && visto.includes('nuove: 1') && tab(rendi(), 'Aggiungi a QMD e apri'),
  'attivazione rifiutata: rapporto e bottone restano, si può riprovare')
premi(rendi(), 'Non ora'); await tick()

// Rifiuto definitivo (conferma scaduta): l'errore resta, il bottone no, si va dalla dashboard
risponde = async percorso => percorso === '/brain/anteprima' ? aggiornamento : percorso === '/brain/aggiorna' ? attivato
  : percorso === '/brain/indice' ? { ok: false, errore: 'Conferma scaduta: ripeti la selezione.', definitiva: true } : STATO
await aggiornaArchivio()
premi(rendi(), 'Aggiorna l’indice di ricerca'); await tick()
visto = testo(rendi())
assert.ok(visto.includes('Indice di ricerca non aggiornato') && visto.includes('Conferma scaduta') && !tab(rendi(), 'Aggiorna l’indice di ricerca')
  && visto.includes('indice QMD dalla dashboard') && tab(rendi(), 'Non ora'),
  'rifiuto definitivo: l’errore resta, il bottone no, rimanda alla dashboard')
premi(rendi(), 'Non ora'); await tick()

// Attivazione definitiva rifiutata (archivio modificato): il bottone non resta
risponde = async percorso => percorso === '/brain/anteprima' ? aggiornamento
  : percorso === '/brain/aggiorna' ? { ...rapporto, indice: 'attiva', gettone_indice: 'i5' }
  : percorso === '/brain/attiva' ? { ok: false, errore: 'Attivazione non completata. Archivio conservato. ValueError', definitiva: true } : STATO
await aggiornaArchivio()
premi(rendi(), 'Aggiungi a QMD e apri'); await tick()
assert.ok(testo(rendi()).includes('Archivio conservato') && !tab(rendi(), 'Aggiungi a QMD e apri') && tab(rendi(), 'Non ora'),
  'attivazione definitiva rifiutata: detto in chiaro, il bottone non resta')
premi(rendi(), 'Non ora'); await tick()

// Simula i secondi di polling: servizio ricaricato al primo controllo o timeout.
risponde = rispondeIndice
const toniFallimento = {}
for (const [stato, messaggio] of [['ferma', 'servizio è stato ricaricato'], ['in_corso', 'sta impiegando troppo']]) {
  indiceFinto = { ok: true, stato }
  await aggiornaArchivio()
  tono() // monta la spia prima di avviare il lavoro
  const coda = []
  try {
    globalThis.setTimeout = fn => coda.push(fn)
    premi(rendi(), 'Aggiorna l’indice di ricerca'); await tick()
    assert.equal(tono(), 'warn')
    let controlli = 0
    while (coda.length && controlli < 1000) {
      await coda.shift()()
      controlli++
    }
    assert.equal(coda.length, 0, 'il polling termina')
    assert.ok(stato === 'ferma' ? controlli === 1 : controlli >= 900)
  } finally {
    globalThis.setTimeout = timerOriginale
  }
  visto = testo(rendi())
  assert.ok(visto.includes(messaggio) && !tab(rendi(), 'Aggiorna l’indice di ricerca') && !visto.includes('Aggiorno l’indice'), messaggio)
  toniFallimento[stato === 'ferma' ? 'ferma' : 'timeout'] = tono()
  premi(rendi(), 'Non ora'); await tick()
}
assert.deepEqual(toniFallimento, { ferma: 'bad', timeout: 'bad' })

// Una nuova registrazione dell host (ricarica) ferma il controllo periodico
risponde = async percorso => percorso === '/brain/anteprima' ? aggiornamento : percorso === '/brain/aggiorna' ? attivato
  : percorso === '/brain/indice' ? { ok: true, stato: 'in_corso' } : percorso === '/indicizza' ? indiceFinto : STATO
indiceFinto = { ok: true, stato: 'in_corso' }
await aggiornaArchivio()
premi(rendi(), 'Aggiorna l’indice di ricerca'); await tick()
plugin.register(ctx)
const dopoRegister = chiamate.length
await attesa(2200)
assert.ok(chiamate.slice(dopoRegister).every(c => c.percorso !== '/indicizza'), 'una nuova registrazione ferma il controllo periodico')
albero = vai(rendi(), 'Stato'); await tick()          // la registrazione riporta sulla scheda Costellazione, come fa l'app

// L'esito senza secondi non stampa "undefined" e il paragrafo non invita più ad aggiornare
risponde = async percorso => percorso === '/brain/anteprima' ? aggiornamento : percorso === '/brain/aggiorna' ? attivato
  : percorso === '/brain/indice' ? { ok: true, stato: 'in_corso' } : percorso === '/indicizza' ? indiceFinto : STATO
indiceFinto = { ok: true, stato: 'pronta', secondi: null }
await aggiornaArchivio()
premi(rendi(), 'Aggiorna l’indice di ricerca'); await tick()
await attesa(1600)
visto = testo(rendi())
assert.ok(visto.includes('Indice di ricerca aggiornato') && !visto.includes('undefined') && !tab(rendi(), 'Aggiorna l’indice di ricerca')
  && !visto.includes('aggiorna l’indice di ricerca:'),
  'esito senza secondi: nessun "undefined", e il paragrafo non invita più ad aggiornare')
premi(rendi(), 'Non ora'); await tick()

// 'Non ora' mentre lavora: nessun'altra lettura dello stato dell'indice
indiceFinto = { ok: true, stato: 'in_corso' }
await aggiornaArchivio()
premi(rendi(), 'Aggiorna l’indice di ricerca'); await tick()
await attesa(1600)
premi(rendi(), 'Non ora'); await tick()
const dopoChiusura = chiamate.length
await attesa(2200)
assert.ok(chiamate.slice(dopoChiusura).every(c => c.percorso !== '/indicizza') && !testo(rendi()).includes('indice di ricerca'),
  'chiuso con Non ora mentre lavora: il controllo periodico si ferma')
// Un controllo in corso quando l'host scarica il plugin: lo smontaggio è nella sezione Pulizia
await aggiornaArchivio()
premi(rendi(), 'Aggiorna l’indice di ricerca'); await tick()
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
await attesa(1100)                                  // la lettura dello stato dell'indice parte e resta in volo
const letture = chiamate.length
assert.deepEqual(chiamate.slice(-3).map(c => c.percorso), ['/stato', '/pagina/integra', '/indicizza'])
for (const fn of dispose) fn()                     // l'host scarica il plugin (disable, reload)
assert.equal(ascoltoLingua.size, 0, 'dispose scollega anche la lingua')
assert.equal(area('palette').length, 0)
assert.equal(area('routes').length, 0, 'le contribuzioni sono tolte')
assert.equal(area('statusBar.right').length, 0, 'rimossa anche la spia')
for (const fn of ascoltoLingua) fn()
assert.equal(area('statusBar.right').length, 0, 'un cambio di lingua non ricrea la spia dopo il dispose')
assert.equal(window.__COSTELLAZIONE_TRASPORTO__, undefined, 'il bridge è rimosso da window')
coda.forEach(({ percorso, r: risolvi }) => risolvi(percorso === '/pagina/integra' ? { ok: true, html: HTML } : STATO))
await tick()                                       // le due letture in corso arrivano dopo il dispose
albero = renderizza(renderPagina())
assert.ok(testo(albero).includes('Preparo la costellazione') && iframe(albero) === null, 'la pagina è azzerata e la risposta tardiva non si applica')
assert.equal(chiamate.length, letture, 'nessuna lettura dopo il dispose')
await attesa(2200)
assert.equal(chiamate.length, letture, 'dopo il dispose non riparte nemmeno il controllo periodico dell’indice')
premi(albero, 'Stato')                             // qui la vista dello stato si rimonta solo per guardarlo: la sua lettura resta in sospeso
albero = renderizza(renderPagina())
assert.ok(testo(albero).includes('Leggo lo stato') && !testo(albero).includes('C:/Users/esempio/second-brain') && !testo(albero).includes('costellazione.toml'),
  'lo stato è azzerato e la sua risposta tardiva non si applica')

// ---------- 12. La pagina statica: link-bottone, copia indirizzo, esporta, esiti, lingua ----------
const URL_PAGINA = 'http://localhost:8180/costellazione.html'
const integraConUrl = async percorso => (percorso === '/pagina/integra'
  ? { ok: true, html: HTML, pagina_url: URL_PAGINA } : percorso === '/stato' ? STATO : {})
const linkBrowser = () => tab(albero, 'Apri nel browser')
const testiStato = a => tutti(a, n => n.props?.role === 'status').map(n => testo(n.figli)).join(' | ')
const descNavigator = Object.getOwnPropertyDescriptor(globalThis, 'navigator')
try {
  Object.defineProperty(globalThis, 'navigator', { value: {}, configurable: true, writable: true })
  plugin.register(ctx)
  risponde = integraConUrl
  smonta(); rendi(); await tick(); albero = rendi()
  assert.ok(linkBrowser(), 'con pagina_url c’è il bottone «Apri nel browser»')
  // «Apri nel browser»: prima l'SDK (openExternalLink), poi ctx.openExternal, poi window.open.
  apertiLink.length = 0; aperti.length = 0
  premi(albero, 'Apri nel browser'); await tick(); albero = rendi()
  assert.deepEqual(apertiLink, [URL_PAGINA], 'con l’SDK si usa openExternalLink con l’indirizzo configurato')
  assert.deepEqual(aperti, [], 'l’SDK basta: ctx.openExternal non serve')
  // Hermes Desktop 1.0.8 non espone ctx.openExternal: non cambia nulla
  smonta(); plugin.register(contesto({ openExternal: undefined, storage: memoria }))
  risponde = integraConUrl; smonta(); rendi(); await tick(); albero = rendi()
  apertiLink.length = 0
  premi(albero, 'Apri nel browser'); await tick(); albero = rendi()
  assert.deepEqual(apertiLink, [URL_PAGINA], 'senza ctx.openExternal apre comunque con l’SDK')
  assert.ok(!testiStato(albero).includes('Non sono riuscito ad aprire il browser'), 'aperto: nessun errore')
  // Un SDK che esporta openExternalLink vuota (per esempio una versione che la ritira): niente SyntaxError
  // all'import, e il plugin chiede all'host con ctx.openExternal (non un <a target="_blank"> in Electron)
  let pluginSenzaLink
  const collegamento = SDK.openExternalLink
  SDK.openExternalLink = undefined
  try {
    pluginSenzaLink = (await import(modulo(sorgente
      .replace(`'@hermes/plugin-sdk'`, JSON.stringify(sdkLinkVuoto))
      .replace(`'react/jsx-runtime'`, JSON.stringify(jsxUrl))
      .replace(`from 'react'`, `from ${JSON.stringify(reactUrl)}`)))).default
  } finally {
    SDK.openExternalLink = collegamento
  }
  assert.notStrictEqual(pluginSenzaLink, plugin, 'senza openExternalLink il plugin si carica lo stesso, come istanza nuova')
  pluginSenzaLink.register(contesto({ storage: memoria }))
  risponde = integraConUrl; smonta(); rendi(); await tick(); albero = rendi()
  const finestre = []
  globalThis.window.open = (...args) => { finestre.push(args) }
  aperti.length = 0
  premi(albero, 'Apri nel browser'); await tick(); albero = rendi()
  assert.deepEqual([aperti, finestre], [[URL_PAGINA], []], 'senza openExternalLink: l’indirizzo va a ctx.openExternal, non a window.open')
  esitoApertura = false
  premi(albero, 'Apri nel browser'); await tick(); albero = rendi()
  assert.ok(testiStato(albero).includes('Non sono riuscito ad aprire il browser: usa Copia indirizzo'),
    'se l’host non apre il browser, lo dice e rimanda a Copia indirizzo')
  esitoApertura = true
  // Né SDK né ctx.openExternal (per esempio la Webapp): il browser lo apre window.open
  try {
    smonta(); pluginSenzaLink.register(contesto({ openExternal: undefined, storage: memoria }))
    risponde = integraConUrl; smonta(); rendi(); await tick(); albero = rendi()
    premi(albero, 'Apri nel browser'); await tick(); albero = rendi()
    assert.deepEqual(finestre, [[URL_PAGINA, '_blank', 'noopener']], 'senza SDK e senza ctx.openExternal: window.open')
    assert.ok(!testiStato(albero).includes('Non sono riuscito ad aprire il browser'), 'aperto con window.open: nessun errore')
  } finally {
    delete globalThis.window.open
  }
  smonta(); plugin.register(ctx)
  risponde = integraConUrl; smonta(); rendi(); await tick(); albero = rendi()
  assert.ok(tab(albero, 'Copia indirizzo'), 'accanto: Copia indirizzo')
  assert.ok(tab(albero, 'Esporta pagina'), 'e Esporta pagina')

  // Copia indirizzo: clipboard, con esito «Indirizzo copiato»
  let appunti = null
  Object.defineProperty(globalThis, 'navigator', { value: { clipboard: { writeText: async t => { appunti = t } } }, configurable: true, writable: true })
  premi(albero, 'Copia indirizzo'); await tick(); albero = rendi()
  assert.equal(appunti, URL_PAGINA, 'Copia indirizzo scrive l’indirizzo negli appunti')
  assert.ok(testiStato(albero).includes('Indirizzo copiato'), 'l’esito della copia è in una riga role=status')

  // Esporta pagina: disabilitato mentre lavora, poi l'esito con percorso e KB
  let risolviEsporta
  const rispondeConUrl = integraConUrl
  risponde = percorso => percorso === '/pagina/esporta' ? new Promise(r => { risolviEsporta = r }) : rispondeConUrl(percorso)
  premi(albero, 'Esporta pagina')
  albero = rendi()
  assert.equal(chiamate.at(-1).percorso, '/pagina/esporta')
  assert.equal(chiamate.at(-1).opzioni.method, 'POST')
  assert.equal(trova(albero, n => n.tipo === 'Button' && testo(n.figli) === 'Esporta pagina').props.disabled, true,
    'mentre esporta il bottone è disabilitato')
  risolviEsporta({ ok: true, percorso: 'C:/note/output/costellazione.html', bytes: 5120 })
  await tick(); albero = rendi()
  assert.ok(testiStato(albero).includes('Pagina aggiornata: C:/note/output/costellazione.html (5.0 KB)'),
    'esito riuscito con percorso e dimensione in KB')
  assert.equal(trova(albero, n => n.tipo === 'Button' && testo(n.figli) === 'Esporta pagina').props.disabled, false,
    'a lavoro finito il bottone torna attivo')

  // Errore del backend e del trasporto: detti in chiaro, senza disabilitare per sempre
  risponde = async percorso => percorso === '/pagina/esporta' ? { ok: false, errore: 'OSError: disco pieno' } : rispondeConUrl(percorso)
  premi(albero, 'Esporta pagina'); await tick(); albero = rendi()
  assert.ok(testiStato(albero).includes('Pagina non esportata') && testiStato(albero).includes('OSError: disco pieno'),
    'errore del backend riportato nella riga di stato')
  risponde = async percorso => { if (percorso === '/pagina/esporta') throw new Error('HTTP 500: Internal Server Error'); return rispondeConUrl(percorso) }
  premi(albero, 'Esporta pagina'); await tick(); albero = rendi()
  assert.ok(testiStato(albero).includes('Pagina non esportata') && testiStato(albero).includes('HTTP 500'),
    'errore del trasporto riportato nella riga di stato')

  // Lingua: i testi del gruppo e degli esiti cambiano
  lingua = 'en'
  for (const fn of ascoltoLingua) fn()
  albero = rendi()
  assert.ok(tab(albero, 'Open in browser'), 'inglese: Apri nel browser')
  assert.ok(tab(albero, 'Copy address'), 'inglese: Copia indirizzo')
  assert.ok(tab(albero, 'Export page'), 'inglese: Esporta pagina')
  assert.ok(testiStato(albero).includes('Page not exported'), 'inglese: errore dell’esportazione')
  appunti = null
  premi(albero, 'Copy address'); await tick(); albero = rendi()
  assert.equal(appunti, URL_PAGINA)
  assert.ok(testiStato(albero).includes('Address copied'), 'inglese: Indirizzo copiato')
  risponde = async percorso => percorso === '/pagina/esporta' ? { ok: true, percorso: 'C:/note/output/costellazione.html', bytes: 5120 } : rispondeConUrl(percorso)
  premi(albero, 'Export page'); await tick(); albero = rendi()
  assert.ok(testiStato(albero).includes('Page updated: C:/note/output/costellazione.html (5.0 KB)'), 'inglese: esito dell’esportazione')
  assert.equal(testi.get(ID).it.mappa.apriBrowser, 'Apri nel browser')
  assert.equal(testi.get(ID).en.mappa.apriBrowser, 'Open in browser')
  assert.equal(testi.get(ID).it.mappa.copiaIndirizzo, 'Copia indirizzo')
  assert.equal(testi.get(ID).en.mappa.copiaIndirizzo, 'Copy address')
  assert.equal(testi.get(ID).it.mappa.esportaPagina, 'Esporta pagina')
  assert.equal(testi.get(ID).en.mappa.esportaPagina, 'Export page')
  lingua = 'it'
  for (const fn of ascoltoLingua) fn()

  // Senza pagina_url: niente link né copia; Esporta pagina resta
  risponde = async percorso => percorso === '/pagina/integra' ? { ok: true, html: HTML } : {}
  plugin.register(ctx)
  smonta(); rendi(); await tick(); albero = rendi()
  assert.equal(tab(albero, 'Apri nel browser'), null,
    'senza pagina_url nessun link «Apri nel browser»')
  assert.equal(tab(albero, 'Copia indirizzo'), null, 'senza pagina_url nessun «Copia indirizzo»')
  assert.ok(tab(albero, 'Esporta pagina'), '«Esporta pagina» c’è anche senza pagina_url')
  smonta()

  // Un pagina_url non valido (da un file manomesso o da un backend vecchio) non diventa un link
  for (const cattivo of ['javascript:alert(1)', 'data:text/html,x', 'http://x" onmouseover="alert(1)', 'http://x<junk>', 'https://', 'file:///C:/x']) {
    risponde = async percorso => percorso === '/pagina/integra' ? { ok: true, html: HTML, pagina_url: cattivo } : {}
    plugin.register(ctx)
    smonta(); rendi(); await tick(); albero = rendi()
    assert.equal(tab(albero, 'Apri nel browser'), null,
      `pagina_url non valido (${cattivo}): nessun link`)
    assert.equal(tab(albero, 'Copia indirizzo'), null, `pagina_url non valido (${cattivo}): nessun «Copia indirizzo»`)
    assert.ok(tab(albero, 'Esporta pagina'), `pagina_url non valido (${cattivo}): «Esporta pagina» resta`)
    smonta()
  }
  risponde = async percorso => percorso === '/pagina/integra' ? { ok: true, html: HTML, pagina_url: 'HTTPS://Host.example/out.html' } : {}
  plugin.register(ctx)
  smonta(); rendi(); await tick(); albero = rendi()
  assert.ok(tab(albero, 'Apri nel browser'), 'schema in maiuscolo: il bottone compare')
  apertiLink.length = 0
  premi(albero, 'Apri nel browser'); await tick()
  assert.deepEqual(apertiLink, ['HTTPS://Host.example/out.html'], 'schema in maiuscolo: passa l’indirizzo a openExternalLink')
  smonta()
} finally {
  if (descNavigator) Object.defineProperty(globalThis, 'navigator', descNavigator)
  else delete globalThis.navigator
  lingua = 'it'
  for (const fn of ascoltoLingua) fn()
}

console.log('OK desktop: spia globale, download, palette, pagina grande in iframe, bridge verso ctx.rest, tab, stato da /stato, aggiornamento su richiesta, errori, Auto/IT/EN persistente, modello della mappa e dati invariati, pulizia, indice di ricerca dopo un aggiornamento, pagina statica (link, copia, esporta), apri nel browser (SDK, poi host, poi window.open)')
