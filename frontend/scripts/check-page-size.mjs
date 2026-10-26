// Fails when a page sends more script or styles than its limit.
// Run after `npm run build`: it starts the built site, opens every page the way
// a browser would and adds up the compressed size of the files it asks for.
import { spawn } from 'node:child_process';
import { cpSync, existsSync } from 'node:fs';
import { gzipSync } from 'node:zlib';

const PORT = Number(process.env.PORT ?? 3210);
const ORIGIN = `http://127.0.0.1:${PORT}`;

// Compressed kilobytes. Lower a limit when a page gets lighter, never raise one
// without knowing what was added.
const PUBLIC = { script: 175, style: 15 };
const WORKSPACE = { script: 195, style: 15 };
const PAGES = {
  '/': PUBLIC,
  '/vision': PUBLIC,
  '/about': PUBLIC,
  '/documentation': PUBLIC,
  '/login': PUBLIC,
  '/signup': PUBLIC,
  '/forgot-password': PUBLIC,
  '/reset-password': PUBLIC,
  '/dashboard': WORKSPACE,
  '/scans': WORKSPACE,
  '/scans/new': WORKSPACE,
  '/reports': WORKSPACE,
  '/rules': WORKSPACE,
  '/rules/new': WORKSPACE,
  '/threats/feed': WORKSPACE,
  '/threats/map': WORKSPACE,
  '/settings/security': WORKSPACE,
  '/research': WORKSPACE,
};

const server = '.next/standalone/server.js';
if (!existsSync(server)) {
  console.error('No build found. Run `npm run build` first.');
  process.exit(1);
}
// The standalone server expects the static files next to it.
cpSync('.next/static', '.next/standalone/.next/static', { recursive: true });

const site = spawn(process.execPath, [server], {
  env: { ...process.env, PORT: String(PORT), HOSTNAME: '127.0.0.1' },
  stdio: ['ignore', 'ignore', 'inherit'],
});

async function waitForSite() {
  for (let attempt = 0; attempt < 60; attempt += 1) {
    const ready = await fetch(ORIGIN).then((response) => response.ok, () => false);
    if (ready) return;
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  throw new Error('The built site did not start within 30 seconds.');
}

const sizes = new Map();
async function compressedSize(path) {
  if (!sizes.has(path)) {
    const response = await fetch(ORIGIN + path);
    if (!response.ok) throw new Error(`${path} answered ${response.status}`);
    sizes.set(path, gzipSync(Buffer.from(await response.arrayBuffer())).length);
  }
  return sizes.get(path);
}

async function total(paths) {
  const all = await Promise.all([...new Set(paths)].map(compressedSize));
  return Math.round(all.reduce((sum, size) => sum + size, 0) / 1024);
}

let tooLarge = 0;
try {
  await waitForSite();
  for (const [page, limit] of Object.entries(PAGES)) {
    const response = await fetch(ORIGIN + page);
    if (!response.ok) throw new Error(`${page} answered ${response.status}`);
    const html = await response.text();
    // Browsers that understand modules skip the `nomodule` script.
    const scripts = [...html.matchAll(/<script\b(?![^>]*\bnomodule)[^>]*\bsrc="(\/_next\/[^"]+)"/gi)].map((m) => m[1]);
    const styles = [...html.matchAll(/<link\b(?=[^>]*\brel="stylesheet")[^>]*\bhref="(\/_next\/[^"]+)"/gi)].map((m) => m[1]);
    if (scripts.length === 0) throw new Error(`${page} lists no scripts, so its size cannot be checked.`);

    const size = { script: await total(scripts), style: await total(styles) };
    const over = size.script > limit.script || size.style > limit.style;
    if (over) tooLarge += 1;
    console.log(
      `${over ? 'TOO LARGE' : 'ok       '} ${page.padEnd(18)} script ${size.script}/${limit.script} KB, styles ${size.style}/${limit.style} KB`,
    );
  }
} finally {
  site.kill();
}

if (tooLarge > 0) {
  console.error(`${tooLarge} page(s) over the limit.`);
  process.exitCode = 1;
}
