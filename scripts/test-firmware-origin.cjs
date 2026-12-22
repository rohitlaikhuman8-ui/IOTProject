const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { createRequire } = require('node:module');
const { createHash } = require('node:crypto');
const source = path.resolve(__dirname, '../dashboard/app/v1/firmware/route.ts');
const requireAtRoute = createRequire(source);
const ts = requireAtRoute('typescript');
const compiled = ts.transpileModule(fs.readFileSync(source, 'utf8'), {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
}).outputText;
const moduleResult = { exports: {} };
new Function('require', 'exports', 'module', compiled)(requireAtRoute, moduleResult.exports, moduleResult);
const { GET } = moduleResult.exports;
const originalFetch = global.fetch;
const originalAcceptanceRef = process.env.OTA_ACCEPTANCE_REF;
const bytes = Buffer.from('representative firmware bytes');
const commit = 'a'.repeat(40);
const hash = createHash('sha256').update(bytes).digest('hex');
const reference = { version: commit, sha256: hash, size: bytes.length };
const base = 'https://github.com/rohitlaikhuman8-ui/IOTProject/releases/download';
const manifest = { ...reference, board: 'esp32dev', storageSchema: 2,
  url: `${base}/fleet-${commit}/esp32dev-${commit}.bin` };
const request = query => new Request('https://fleet.example/v1/firmware' + (query ? '?' + new URLSearchParams(query) : ''));
(async () => {
  try {
    global.fetch = async () => { throw new Error('Must reject before fetching'); };
    assert.equal((await GET(request({ version: '../../private' }))).status, 400);
    const query = { fixtureNode:'esp32-d01de2f4e9d4', fixtureCase:'success', fixtureSet:'v18' };
    delete process.env.OTA_ACCEPTANCE_REF;
    assert.equal((await GET(request(query))).status, 404, 'Acceptance must be off by default');
    process.env.OTA_ACCEPTANCE_REF = 'c'.repeat(40);
    for (const invalid of [{...query,fixtureNode:'../../private'}, {...query,fixtureCase:'unknown'},
                           {...query,fixtureSet:'v16'}, {...query,version:commit}]) {
      assert.equal((await GET(request(invalid))).status, 400);
    }
    const target = new URL('https://esp32-fleet-iot-project3.vercel.app/v1/firmware');
    target.search = new URLSearchParams(reference).toString();
    const fixture = { ...manifest, url:target.toString(), benchFixture:true, targetNodeId:query.fixtureNode };
    global.fetch = async (url, options) => {
      assert.equal(String(url), `https://raw.githubusercontent.com/rohitlaikhuman8-ui/IOTProject/${'c'.repeat(40)}/docs/ota/v18/${query.fixtureNode}/success.json`);
      assert.equal(options.redirect, 'error');
      return Response.json(fixture);
    };
    const fixtureReply = await GET(request(query));
    assert.equal(fixtureReply.status, 200);
    assert.equal(fixtureReply.headers.get('X-OTA-Acceptance-Ref'), 'c'.repeat(40));
    assert.equal(fixtureReply.headers.get('Cache-Control'), 'no-store');
    assert.deepEqual(await fixtureReply.json(), fixture);
    for (const invalid of [{...fixture,targetNodeId:'esp32-3013a5f4e9d4'},
                           {...fixture,url:'http://127.0.0.1/private'}, {...fixture,benchFixture:false}, {...fixture,size:0}]) {
      global.fetch = async () => Response.json(invalid);
      assert.equal((await GET(request(query))).status, 502);
    }
    global.fetch = async () => new Response('x', {headers:{'Content-Length':'2048'}});
    assert.equal((await GET(request(query))).status, 502);
    global.fetch = async url => {
      assert.ok(String(url).startsWith(base + '/firmware-latest/manifest.json?poll='));
      return Response.json(manifest);
    };
    const result = await GET(request());
    assert.equal(result.status, 200);
    const advertised = await result.json();
    assert.equal(new URL(advertised.url).origin, 'https://fleet.example');
    assert.equal(advertised.sha256, hash);
    global.fetch = async () => Response.json({ ...manifest, url: 'http://127.0.0.1/private' });
    assert.equal((await GET(request())).status, 502);
    global.fetch = async () => new Response('x', { headers: { 'Content-Length': '9999999' } });
    assert.equal((await GET(request())).status, 502);
    global.fetch = async url => { assert.equal(url, manifest.url); return new Response(bytes); };
    const binary = await GET(request(reference));
    assert.equal(binary.status, 200);
    assert.deepEqual(Buffer.from(await binary.arrayBuffer()), bytes);
    assert.match(binary.headers.get('Cache-Control'), /immutable/);
    assert.equal((await GET(request({ ...reference, sha256: 'b'.repeat(64) }))).status, 502);
    assert.equal((await GET(request({ ...reference, size: bytes.length - 1 }))).status, 502);
    console.log('Firmware origin: default-off/pinned/node-bound fixtures, invalid references, fixed origins, size/hash bounds and binary delivery passed.');
  } finally {
    global.fetch = originalFetch;
    if (originalAcceptanceRef === undefined) delete process.env.OTA_ACCEPTANCE_REF;
    else process.env.OTA_ACCEPTANCE_REF = originalAcceptanceRef;
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
