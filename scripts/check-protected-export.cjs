// Read-only Atlas-backed export proof. Credentials remain in private .env.local.
// Usage: node scripts/check-protected-export.cjs NODE BASELINE NEW_WORK_JSON
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const { loadEnvConfig } = require('../dashboard/node_modules/@next/env');
loadEnvConfig(path.resolve('dashboard'), false, { info() {}, error() {} });
const [nodeId, baseline, output] = process.argv.slice(2);
assert(/^esp32-(d01de2f4e9d4|7839a3f4e9d4|986aa3f4e9d4|3013a5f4e9d4)$/.test(nodeId));
assert(path.resolve(output).startsWith(path.resolve('work') + path.sep));
assert(!fs.existsSync(output), 'Preserve prior evidence; choose a new output file');
const metadata = JSON.parse(fs.readFileSync(path.join(baseline, 'metadata.json'), 'utf8'));
assert.equal(metadata.nodeId, nodeId);
const ids = new Set(metadata.recentIdsNewestFirst);
assert.equal(ids.size, 30);
const originals = new Map(fs.readFileSync(path.join(baseline, 'log.ndjson'), 'utf8')
  .split(/\r?\n/).filter(Boolean).map(line => { const row=JSON.parse(line); return [row.eventId,row]; }));
const snapshot = new Date(Date.now()-10000).toISOString();
const date = new Date(Date.now()+330*60000).toISOString().slice(0,10);
const evidence = { nodeId, source: 'Existing authenticated Atlas-backed daily export API; not an independent connector query', snapshot, date, pages: [], protectedRows: [] };
(async () => {
  try {
    const headers = {};
    if (process.env.EXPORT_JOB_SECRET) headers.Authorization = 'Bearer ' + process.env.EXPORT_JOB_SECRET;
    else {
      assert(process.env.DASHBOARD_PASSWORD);
      const payload = (Date.now()+3600000) + '.' + crypto.randomBytes(16).toString('hex');
      headers.Cookie = 'fleet_session=' + payload + '.' + crypto.createHmac('sha256', process.env.DASHBOARD_PASSWORD).update(payload).digest('hex');
    }
    let cursor = null, total, count = 0;
    const seen = new Set();
    do {
      const params = new URLSearchParams({ date, node: nodeId, snapshot });
      if (cursor) params.set('cursor', cursor);
      let page;
      for (let attempt=0; attempt<3; attempt++) {
        try {
          const response = await fetch('https://esp32-fleet-iot-project3.vercel.app/api/exports/day?' + params, { headers, redirect: 'error', signal: AbortSignal.timeout(25000) });
          assert.equal(response.status, 200);
          page = await response.json();
          break;
        } catch (error) { if (attempt===2) throw error; }
      }
      assert.equal(page.node, nodeId); assert.equal(page.snapshot, snapshot);
      if (total===undefined) total=page.total;
      const lines = page.csv ? page.csv.split('\r\n').filter(Boolean) : [];
      assert.equal(lines.length, page.rows);
      for (const line of lines) {
        const row = [...line.matchAll(/"((?:[^"]|"")*)"(?:,|$)/g)].map(m=>m[1].replaceAll('""','"'));
        assert.equal(row.length,20); assert.equal(row[4],nodeId); assert(!seen.has(row[5])); seen.add(row[5]);
        if (ids.has(row[5])) {
          const original=originals.get(row[5]); assert(original);
          for (const [index,key] of [[6,'kind'],[15,'version'],[16,'calibrationRevision'],[17,'bootId']]) assert.equal(row[index],String(original[key] || (key==='kind'?'sample':'')));
          for (const [index,value] of [[8,original.acceleration?.x],[9,original.acceleration?.y],[10,original.acceleration?.z],[12,original.value],[13,original.movementDelta],[14,original.sensitivity],[18,original.uptimeMs],[19,original.resetReason]]) {
            if (value===undefined) assert.equal(row[index],''); else { assert.notEqual(row[index],''); assert.equal(Number(row[index]),value); }
          }
          assert.equal(Number(row[7]),original.kind==='movement'?1:0);
          if (original.sampledAt) assert.equal(Date.parse(row[2]),original.sampledAt*1000);
          evidence.protectedRows.push(row);
        }
      }
      count+=page.rows; evidence.pages.push({rows:page.rows,more:Boolean(page.nextCursor)});
      cursor=page.nextCursor;
      assert(evidence.pages.length<=20);
    } while (cursor);
    assert.equal(count,total); assert.equal(evidence.protectedRows.length,30);
    assert([...ids].every(id=>evidence.protectedRows.some(row=>row[5]===id)));
    evidence.originalFieldsMatch=true;
    evidence.total=count; evidence.result='PASS: complete node/day snapshot, no duplicate IDs, thirty protected records each once with original local fields';
  } catch (error) { evidence.result='INCOMPLETE OR FAIL: '+error.name; evidence.errorCode=error.code||null; process.exitCode=1; }
  finally { evidence.completedEpoch=Date.now()/1000; fs.writeFileSync(output,JSON.stringify(evidence,null,2)); console.log(JSON.stringify({result:evidence.result,total:evidence.total,protectedRows:evidence.protectedRows.length})); }
})();
