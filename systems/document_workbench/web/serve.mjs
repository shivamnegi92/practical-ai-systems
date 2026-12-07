// Loopback-only development server. Never serves input files or arbitrary paths.
import http from 'node:http';
import fs from 'node:fs';

const PORT = Number(process.env.PORT) || 4173;
const allowed = new Map([
  ['/', ['index.html', 'text/html; charset=utf-8']],
  ['/index.html', ['index.html', 'text/html; charset=utf-8']],
  ['/dist/app.js', ['dist/app.js', 'text/javascript; charset=utf-8']],
  ['/dist/main.js', ['dist/main.js', 'text/javascript; charset=utf-8']],
]);
const server = http.createServer((req, res) => {
  const entry = allowed.get((req.url || '/').split('?')[0]);
  if (!entry || !['GET', 'HEAD'].includes(req.method || '')) {
    res.writeHead(404); res.end('Not found'); return;
  }
  fs.readFile(new URL(entry[0], import.meta.url), (error, data) => {
    if (error) { res.writeHead(404); res.end('Not found'); return; }
    res.writeHead(200, { 'Content-Type': entry[1], 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff' });
    res.end(req.method === 'HEAD' ? undefined : data);
  });
});
server.listen(PORT, '127.0.0.1', () => console.log(`Serving on http://127.0.0.1:${PORT}`));
