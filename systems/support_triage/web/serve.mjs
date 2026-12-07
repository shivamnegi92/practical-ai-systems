// Loopback-only, allowlisted static server. Never expose source/state files.
import http from 'node:http';
import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.dirname(fileURLToPath(import.meta.url));
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8' };
const server = http.createServer(async (req, res) => {
  try {
    if (req.method !== 'GET' && req.method !== 'HEAD') { res.writeHead(405); res.end(); return; }
    const url = decodeURIComponent((req.url || '/').split('?')[0]);
    const allowed = url === '/' || url === '/index.html' || url === '/style.css' || /^\/dist\/(app|main)\.js$/.test(url);
    if (!allowed) { res.writeHead(404); res.end('Not found'); return; }
    const file = path.resolve(ROOT, '.' + (url === '/' ? '/index.html' : url));
    const real = await fs.realpath(file);
    if (!real.startsWith(ROOT + path.sep)) { res.writeHead(403); res.end(); return; }
    const data = await fs.readFile(real);
    res.writeHead(200, { 'Content-Type': MIME[path.extname(real)] || 'application/octet-stream',
      'X-Content-Type-Options': 'nosniff', 'Cache-Control': 'no-store',
      'Content-Security-Policy': "default-src 'self'; connect-src 'none'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'" });
    res.end(req.method === 'HEAD' ? undefined : data);
  } catch (error) { res.writeHead(error instanceof URIError ? 400 : 404); res.end('Not found'); }
});
server.listen(Number(process.env.PORT ?? 4173), '127.0.0.1', () => {
  console.log(`Serving on http://127.0.0.1:${server.address().port}`);
});
