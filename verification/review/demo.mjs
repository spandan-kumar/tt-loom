// SPDX-License-Identifier: MIT
// Run only against a trusted local Loom checkout. Executes the embedded model.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';
import { Worker, isMainThread, parentPort, workerData } from 'node:worker_threads';

const roles = ['tx', 'rx', 'peer'];
const hexValue = (v, n) => v.toString(16).padStart(n, '0');
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const lock = JSON.parse(readFileSync(new URL('expected.json', import.meta.url)));
const page = readFileSync(new URL('../../demo/blind.html', import.meta.url), 'utf8');
const digest = sha(page);

function runBytes(begin, end) {
  const script = page.split('<script>')[1].split('</script>')[0];
  const sim = vm.runInThisContext(script + '\nsimulate');
  const rows = [];
  for (const role of roles) {
    const variants = role === 'tx' ? 1 : 5;
    let words;
    let clocks = 0;
    const lines = [];
    for (let byte = begin; byte < end; byte++) {
      for (let v = 0; v < variants; v++) {
        const r = sim(role, byte, v, false);
        assert(r.ok, JSON.stringify({role, byte, v, first: r.first, results: r.results}));
        const image = r.program.map(x => hexValue(x.word, 6)).join(' ');
        words ??= image;
        assert.equal(image, words);
        clocks += r.ticks.length;
        // Serialize observed pins and host bytes in the RTL bench's input format.
        // Never use the packed reference values to construct this digest.
        const q = r.results.reduceRight((a, b) => (a << 8) | b, 0);
        lines.push([byte, v, r.ticks.length, r.results.length, hexValue(q, 4)].join(' '));
        lines.push(r.ticks.map(t => hexValue((t.input << 16) | (t.oe << 8) | t.out, 6)).join(' '));
      }
    }
    rows.push({role, words, clocks, frames: lines.length / 2, text: lines.join('\n') + '\n'});
  }
  return rows;
}

function shard(begin, end) {
  return new Promise((resolve, reject) => {
    const thread = new Worker(new URL(import.meta.url), {workerData: {begin, end}});
    let result;
    thread.once('message', data => {result = data;});
    thread.once('error', reject);
    thread.once('exit', code => {
      if (code || !result) reject(new Error('Incomplete shard at byte ' + begin));
      else resolve(result);
    });
  });
}

if (!isMainThread) {
  parentPort.postMessage({digest, rows: runBytes(workerData.begin, workerData.end)});
} else {
  assert.equal(digest, lock.pages.blind);
  const shards = await Promise.all([0, 64, 128, 192].map(start => shard(start, start + 64)));
  for (const part of shards) assert.equal(part.digest, digest);
  const reports = roles.map((role, i) => {
    const parts = shards.map(p => p.rows[i]);
    const image = parts[0].words;
    for (const part of parts) {
      assert.equal(part.role, role);
      assert.equal(part.words, image);
    }
    const words = image.split(' ').length;
    const frames = parts.reduce((n, p) => n + p.frames, 0);
    const clocks = parts.reduce((n, p) => n + p.clocks, 0);
    const header = [i, words, frames].join(' ') + '\n' + image + '\n';
    const row = {role, words, frames, clocks,
      image_sha256: sha(Buffer.from(image.replaceAll(' ', ''), 'hex')),
      trace_sha256: sha(header + parts.map(p => p.text).join(''))};
    assert.deepEqual(row, lock.cases.find(x => x.role === role));
    return row;
  });
  console.log(JSON.stringify({html_sha256: digest, node: process.version, reports}));
}
