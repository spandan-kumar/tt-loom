// SPDX-License-Identifier: MIT
const assert = require('node:assert/strict');
const log = [],
  results = {},
  images = {};
for (const [name, src] of Object.entries(examples)) images[name] = assemble(src).map((r) => r.word);
for (const bad of [
  '',
  'x:nop\nx:halt',
  'sample 8 msb',
  'nop @0',
  'halt @2',
  'nop @257',
  'br bit nowhere',
  'get X',
  'drive 0 16',
  'nop\n'.repeat(65),
])
  assert.throws(() => assemble(bad));
const quick = process.argv.includes('--quick');
for (const key of Object.keys(presets)) {
  if (key === 'blank' || (quick && !['rails', 'pair', 'spi'].includes(key))) continue;
  const spec = presetSpec(key);
  const r = run(spec, log);
  results[key] = r.results;
  assert(!r.rows.some((x) => x.afault || x.bfault), key);
  if (key === 'pair') assert.deepEqual(r.results, [[0x69], [0xd2]]);
  if (key === 'rails') assert.deepEqual(r.results, [[0x33], [0x96]]);
  if (key === 'uart') assert.deepEqual(r.results, [[], [0x96]]);
  if (key === 'spi') assert.deepEqual(r.results, [[0], []]);
}
for (let i = 0; i < (quick ? 2 : 12); i++) {
  const spec = presetSpec('rails');
  const delay = 1 + i * 2,
    value = (i * 23) & 255;
  spec.src[1] = spec.src[1].replace('nop @4', 'nop @' + delay);
  spec.data[0] = hex(value);
  spec.clocks = 400;
  const r = run(spec, log);
  assert.deepEqual(r.results, [[value ^ 165], [value]]);
  const high = r.rows.filter((x) => x.out & 3);
  assert(high.every((x) => [1, 2].includes(x.out & 3)));
  const pulses = r.rows.flatMap((x, k) => (x.out & 3 && !(r.rows[k - 1]?.out & 3) ? [x.out & 3] : []));
  assert.deepEqual(
    pulses,
    Array.from({ length: 8 }, (_, n) => 1 + ((value >> n) & 1)),
  );
}
if (!quick) {
  for (const [key, cmd, lane] of [
    ['slip', 93, 4],
    ['slip', 89, 2],
    ['long', 89, 4],
    ['short', 89, 2],
    ['alias', 89, 2],
  ]) {
    const r = run({ echo: { ...teacher(key), command: cmd } }, log);
    assert(r.status & 64);
    assert.equal(r.rows.filter((x) => x.out === lane).length, 120);
  }
  const hw = bench(log);
  hw.cmd(120);
  for (let i = 0; i < 22; i++) hw.cmd((i * 13 + 1) & 63);
  hw.cmd(121);
  for (let i = 0; i < 700; i++) hw.tick(+(i % 43 < 25));
  hw.tick(0, 1, 0);
}
process.stdout.write(JSON.stringify({ images, results, log }));
