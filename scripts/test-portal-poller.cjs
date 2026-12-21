// Exercise the actual embedded portal scheduler without driving a browser.
const {readFileSync} = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const source = readFileSync(require('node:path').join(__dirname, '../firmware/src/main.cpp'), 'utf8');
const code = source.split('// BEGIN PORTAL POLLER')[1].split('// END PORTAL POLLER')[0];
function fixture(hidden = false) {
  let sequence = 0, requests = [], timers = new Map(), listeners = {}, results = [];
  const document = {hidden, addEventListener: (name, fn) => {listeners[name] = fn;}};
  const window = {addEventListener: (name, fn) => {listeners[name] = fn;}};
  const context = vm.createContext({document, window, AbortController, Number, Error,
    setTimeout(fn, delay) {const id = ++sequence; timers.set(id, {fn, delay}); return id;},
    clearTimeout(id) {timers.delete(id);},
    fetch(path, {signal}) {
      return new Promise((resolve, reject) => {
        requests.push({path, signal, resolve, reject});
        signal.addEventListener('abort', () => reject(Object.assign(new Error('aborted'), {name: 'AbortError'})), {once:true});
      });
    }, callbacks: Object.fromEntries(['settings','status','logs','failure'].map(key => [key, value => results.push({key, value})]))
  });
  vm.runInContext(code + '\ncreatePortalPoller(callbacks);', context);
  async function settle() {for(let i = 0; i < 8; i++) await Promise.resolve();}
  return {requests, timers, results, listeners, document, settle,
    async tick() {assert.equal(timers.size, 1); const [id, timer] = timers.entries().next().value; timers.delete(id); timer.fn(); await settle();},
    async reply(index, ok = true, retry = null) {requests[index].resolve({ok, headers:{get:()=>retry}, json:async()=>({sample:true})}); await settle();},
    async visibility(hidden) {document.hidden = hidden; listeners.visibilitychange(); await settle();}
  };
}
(async () => {
  const f = fixture(true);
  assert.equal(f.timers.size, 0, 'hidden page must not start network requests');
  await f.visibility(false); await f.tick();
  assert.equal(f.requests[0].path, '/settings');
  assert.equal(f.timers.size, 0, 'no overlapping refresh while request is pending');
  await f.reply(0); assert.equal(f.requests[1].path, '/status');
  await f.reply(1); assert.equal(f.requests[2].path, '/logs?limit=10');
  await f.reply(2); assert.equal(f.timers.values().next().value.delay, 5000);
  await f.tick(); assert.equal(f.requests[3].path, '/status', 'settings loaded only once');
  await f.visibility(true);
  assert(f.requests[3].signal.aborted, 'hiding page cancels active fetch');
  assert.equal(f.timers.size, 0, 'hidden page does not reschedule');
  await f.visibility(false); await f.tick();
  await f.reply(4, false, '12');
  assert.equal(f.timers.values().next().value.delay, 12000, 'honor device backpressure');
  assert.equal(f.results.filter(x=>x.key==='failure').length, 1);
  await f.tick(); await f.reply(5, false, 'malformed');
  assert.equal(f.timers.values().next().value.delay, 5000, 'invalid retry header cannot create a busy loop');
  f.listeners.pagehide(); assert.equal(f.timers.size, 0);
  f.listeners.pageshow(); await f.tick();
  assert.equal(f.requests[6].path, '/status', 'cached page can resume');
  console.log('PASS: embedded portal polling visibility, cancellation, single-flight, bounded retries and page restoration');
})().catch(error => {console.error(error); process.exitCode = 1;});
