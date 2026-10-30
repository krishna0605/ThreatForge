// Starts the built site the way it runs in production. Run after `npm run build`.
import { spawn } from 'node:child_process';
import { cpSync, existsSync } from 'node:fs';

const server = '.next/standalone/server.js';
if (!existsSync(server)) {
  console.error('No build found. Run `npm run build` first.');
  process.exit(1);
}
// The standalone server expects these files next to it.
cpSync('.next/static', '.next/standalone/.next/static', { recursive: true });
cpSync('public', '.next/standalone/public', { recursive: true });

export const site = spawn(process.execPath, [server], {
  env: { ...process.env, PORT: process.env.PORT ?? '3210', HOSTNAME: '127.0.0.1' },
  stdio: ['ignore', 'ignore', 'inherit'],
});
process.on('exit', () => site.kill());
for (const signal of ['SIGINT', 'SIGTERM']) process.on(signal, () => process.exit());
