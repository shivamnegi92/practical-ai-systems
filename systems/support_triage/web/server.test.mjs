import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import http from 'node:http';
import fs from 'node:fs/promises';

function request(port, path) {
  return new Promise((resolve, reject) => {
    const req = http.get({ host: '127.0.0.1', port, path }, res => {
      let body = ''; res.on('data', chunk => body += chunk); res.on('end', () => resolve({ status: res.statusCode, body }));
    }); req.on('error', reject);
  });
}
test('static server contains encoded, raw and malformed traversal', async () => {
  const child = spawn(process.execPath, ['serve.mjs'], { env: { ...process.env, PORT: '0' }, stdio: ['ignore', 'pipe', 'pipe'] });
  try {
    const [message] = await once(child.stdout, 'data');
    const port = Number(String(message).match(/:(\d+)/)?.[1]);
    assert.ok(port > 0, 'server must report its actual ephemeral port');
    assert.equal((await request(port, '/')).status, 200);
    for (const path of ['/../app.py', '/%2e%2e/app.py', '/%2e%2e%2fapp.py', '/%ZZ', '/src/main.ts', '/package-lock.json', '/dist/../../app.py']) {
      assert.notEqual((await request(port, path)).status, 200, path);
    }
  } finally { child.kill(); await once(child, 'exit'); }
});
test('desk exposes accessible workflow, local-only resources and no untrusted HTML sinks', async () => {
  const html = await fs.readFile('index.html', 'utf8');
  const main = await fs.readFile('src/main.ts', 'utf8');
  for (const id of ['import-form', 'ticket-json', 'ticket-file', 'backup-file', 'tickets', 'status', 'error', 'export-json', 'export-csv', 'clear'])
    assert.ok(html.includes(`id="${id}"`), id);
  assert.match(html, /role="alert"/);
  assert.match(html, /role="status"/);
  assert.match(html, /not an SLM/);
  assert.doesNotMatch(html, /(?:src|href)="https?:/);
  assert.doesNotMatch(main, /innerHTML|outerHTML|insertAdjacentHTML|document\.write/);
  assert.match(main, /confirm\(/);
  assert.match(main, /textContent/);
});
