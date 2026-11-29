import { copyFileSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';

export async function packageChartEngine() {
  const output = 'dist/assets/engine';
  const runtime = 'node_modules/pyodide';
  mkdirSync(output, { recursive: true });
  for (const name of ['pyodide.js', 'pyodide.asm.js', 'pyodide.asm.wasm', 'python_stdlib.zip', 'pyodide-lock.json']) {
    copyFileSync(runtime + '/' + name, output + '/' + name);
  }
  const { packages, info } = JSON.parse(readFileSync(runtime + '/pyodide-lock.json', 'utf8'));
  const tz = packages.tzdata;
  const response = await fetch('https://cdn.jsdelivr.net/pyodide/v' + info.version + '/full/' + tz.file_name);
  if (!response.ok) throw new Error('Unable to package the time zone database.');
  const bytes = Buffer.from(await response.arrayBuffer());
  if (createHash('sha256').update(bytes).digest('hex') !== tz.sha256) throw new Error('Time zone checksum mismatch.');
  writeFileSync(output + '/' + tz.file_name, bytes);
  const sources = {};
  for (const name of ['__init__', 'astronomy', 'ayanamsa', 'chart', 'ephemeris', 'houses', 'timeplace', 'vedic', 'zodiac']) {
    sources[name + '.py'] = readFileSync('../../services/engine/caelum_engine/' + name + '.py', 'utf8');
  }
  writeFileSync(output + '/sources.json', JSON.stringify(sources));
  copyFileSync('chart-worker.js', output + '/chart-worker.js');
}
