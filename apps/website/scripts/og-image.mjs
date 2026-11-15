// Renders og/og-image.html to public/og.png (1200×630) with a local Chrome or Edge in headless mode.
// Set CHROME_PATH if the browser is not in a standard location. The PNG is committed; run this only after editing
// the HTML.
import { execFileSync } from 'node:child_process';
import { existsSync, statSync } from 'node:fs';
import { fileURLToPath, pathToFileURL } from 'node:url';

const source = fileURLToPath(new URL('../og/og-image.html', import.meta.url));
const output = fileURLToPath(new URL('../public/og.png', import.meta.url));

const candidates = [
  process.env.CHROME_PATH,
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
  '/usr/bin/google-chrome',
  '/usr/bin/chromium',
  '/usr/bin/microsoft-edge',
].filter(Boolean);
const browser = candidates.find((path) => existsSync(path));
if (!browser) throw new Error('No Chrome or Edge found; set CHROME_PATH.');

execFileSync(browser, [
  '--headless=new',
  '--disable-gpu',
  '--hide-scrollbars',
  '--allow-file-access-from-files',
  '--force-device-scale-factor=1',
  '--window-size=1200,630',
  '--virtual-time-budget=3000',
  `--screenshot=${output}`,
  pathToFileURL(source).href,
]);
console.log(`wrote public/og.png (${(statSync(output).size / 1024).toFixed(0)} kB)`);
