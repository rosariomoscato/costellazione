// Esegue la scheda con un flusso SSE controllato, incluso UTF-8 spezzato tra due letture.
const assert = require('node:assert/strict');
let pagina, input, controller, indice = 0;
const stati = [], richieste = [];
global.window = {__HERMES_PLUGINS__: {register: (_, p) => pagina = p}, __HERMES_PLUGIN_SDK__: {
  React: {createElement: (_, props) => {if (props?.placeholder === 'Fammi una domanda') input = props;}},
  hooks: {useEffect() {}, useState(v) {const i = indice++; if (!(i in stati)) stati[i] = v; return [stati[i], x => stati[i] = x];}},
  fetchJSON: async () => ({ok:true}), authedFetch: async (url) => {
    richieste.push(url);return new Response(new ReadableStream({start(c){controller=c;}}));
  }
}};
require('../dashboard/dist/index.js');
const tick = () => new Promise(resolve => setImmediate(resolve));
function invia() {indice=0; pagina();input.onChange({target:{value:'domanda'}}); indice=0;pagina();input.onKeyDown({key:'Enter'});}
(async () => {
  invia(); await tick();assert.deepEqual(richieste,['/api/plugins/costellazione/pagina/chiedi']);
  const enc = new TextEncoder();
  const frame = (tipo, data) => `event: ${tipo}\r\ndata: ${JSON.stringify(data)}\r\n\r\n`;
  for(const byte of enc.encode(frame('passaggi',{citazioni:[{n:1,titolo:'A'}],tempo_recupero:1})+frame('pezzo',{t:'È'}))) controller.enqueue(Uint8Array.of(byte));
  await tick();assert.equal(stati[4].risposta,'È');assert.equal(stati[5],true);
  controller.enqueue(enc.encode(frame('pezzo',{t:' qui [1]'})+frame('fine',{modello:'test'})));controller.close();await tick();
  assert.equal(stati[4].risposta,'È qui [1]');assert.equal(stati[4].fonti[0].titolo,'A');assert.equal(stati[5],false);
  invia();controller.close();await tick();assert.equal(stati[4].ok,false);
  invia();controller.enqueue(enc.encode(frame('senza_contesto',{risposta:'Non coperto'})+frame('fine',{})));controller.close();await tick();assert.equal(stati[4].risposta,'Non coperto');
  console.log('OK scheda: frammenti, UTF-8, citazioni, interruzione, senza contesto');
})().catch(e=>{console.error(e);process.exitCode=1;});
