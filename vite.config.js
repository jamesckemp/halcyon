import { defineConfig } from 'vite';
import { rm } from 'node:fs/promises';
import { resolve } from 'node:path';

// loose source textures of the ship: already packed into her model, so the app never asks for them
let out = 'dist';
const dropLoose = { name: 'drop-loose', apply: 'build', configResolved(c) { out = resolve(c.root, c.build.outDir); }, closeBundle: () => rm(resolve(out, 'assets/ship/tex'), { recursive: true, force: true }) };

export default defineConfig({
  base: './',
  plugins: [dropLoose],
  build: { target: 'es2022', assetsInlineLimit: 0, chunkSizeWarningLimit: 4000 },
  worker: { format: 'es' },
  server: { host: '127.0.0.1', watch: { ignored: ['**/blender/**', '**/shots/**'] } },
});
