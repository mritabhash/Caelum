// Production build: esbuild bundles TypeScript/JSX; public/ is copied to dist/assets.
import { build, context } from 'esbuild';
import { cpSync, mkdirSync, copyFileSync, rmSync } from 'node:fs';

const watch = process.argv.includes('--watch');
const nodePaths = (process.env.NODE_PATH || '').split(':').filter(Boolean);
rmSync('dist', { recursive: true, force: true });
mkdirSync('dist/assets', { recursive: true });
cpSync('public', 'dist/assets', { recursive: true });
copyFileSync('index.html', 'dist/index.html');

const options = {
  entryPoints: { main: 'src/main.tsx' },
  bundle: true, outdir: 'dist/assets', format: 'esm', target: ['es2020', 'safari15'],
  minify: !watch, sourcemap: true, jsx: 'automatic', nodePaths,
  loader: { '.json': 'json', '.csv': 'text' }, external: ['/assets/*'],
  define: { STATIC_PAGES: JSON.stringify(process.argv.includes('--pages')), BUILT_IN_ZONES: JSON.stringify(Intl.supportedValuesOf('timeZone')), 'process.env.NODE_ENV': watch ? '"development"' : '"production"' },
  logLevel: 'info',
};
if (watch) { const ctx = await context(options); await ctx.watch(); } else { await build(options); }
