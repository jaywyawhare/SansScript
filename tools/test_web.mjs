// Run the conformance programs through the WebAssembly playground (build it
// first with web/build.sh) and compare with their expected output.
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { createRequire } from 'node:module';
import path from 'node:path';

const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const require = createRequire(import.meta.url);
require(path.join(root, 'web/sources.js'));
require(path.join(root, 'web/play.js'));
const SansVM = require(path.join(root, 'web/sansvm.js'));
const play = await globalThis.createPlayground(SansVM);

const dir = path.join(root, 'tests/conformance');
const modules = {};
for (const name of readdirSync(path.join(dir, 'modules'), { recursive: true })) {
  if (name.endsWith('.sans')) modules['modules/' + name] = readFileSync(path.join(dir, 'modules', name), 'utf8');
}

function expectedOut(base) {
  return existsSync(base + '.out') ? readFileSync(base + '.out', 'utf8').trimEnd() : '';
}

// Programs that touch the host: files, arguments, stdin.
const SKIP = /सञ्चिका|तर्काः|पठ्यताम्|पठ्यते/;
let pass = 0, fail = 0, skip = 0;
for (const name of readdirSync(dir).filter((n) => n.endsWith('.sans')).sort()) {
  const source = readFileSync(path.join(dir, name), 'utf8');
  if (SKIP.test(source)) { skip++; continue; }
  const base = path.join(dir, name.slice(0, -5));
  const r = play.run(source, modules);
  let ok;
  if (existsSync(base + '.err')) {
    const want = readFileSync(base + '.err', 'utf8').trim();
    const got = r.err.trim().split('\n')[0];
    ok = r.code === 1 && got === want && r.out.trimEnd() === expectedOut(base);
    if (!ok) console.log(`FAIL ${name}\n  want: ${want}\n  got:  ${got}`);
  } else {
    const code = existsSync(base + '.code') ? Number(readFileSync(base + '.code', 'utf8')) : 0;
    ok = r.code === code && r.out.trimEnd() === expectedOut(base);
    if (!ok) console.log(`FAIL ${name} (code ${r.code})\n${r.err}`);
  }
  ok ? pass++ : fail++;
}
console.log(`web: ${pass} passed, ${fail} failed, ${skip} skipped`);
process.exit(fail ? 1 : 0);
