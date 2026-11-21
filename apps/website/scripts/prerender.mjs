// Prerenders the public pages so they show their content before (and without) JavaScript (design system §0, §11):
// "/" into dist/index.html and "/login" into dist/login.html. Every other path is served dist/app.html, the empty
// client-rendered shell. Run after `vite build` and `vite build --ssr src/prerender/entry.tsx --outDir dist-ssr`.
import { readFile, rm, writeFile } from 'node:fs/promises';
import { fileURLToPath, pathToFileURL } from 'node:url';

const root = fileURLToPath(new URL('..', import.meta.url));
const dist = `${root}dist/`;
const ssr = `${root}dist-ssr/`;
const EMPTY_ROOT = '<div id="root"></div>';

const shell = await readFile(`${dist}index.html`, 'utf8');
if (!shell.includes(EMPTY_ROOT)) throw new Error(`dist/index.html has no ${EMPTY_ROOT}`);
// The shell serves many paths, so it must not claim to be "/".
const app = shell.replace(/\s*<link rel="canonical"[^>]*>/, '');

const { render } = await import(pathToFileURL(`${ssr}entry.js`).href);

function fill(page, path, html) {
  if (!html.includes('<h1') && !html.includes('<h2')) throw new Error(`The prerendered ${path} has no heading`);
  return page
    .replace(/\s*<noscript>[\s\S]*?<\/noscript>/, '')
    .replace(EMPTY_ROOT, `<div id="root" data-prerendered="${path}">${html}</div>`);
}

const home = await render('/');
const login = await render('/login');
await writeFile(`${dist}app.html`, app);
await writeFile(`${dist}index.html`, fill(shell, '/', home));
await writeFile(
  `${dist}login.html`,
  fill(app, '/login', login).replace(/<title>[^<]*<\/title>/, '<title>Log in · FinSaathi</title>'),
);
await rm(ssr, { recursive: true, force: true });
console.log(
  `prerendered / (${(home.length / 1024).toFixed(1)} kB) and /login (${(login.length / 1024).toFixed(1)} kB); ` +
    'wrote dist/app.html for every other path',
);
