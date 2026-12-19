'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const stage = require('./stage.cjs');
const corpus = process.env.IOS_STAGE_TEST_INPUT ? JSON.parse(process.env.IOS_STAGE_TEST_INPUT) : null;
const source = path.resolve(__dirname, '../..');
const disk = (name) => fs.readFileSync(path.join(source, name));
const read = corpus ? (name) => Buffer.from(corpus[name], 'base64') : disk;

test('build excludes unrelated files and preserves runtime bytes', () => {
  const actual = stage.buildPayload(read);
  assert.deepEqual([...actual.keys()].sort(), [...stage.ALLOWLIST, '.nojekyll'].sort());
  for (const name of stage.ALLOWLIST) assert.deepEqual(actual.get(name), read(name));
  assert.equal(actual.get('.nojekyll').length, 0);
});

test('build rejects an offline dependency outside the allowlist', () => {
  assert.throws(() => stage.buildPayload(name => name === stage.WORKER
    ? Buffer.from(read(name).toString().replace(/(ASSETS\s*=\s*)\[/, '$1["./outside-fixture.js",'))
    : read(name)), /outside-fixture/);
});

test('staged entry, install manifest, worker and all listed assets serve from a nested preview path', async () => {
  const payload = stage.buildPayload(read);
  const prefix = '/isolated-preview/';
  const server = http.createServer((req, res) => {
    const requested = new URL(req.url, 'http://localhost').pathname;
    const file = requested.startsWith(prefix) ? requested.slice(prefix.length) || 'index.html' : null;
    const data = payload.get(file);
    if (data === undefined) return res.writeHead(404).end();
    res.writeHead(200, { 'Content-Type': file.endsWith('.html') ? 'text/html' : file.endsWith('.json') ? 'application/json' : file.endsWith('.js') ? 'text/javascript' : 'application/octet-stream' }).end(data);
  });
  await new Promise(resolve => server.listen(0,'127.0.0.1',resolve));
  try {
    const base = 'http://127.0.0.1:'+server.address().port;
    const entry = await fetch(base + prefix);
    assert.equal(entry.status, 200);
    assert.match(await entry.text(), /<html\b/i);
    const manifest = await (await fetch(base+prefix+'manifest.json')).json();
    assert.equal(manifest.display, 'standalone');
    assert.ok(new URL(manifest.start_url, base+prefix).pathname.startsWith(prefix));
    for (const name of stage.ALLOWLIST) {
      const response = await fetch(base + prefix + name);
      assert.equal(response.status, 200, name);
      assert.deepEqual(Buffer.from(await response.arrayBuffer()), read(name));
    }
    const rejected = await fetch(base + prefix + 'README.md');
    assert.equal(rejected.status, 404);
    await rejected.arrayBuffer();
  } finally { await new Promise(resolve => server.close(resolve)); }
});
