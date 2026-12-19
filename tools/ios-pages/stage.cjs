'use strict';
const fs = require('node:fs');
const path = require('node:path');
const WORKER = "sw.js";
const ALLOWLIST = Object.freeze([
  "index.html",
  "manifest.json",
  "explapp-base.v1.css",
  "sw.js",
  "icon-192.svg",
  "icon-512.svg",
  "explapp-ios.v1.css",
  "catalog.js",
  "stations.js",
  "streams.v1.json"
]);
const permitted = new Set(ALLOWLIST);
const virtualRoot = new URL('https://preview.invalid/ios-app/');
function checkLocal(value, context) {
  if (!value || value.startsWith('#') || /^data:/i.test(value)) return;
  const url = new URL(value, virtualRoot);
  if (url.origin !== virtualRoot.origin || !url.pathname.startsWith(virtualRoot.pathname)) {
    throw new Error(context + ' points outside the preview: ' + value);
  }
  const name = decodeURIComponent(url.pathname.slice(virtualRoot.pathname.length)) || 'index.html';
  if (!permitted.has(name)) throw new Error(context + ' references an unlisted file: ' + name);
}
function buildPayload(read) {
  const files = new Map(ALLOWLIST.map(name => [name, read(name)]));
  const html = files.get('index.html').toString('utf8');
  const manifest = JSON.parse(files.get('manifest.json').toString('utf8'));
  if (manifest.display !== 'standalone' || !manifest.start_url) throw new Error('Invalid preview manifest');
  checkLocal(manifest.start_url, 'manifest start URL');
  if (manifest.scope) checkLocal(manifest.scope, 'manifest scope');
  for (const icon of manifest.icons ?? []) checkLocal(icon.src, 'manifest icon');
  for (const m of html.matchAll(/<(?:script|link)\b[^>]*?\b(?:src|href)=["']([^"']+)["']/gi)) checkLocal(m[1], 'HTML asset');
  const registrations = [...html.matchAll(/serviceWorker\.register\(\s*['"]([^'"]+)['"]/g)];
  if (registrations.length !== 1 || registrations[0][1].replace(/^\.\//, '') !== WORKER) {
    throw new Error('Unexpected service-worker registration');
  }
  const worker = files.get(WORKER).toString('utf8');
  const entries = worker.match(/\bconst ASSETS\s*=\s*\[([\s\S]*?)\]/)?.[1];
  if (!entries || !worker.includes('addAll(ASSETS)')) throw new Error('Cannot verify offline assets');
  for (const m of entries.matchAll(/['"]([^'"]+)['"]/g)) checkLocal(m[1], 'offline asset');
  files.set('.nojekyll', Buffer.alloc(0));
  return files;
}
function stage(destination) {
  if (!destination) throw new Error('Usage: node tools/ios-pages/stage.cjs <new-directory-outside-checkout>');
  const root = fs.realpathSync(path.resolve(__dirname, '../..'));
  const requested = path.resolve(destination);
  const output = path.join(fs.realpathSync(path.dirname(requested)), path.basename(requested));
  const relative = path.relative(root, output);
  if (!(relative === '..' || relative.startsWith('..' + path.sep) || path.isAbsolute(relative))) {
    throw new Error('Destination must be outside the source checkout');
  }
  const payload = buildPayload(name => {
    const file = path.join(root, name);
    if (fs.realpathSync(file) !== file || !fs.lstatSync(file).isFile()) {
      throw new Error('Source must be a regular file, not a symlink: ' + name);
    }
    return fs.readFileSync(file);
  });
  // mkdir without recursive fails if the destination already exists, including symlinks.
  fs.mkdirSync(output);
  try {
    for (const [name, data] of payload) fs.writeFileSync(path.join(output, name), data, { flag: 'wx' });
  } catch (error) {
    fs.rmSync(output, { recursive: true, force: true });
    throw error;
  }
  return output;
}
module.exports = { buildPayload, stage, WORKER, ALLOWLIST };
if (require.main === module) {
  try { console.log(stage(process.argv[2])); }
  catch (error) { console.error(error.message); process.exitCode = 1; }
}
