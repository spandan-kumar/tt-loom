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
function checkTrial(r, restore) {
  assert.equal(r.restored, restore);
  assert.equal(r.status, restore ? 87 : 12);
  assert.equal(r.phase, restore ? 1 : 12);
  assert.deepEqual(r.trial.widths, r.word);
  assert(r.rows.slice(r.stop, r.finish).every(x => !(x.oe & 4) && !(x.out & 4)));
  if (!restore) assert(r.rows.slice(r.finish).every(x => x.oe === 0));
  else {
    let start = r.finish + 1;
    for (const w of [12, 23, 24]) {
      const delay = w <= 23 ? 8 : 12;
      for (let i = 0; i < w + 74; i++) {
        const row = r.rows[start + i];
        assert.equal(row.oe, 12);
        assert.equal(!!(row.out & 4), i >= w + delay && i < w + delay + 5);
      }
      start += w + 74;
    }
  }
}
const quick = process.argv.includes('--quick');
for (const key of Object.keys(presets)) {
  if (key === 'blank' || (quick && !['rails', 'pair', 'spi'].includes(key))) continue;
  const spec = presetSpec(key);
  const r = run(spec, log);
  results[key] = r.results;
  if (key === 'shuffle') {
    const clock = run({recall:'clock11', seed:0xa25}, log);
    assert.equal(clock.period,11);
    assert.equal(clock.trials.length,38);
    assert.equal(r.period,0);
    assert.equal(r.trials.length,27);
    assert.equal(r.rows.findIndex((x,i) => x.input !== clock.rows[i].input),r.trials[26].start+471);
    for (const x of [clock,r]) {
      assert.equal(x.phase,12);
      assert(x.rows.slice(x.stop).every(y => !(y.oe & 4) && !(y.out & 4)));
      for (let i=22;i<x.trials.length;i++) {
        const base = x.trials[i-1].start + 656;
        const wanted = ((0xca25 >> (i-22)) & 1) ? 0 : 1 + i%2;
        assert.equal(x.trials[i].start, base + (11 + (x.trials[21].start + wanted - base) % 11) % 11);
      }
    }
  }
  if (key === 'period') {
    const other = run({recall: 'count11'}, log);
    assert.equal(r.period, 11);
    assert.equal(other.period, 0);
    const shifted = r.trials[32].start + 471;
    assert.equal(r.rows.findIndex((x,i) => x.input !== other.rows[i]?.input), shifted);
    for (const x of [r, other]) {
      assert.equal(x.phase, 12);
      assert.equal(x.trials.length, x === r ? 44 : 33);
      assert(x.rows.slice(x.stop).every(y => !(y.oe & 4) && !(y.out & 4)));
      const missed = x.trials.flatMap((w,i) => (x.rows[w.start+471].input & 1) ? [] : [i+1]);
      assert.deepEqual(missed, [11,22,x.trials.length]);
      for (let i = 1; i < x.trials.length; i++)
        assert.equal(x.trials[i].start - x.trials[i-1].start, i === 32 ? 660 : i === 33 ? 669 : 659);
    }
  }
  if (key === 'trials') {
    assert.equal(r.passed, 7);
    assert.equal(r.phase, 12);
    assert.equal(r.status, 12);
    assert.equal(r.trials.length, 8);
    assert(r.rows.slice(r.stop).every(x => !(x.oe & 4) && !(x.out & 4)));
    for (let period = 2; period <= 8; period++)
      assert.equal(new Set(r.trials.map(x => x.start % period)).size, period);
  }
  if (key === 'recall') checkTrial(r, true);
  if (key === 'vigil') {
    assert.equal(r.count, 4);
    assert.equal(r.status, 5);
    assert.equal(r.stop, r.tests[3].start + 7 + 12);
    assert(r.rows.slice(r.stop).every(x => (x.oe & 15) === 0));
    assert(r.rows.slice(r.cost, r.stop).every(x => (x.oe & 15) === 12));
  }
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
  for (const [scenario, command, right, wrong, silent] of [
    ['restart', 89, 0, 0, 72],
    ['swap', 89, 36, 36, 0],
    ['swap', 88, 72, 0, 0],
    ['noise', 88, 72, 0, 38],
    ['limit', 88, 72, 37, 0],
    ['restart', 88, 72, 0, 0],
  ]) {
    const echo = recovery(scenario, command);
    const r = run({ echo }, log);
    const grades = gradeRecovery(echo, r.rows);
    assert.deepEqual(
      ['right', 'wrong', 'missing'].map((k) => grades.reduce((n, f) => n + f[k], 0)),
      [right, wrong, silent],
    );
    for (const f of grades)
      for (const t of f.tests) {
        assert.equal(r.rows[t - 1].out, 0);
        assert.equal(r.rows[t + 1].out, r.rows[t].out);
        assert.equal(r.rows[t + 2].out, r.rows[t].out);
        assert.equal(r.rows[t + 3].out, 0);
      }
  }
  for (const [device, audit, status, misses] of [
    ['a', false, 75, 0], ['b', false, 105, 0], ['a', true, 75, 0],
    ['exception', false, 75, 1], ['exception', true, 3, 0], ['mute', false, 2, 0],
  ]) {
    const r = run({ query: { device, audit } }, log);
    assert.equal(r.status, status, device);
    assert.equal(r.tests.length, status >= 64 ? 8 : 0);
    assert.equal(r.tests.filter(t => !t.match).length, misses);
    if (device !== 'mute') assert.deepEqual(r.probes.slice(0, 4).map(x => x.width),
      [1, 63, 32, device === 'b' ? 47 : 16]);
    if (device === 'exception' && audit) assert.equal(r.probes.at(-1).width, 7);
  }
  for (const [device, audit] of [['banks', true], ['banks_exception', false], ['banks_exception', true]]) {
    const r = run({ query: { device, audit, history: true } }, log);
    if (device === 'banks_exception' && audit) {
      assert.equal(r.status, 3);
      assert.equal(r.probes.at(-2).width, 7);
      assert.equal(r.tests.length, 0);
    } else {
      assert.deepEqual(r.tests.map(t => t.cut), [11, 11, 17, 17, 17, 11, 11, 17]);
      assert.equal(r.tests.findIndex(t => !t.match), device === 'banks' ? -1 : 3);
    }
  }
  checkTrial(run({recall: 'counter'}, log), false);
  const healthy = run({query: {history: true, vigil: true, device: 'banks', audit: false}}, log);
  assert.equal(healthy.count, 8);
  assert.equal(healthy.stop, -1);
  assert.equal(healthy.status, 81);
  for (let i = healthy.cost + 2; i < healthy.rows.length; i++)
    assert.equal(healthy.rows[i].input & 1, (healthy.rows[i-2].out >> 2) & 1);
  const trace = syncStream('twins', 87, 0).runs;
  for (let i = 1; i < 39; i++) assert.deepEqual(syncStream('twins', 87, i).runs, trace);
  for (const [fault, cmd, score] of [
    ['twins', 87, [0, 0, 40, 0]],
    ['twins', 92, [38, 1, 1, 1]],
    ['alias', 87, [38, 0, 2, 0]],
    ['fast', 87, [38, 1, 1, 1]],
    ['fast', 86, [19, 0, 21, 0]],
    ['noise', 87, [40, 0, 0, 0]],
    ['noise', 92, [40, 0, 0, 0]],
    ['noise', 88, [0, 0, 40, 0]],
    ['mark', 92, [38, 0, 2, 0]],
    ['gap', 92, [38, 0, 2, 0]],
    ['alias', 92, [38, 1, 1, 1]],
    ['truncate', 92, [11, 0, 0, 0]],
    ['mark', 88, [38, 1, 1, 1]],
    ['gap', 88, [39, 0, 1, 1]],
  ]) {
    const echo = syncStream(fault, cmd),
      r = run({ echo }, log);
    const stats = syncGrades(echo, r.rows).map((f) => [f.right, f.wrong, f.silent, f.extra]);
    assert.deepEqual(stats[1], score, fault);
    assert.deepEqual(stats[2], cmd === 86 || (cmd === 87 && fault === 'twins') ? [20, 0, 20, 0] : [40, 0, 0, 0]);
  }
  const hw = bench(log);
  hw.cmd(120);
  for (let i = 0; i < 22; i++) hw.cmd((i * 13 + 1) & 63);
  hw.cmd(121);
  for (let i = 0; i < 700; i++) hw.tick(+(i % 43 < 25));
  hw.tick(0, 1, 0);
}
process.stdout.write(JSON.stringify({ images, results, log }));
