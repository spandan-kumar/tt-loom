// SPDX-License-Identifier: MIT
// One entry per clock. All programming and result reads cross the host bus.
const hex = (v, width = 2) => v.toString(16).toUpperCase().padStart(width, '0');
function bytes(s, limit = 8) {
  if (!s.trim()) return [];
  const a = s.trim().split(/[ ,\n]+/);
  if (a.length > limit || a.some((x) => !/^([\da-f]{2})$/i.test(x)))
    throw Error('Enter up to ' + limit + ' hex bytes, e.g. 96 A5');
  return a.map((x) => parseInt(x, 16));
}
function bench(log) {
  const edge = makeChip();
  let ui = 0,
    prev = { oe: 0, out: 0 };
  function tick(input = 0, reset = 1, ena = 1) {
    const pins = ((prev.out & prev.oe) | (input & ~prev.oe)) & 255;
    const r = edge(ui, pins, reset, ena);
    if (log) log.push([ui, pins, reset, ena, r.uo, r.out, r.oe, ...r.issue, r.sample, r.damage]);
    r.level = ((r.out & r.oe) | (input & ~r.oe)) & 255;
    r.input = input;
    prev = r;
    return r;
  }
  for (let i = 0; i < 6; i++) tick(0, 0);
  for (let i = 0; i < 5; i++) tick();
  function cmd(v, input = 0) {
    ui = ((ui & 128) ^ 128) | v;
    for (let i = 0; i < 10; i++) {
      const r = tick(input);
      if (!((r.uo ^ ui) & 128)) return r.uo & 127;
    }
    throw Error('Missing host acknowledgement');
  }
  function load(image, payload, lane) {
    const send = (v) => cmd(lane * 64 + v);
    send(16);
    for (const { word } of image) {
      for (let k = 20; k >= 0; k -= 4) send((word >> k) & 15);
      send(17);
    }
    if (send(52) !== image.length) throw Error('Image rejected');
    for (const x of payload) {
      send(x >> 4);
      send(32 | (x & 15));
    }
  }
  function read(lane) {
    const send = (v) => cmd(lane * 64 + v),
      result = [];
    // Stop both engines before draining. The stop command preserves queues.
    while (result.length < 8 && send(48) & 2) result.push((send(50) << 4) | send(51));
    return result;
  }
  return { tick, cmd, load, read };
}
function run(spec, log) {
  const hw = bench(log),
    rows = [],
    images = [];
  if (spec.recall) return recoveryTrial(hw, rows, spec.recall, spec.seed);
  if (spec.query) return questionPeer(hw, rows, spec.query);
  if (spec.echo) {
    hw.cmd(spec.echo.command);
    for (const [n, value] of spec.echo.runs) for (let j = 0; j < n; j++) rows.push(hw.tick(value));
    const status = hw.cmd(0);
    return { rows, images, status, results: [[], []] };
  }
  for (let lane = 0; lane < 2; lane++) {
    try {
      const src = spec.src[lane],
        image = src.trim() ? assemble(src) : [];
      const payload = bytes(spec.data[lane]);
      if (payload.length && !image.length) throw Error('No program for queued data');
      images.push(image);
      hw.load(image, payload, lane);
    } catch (e) {
      throw Error('Engine ' + 'AB'[lane] + ' · ' + e.message);
    }
  }
  if (!images.some((x) => x.length)) throw Error('Enter a program in either editor');
  if (!Number.isInteger(spec.clocks) || spec.clocks < 1 || spec.clocks > 20000)
    throw Error('Choose 1–20,000 clocks');
  hw.cmd(images.every((x) => x.length) ? 20 : images[0].length ? 18 : 82);
  for (let i = 0; i < spec.clocks; i++) rows.push(hw.tick(spec.input ?? 0));
  hw.cmd(19);
  hw.cmd(83);
  return { rows, images, results: [hw.read(0), hw.read(1)] };
}
function teacher(key) {
  const [a, b, p] = {
    short: [
      [27, 15],
      [26, 29],
      [22, 18],
    ],
    long: [
      [22, 11],
      [21, 23],
      [27, 23],
    ],
    slip: [
      [25, 17],
      [25, 31],
      [24, 21],
    ],
    alias: [
      [28, 16],
      [23, 30],
      [28, 24],
    ],
  }[key];
  const runs = [];
  for (const word of [Array.from({ length: 40 }, (_, i) => (i % 2 ? b : a)), Array(40).fill(p)]) {
    runs.push([240, 0], [20, 1], [50, 0], [55, 1]);
    for (const [l, h] of word) runs.push([l, 0], [h, 1]);
    runs.push([54, 0], [48, 1]);
  }
  return { runs, a, b, p };
}

// Labels and frame offsets are only used for scoring after running the chip.
function recovery(scenario, command) {
  const runs = [],
    frames = [];
  const lo = [40, 16],
    hi = [40, 60],
    mark = [27, 23],
    noise = [27, 26];
  let pos = 0;
  function pulse([l, h]) {
    runs.push([l, 0], [h, 1]);
    pos += l + h;
  }
  function frame(name, anchor, n, expected) {
    const start = pos,
      tests = [];
    pulse([240, 20]);
    pulse([50, 55]);
    for (let i = 0; i < 40; i++) {
      pulse(i < n ? anchor : mark);
      if (i >= n && expected) tests.push(pos + 4);
    }
    runs.push([64, 0]);
    pos += 64;
    frames.push({ name, start, end: pos, tests, expected });
  }
  if (scenario === 'restart') frame('Rejected', lo, 40);
  frame('Learn A', lo, 4);
  frame('Device A', lo, 4, 4);
  if (scenario === 'noise' || scenario === 'limit') {
    const n = scenario === 'noise' ? 2 : 3;
    frame(n + ' outliers', noise, n, 2);
  }
  frame('Device B', hi, 4, 2);
  return { command, runs, frames };
}

function gradeRecovery(plan, rows) {
  return plan.frames.map((f) => {
    let right = 0,
      wrong = 0,
      missing = 0;
    for (const k of f.tests) {
      if (!rows[k].out) missing++;
      else if (rows[k].out === f.expected) right++;
      else wrong++;
    }
    return { ...f, right, wrong, missing };
  });
}

// The original labels and edge locations stay outside the host and DUT.
function syncStream(fault, command, erased = 10) {
  const line = [],
    intended = [],
    frames = [];
  const delay = command === 88 ? 4 : 8;
  function pulse(l, h) {
    for (let i = 0; i < l; i++) line.push(0);
    for (let i = 0; i < h; i++) line.push(1);
    for (let i = intended.length; i < line.length; i++) intended.push(line[i]);
    return line.length;
  }
  for (const name of ['Learn', 'Damaged', 'Next packet']) {
    const edit = name === 'Damaged' ? fault : '';
    const start = line.length;
    pulse(400, 20);
    pulse(50, 55);
    const tests = [];
    for (let i = 0; i < (edit === 'truncate' ? 11 : 40); i++) {
      const short = edit === 'alias' && (i === 10 || i === 11);
      const twin = edit === 'twins';
      const fast = edit === 'fast' && i === 11;
      const long = twin ? i !== erased && i !== erased + 1 : !fast && i % 2;
      const high = fault === 'twins' ? (long ? 64 : 12)
        : short ? (long ? 36 : 10) : fast ? 14 : long ? 60 : 16;
      const low = short ? 24 : fast ? 30 : 40;
      const end = pulse(low, high);
      if ((twin && i === erased + 1) || fast) line.fill(1, end - high - low, end - high);
      if (edit === 'noise') {
        line.fill(1, end - high - 15, end - high - 12);
        line.fill(0, end - high + 7, end - high + 9);
      }
      if (i === 10) {
        if (edit === 'mark' || edit === 'alias') line.fill(0, end - high, end);
      }
      if (i === 11 && edit === 'gap') {
        // Replace the original space, leaving the test clock positions intact.
        line.fill(1, end - high - 40, end - high);
      }
      if (name !== 'Learn') tests.push([line.length + delay, long ? 4 : 2]);
    }
    if (edit !== 'truncate') pulse(40, 42);
    frames.push({ name, start, end: line.length, tests });
  }
  line.push(...Array(96).fill(0));
  const runs = [];
  for (const v of line)
    if (runs.length && runs.at(-1)[1] === v) runs.at(-1)[0]++;
    else runs.push([1, v]);
  return { runs, frames, command, intended };
}
function syncGrades(plan, rows) {
  return plan.frames.map((f) => {
    let right = 0,
      wrong = 0,
      silent = 0,
      extra = 0;
    const tests = new Map(f.tests);
    for (const [k, v] of tests) {
      if (!rows[k].out) silent++;
      else if (rows[k].out === v) right++;
      else wrong++;
    }
    const latency = plan.command === 88 ? 4 : 8;
    for (let k = f.start + latency + 1; k <= f.end + latency; k++) {
      if (rows[k].out && !rows[k - 1]?.out && !tests.has(k)) extra++;
    }
    return { ...f, right, wrong, silent, extra };
  });
}

// Both sides execute in the same flattened RTL. Only pad wiring and
// the held-out client stream live in JS. A sees neither program nor cut.
function questionPeer(hw, rows, query) {
  const { device, audit, history, vigil } = query;
  const image = assemble(history ? examples[device] : device === 'exception' ? examples.exception :
    examples.teacher.replace('limit_lo 11', 'limit_lo ' + (device === 'b' ? 41 : 11)));
  hw.load(image, [], 1);
  hw.cmd(82);
  if (history) hw.cmd(vigil ? 123 : 120);
  hw.cmd(85, audit ? 2 : 0);
  let prev = 0;
  const probes = [], tests = [];
  function tick(input) {
    const r = hw.tick(input | (device === 'mute' ? 0 : (prev >> 4) & 1));
    prev = r.out;
    rows.push(r);
    return r;
  }
  let start = -1, locked = false;
  const budget = vigil ? 180000 : history ? 90000 : 11000;
  for (let i = 0; i < budget; i++) {
    const r = tick((prev & 8) << 2);
    if (r.out & 8) {
      if (start < 0) start = i;
    } else if (start >= 0) {
      probes.push({ start, width: i - start });
      start = -1;
    }
    if ((r.oe & 15) !== 8) {
      locked = !!(r.oe & 4);
      break;
    }
    if (i === budget - 1) throw Error('Training timed out');
  }
  const cost = rows.length;
  if (vigil) {
    let stop = -1;
    if (locked) {
      for (const width of [7, 12, 7, 7, 18, 7, 63, 1]) {
        const start = rows.length;
        for (let i = 0; i < width + 74; i++) {
          const r = tick(((prev & 8) << 2) | (i < width ? 2 : 0));
          if (stop < 0 && !(r.oe & 4)) stop = rows.length - 1;
        }
        tests.push({ start, width });
      }
    }
    const status = hw.cmd(0), count = hw.cmd(2);
    return { rows, images: [[], image], results: [[], []], status, probes, cost, tests,
      locked, history, vigil, stop, count };
  }
  for (let i = 0; i < (history ? 180 : 16); i++) tick(0);
  if (locked) {
    for (const n of history ? [7, 12, 7, 7, 18, 7, 63, 1] : [7, 11, 12, 32, 41, 42, 1, 63]) {
      const start = rows.length;
      let good = true, seen = false;
      for (let i = 0; i < n + 40; i++) {
        const r = tick(i < n ? 34 : 0);
        if ((r.input & 1) !== ((r.out >> 2) & 1)) good = false;
        if (r.input & 1) seen = true;
      }
      tests.push({ start, width: n, bank: rows[start].bank, cut: rows[start].cut, match: good && seen });
    }
  }
  const status = hw.cmd(0);
  return { rows, images: [[], image], results: [[], []], status, probes, cost, tests, locked, history };
}

// External teacher on A3/A0. Its only observations are pad levels. The
// host arms once and reads the verdict after the private trial is over.
function recoveryTrial(hw, rows, scenario, seed) {
  const shuffle = seed != null;
  let previous = 0, omitted = false, age = 0;
  const diagnose = shuffle || ['clock11', 'count11'].includes(scenario);
  const cycle = diagnose ? 11 : 8;
  let occurrences = 0;
  const trials = diagnose || ['phase8', 'single', 'steady'].includes(scenario);
  const counter = scenario === 'counter';
  const word = trials ? [1, 1, 63, 7, 7, 11] : counter ? Array(39).fill(1) : [1, 1, 63, 7, 7, 12];
  const words = [], replies = new Set();
  let cut = 11, high = 0, last = -300, prev = 0;
  let badPhase = -1, drift = 0;
  hw.cmd(123);
  if (shuffle) {
    hw.cmd(32);
    hw.cmd(seed >> 6);
    hw.cmd(seed & 63);
  } else hw.cmd(diagnose ? 16 : trials && scenario !== 'single' ? 8 : 1);
  hw.cmd(85);
  function tick(client = false) {
    const t = rows.length;
    if (prev & 8) {
      if (!high && t - last >= 128) words.push({ start: t - 1, widths: [] });
      high++;
    } else if (high) {
      const current = words.at(-1);
      current.widths.push(high);
      const match = trials && current.widths.length === word.length &&
        current.widths.every((width, i) => word[i] === width);
      if (match && badPhase < 0) {
        badPhase = t % cycle;
        if (scenario === 'steady') drift = 2;
      }
      const delay = diagnose ? (high <= 11 ? 10 : 18) : trials ? (high <= 11 ? 11 : 12) + drift : high <= cut ? 8 : 12;
      let skip = (counter && current.widths.length % 39 === 0) ||
        (match && scenario !== 'steady' &&
          (scenario === 'count11' ? occurrences % cycle === 0 : t % cycle === badPhase));
      if (match) {
        // The peripheral sees the wire and the count of matching words.
        // The recorded script always plays its original A35 transcript.
        if (scenario === 'script' || scenario === 'gaps' || scenario === 'follower') {
          if (occurrences <= 22) skip = occurrences % 11 === 0;
          else if (scenario === 'script') skip = !!(0xca35 >> (occurrences - 23) & 1);
          else if (scenario === 'gaps') skip = t - previous === 660 ? omitted : !omitted;
          else {
            age = (age + t - previous) % 11;
            skip = (age === 0) !== (occurrences >= 39);
          }
        }
        previous = t;
        omitted = skip;
        occurrences++;
      }
      for (let k = skip ? 1 : 0; k < 5; k++) replies.add(t + delay + k);
      high = 0;
      last = t;
    }
    const r = hw.tick((client ? 2 : 0) | Number(replies.has(t)));
    prev = r.out & r.oe;
    rows.push(r);
    return r.oe;
  }
  function waitWhile(oe) {
    for (let i = 0; i < 130000; i++) if (tick() !== oe) return rows.length - 1;
    throw Error('No decision before timeout');
  }
  const cost = waitWhile(8);
  if (rows[cost].oe !== 12) throw Error('Initial training rejected');
  let stop = -1;
  for (const [k, n] of word.entries()) {
    if (!counter && !trials && k === word.length - 1) cut = 23;
    for (let i = 0; i < n + 74; i++)
      if (tick(i < n) === 0 && stop < 0) stop = rows.length - 1;
  }
  if (stop < 0) throw Error('Missed the changed answer');
  const retry = waitWhile(0);
  const finish = waitWhile(8);
  const restored = rows[finish].oe === 12;
  const trial = words.at(-1);
  if (trials) {
    const runs = words.filter(w => w.start > retry && w.widths.length === word.length &&
      w.widths.every((width, i) => width === word[i]));
    let relapse = -1;
    if (scenario === 'single' && restored) {
      // Replay the same live input on its original failing phase.
      while ((rows.length + 2 + 460) % 8 !== badPhase) tick();
      for (const n of word)
        for (let i = 0; i < n + 74; i++)
          if (tick(i < n) === 0 && relapse < 0) relapse = rows.length - 1;
    } else {
      for (let i = 0; i < 140; i++) tick(i >= 30 && i < 41);
    }
    const status = hw.cmd(0), phase = hw.cmd(3);
    const period = diagnose ? hw.cmd(5) : null;
    const passed = diagnose ? null : scenario === 'single' ? Number(restored) : hw.cmd(4);
    return { rows, images: [[], []], results: [[], []], vigil: true, recall: true,
      word, cost, stop, trial: runs[0], retry, finish, restored, status, phase, passed,
      trials: runs, scenario, relapse, period, seed };
  }
  const requests = [12, 23, 24];
  for (const n of requests)
    for (let i = 0; i < n + 74; i++) tick(i < n);
  const status = hw.cmd(0), phase = hw.cmd(3);
  return { rows, images: [[], []], results: [[], []], vigil: true, recall: true,
    counter, word, cost, stop, trial, retry, finish, restored, status, phase };
}
