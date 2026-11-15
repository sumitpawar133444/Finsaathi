// Serves dist/ the way the production nginx does (nginx.conf): gzip, "/" from the prerendered index.html, every
// other page from app.html, long caching for hashed assets, the same security headers, and /api proxied to the API.
// For Lighthouse and manual checks of a production build:  npm run build && npm run serve:dist
import { createReadStream, existsSync, statSync } from 'node:fs';
import { createServer, request } from 'node:http';
import { extname, join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createGzip } from 'node:zlib';

const dist = fileURLToPath(new URL('../dist/', import.meta.url));
const port = Number(process.env.PORT ?? 5182);
const api = new URL(process.env.SAATHI_API_URL ?? 'http://127.0.0.1:8200');

const TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.woff2': 'font/woff2',
  '.txt': 'text/plain; charset=utf-8',
  '.xml': 'application/xml',
};
const COMPRESS = new Set(['.html', '.js', '.css', '.json', '.svg', '.txt', '.xml']);
const CSP =
  "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' blob:; font-src 'self'; connect-src 'self'; object-src 'self' blob:; frame-src blob:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'";

function proxy(req, res) {
  const upstream = request(
    {
      hostname: api.hostname,
      port: api.port,
      method: req.method,
      path: req.url.replace(/^\/api/, '') || '/',
      headers: { ...req.headers, host: api.host },
    },
    (reply) => {
      res.writeHead(reply.statusCode ?? 502, reply.headers);
      reply.pipe(res);
    },
  );
  upstream.on('error', () => {
    res.writeHead(502, { 'content-type': 'application/json' });
    res.end('{"detail":"The API is not running."}');
  });
  req.pipe(upstream);
}

createServer((req, res) => {
  const path = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  if (path.startsWith('/api/')) return proxy(req, res);
  let file = normalize(join(dist, path));
  if (!file.startsWith(dist)) {
    res.writeHead(400).end();
    return;
  }
  if (path === '/' || !existsSync(file) || statSync(file).isDirectory()) {
    const page = join(dist, `${path.replace(/\/$/, '')}.html`);
    file = path === '/' ? join(dist, 'index.html') : existsSync(page) ? page : join(dist, 'app.html');
  }
  const type = extname(file);
  const headers = {
    'content-type': TYPES[type] ?? 'application/octet-stream',
    'cache-control': path.startsWith('/assets/') ? 'public, max-age=31536000, immutable' : 'no-cache',
    'content-security-policy': CSP,
    'x-content-type-options': 'nosniff',
    'referrer-policy': 'no-referrer',
  };
  const gzip = COMPRESS.has(type) && /\bgzip\b/.test(req.headers['accept-encoding'] ?? '');
  if (gzip) headers['content-encoding'] = 'gzip';
  res.writeHead(200, headers);
  const stream = createReadStream(file);
  (gzip ? stream.pipe(createGzip()) : stream).pipe(res);
}).listen(port, () => console.log(`dist on http://localhost:${port} (API ${api.origin})`));
