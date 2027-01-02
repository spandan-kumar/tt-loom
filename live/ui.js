// SPDX-License-Identifier: MIT
const $ = (id) => document.getElementById(id);
const mode = $('mode'),
  wave = $('wave'),
  slider = $('cursor'),
  ctx = wave.getContext('2d');
const lanes = [0, 1],
  traces = ['#67e9bf', '#ffba80', '#bda6fc', '#91cfff', '#bda6fc', '#fda1c9', '#82e6ed', '#ff978e'];
for (let i = 0; i < 39; i++) $('erased').add(new Option('Symbol ' + (i + 1), i));
const syncView = key => key === 'sync' || key === 'consensus';
for (const [key, p] of Object.entries(presets)) mode.add(new Option(p.title, key));
for (const i of lanes) {
  const letter = 'AB'[i],
    box = document.createElement('article');
  box.innerHTML =
    '<div class="bar"><b>Engine ' +
    letter +
    '</b><div class="right"><span id="size' +
    i +
    '" class="mono"></span><button id="bin' +
    i +
    '">BIN ↓</button></div></div>' +
    '<div class="editor"><div class="numbers" id="nums' +
    i +
    '" aria-hidden="true"></div><textarea aria-label="Engine ' +
    letter +
    ' program" id="src' +
    i +
    '" spellcheck="false" wrap="off" autocorrect="off" autocapitalize="none"></textarea></div>' +
    '<div class="row"><label>Queue <input aria-label="Engine ' +
    letter +
    ' hex bytes" id="data' +
    i +
    '" placeholder="Hex bytes" spellcheck="false"></label><span class="result" id="result' +
    i +
    '"></span></div>';
  document.querySelector('.editors').append(box);
  const el = $('src' + i);
  el.onscroll = () => ($('nums' + i).scrollTop = el.scrollTop);
  el.oninput = () => numbers(i);
  $('bin' + i).onclick = () =>
    download(
      'loom-' + letter + '.bin',
      Uint8Array.from(sim.images[i].flatMap(({ word: w }) => [w >> 16, w >> 8, w])),
    );
}
function numbers(i) {
  const box = $('nums' + i),
    el = $('src' + i);
  box.replaceChildren(
    ...el.value.split('\n').map((_, n) => {
      const line = document.createElement('div');
      line.textContent = n + 1;
      return line;
    }),
  );
  box.scrollTop = el.scrollTop;
}
function download(name, content) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([content], { type: 'application/octet-stream' }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 500);
}
let sim,
  at = 0,
  first = 0,
  span = 1,
  channels = [],
  left,
  width,
  busy = false;
const drafts = new Map();
function message(s, error = false) {
  $('status').textContent = s;
  $('status').classList.toggle('error', error);
}
function plotted(r) {
  return r.level | ((sim.vigil ? (r.oe >> 2) & 1 : r.sample) << 8) | (r.intended << 9);
}
function draw() {
  if (!sim) return;
  const size = wave.clientWidth,
    height = channels.length * 48 + 47,
    dpr = window.devicePixelRatio || 1;
  wave.style.height = height + 'px';
  wave.width = size * dpr;
  wave.height = height * dpr;
  ctx.scale(dpr, dpr);
  ctx.font = '12px ui-monospace, monospace';
  ctx.textBaseline = 'middle';
  left = size < 510 ? 56 : 129;
  width = size - left - 18;
  const x = (k) => left + (width * (k - first)) / span;
  function line(a, b, c, d, color) {
    ctx.strokeStyle = color;
    ctx.beginPath();
    ctx.moveTo(a, b);
    ctx.lineTo(c, d);
    ctx.stroke();
  }
  const step = 2 ** Math.max(0, Math.ceil(Math.log2((span * 72) / width)));
  const label = (s, x, y, color) => {
    ctx.fillStyle = color;
    ctx.fillText(s, x, y);
  };
  for (let k = Math.ceil(first / step) * step; k < first + span; k += step) {
    const p = x(k);
    line(p, 29, p, height - 9, '#2c414c');
    if (p < size - 40) label(k, p, 17, '#9db6c0');
  }
  label('CLK', 16, 17, '#9db6c0');
  for (const [j, bit] of channels.entries()) {
    const color = bit === 9 ? '#ffa4bd' : bit === 8 ? '#f5d77c' : traces[bit],
      top = 35 + 48 * j,
      mask = 1 << bit;
    const level = (r) => (plotted(r) >> bit) & 1;
    const y = (r) => top + (level(r) ? 5 : 30);
    label(bit === 9 ? 'TX' : bit === 8 ? (sim.vigil ? 'OE' : 'RX') : 'AB'[bit >> 2] + (bit & 3), 16, top + 17, color);
    if (left > 80) label(presets[mode.value].pins[bit] || 'GPIO', 42, top + 17, '#d1dde1');
    ctx.lineWidth = 1.7;
    for (let k = first, end = first + span; k < end; ) {
      const r = sim.rows[k],
        drive = bit >= 8 || r.oe & mask;
      let n = k + 1;
      while (n < end && !(((sim.rows[n].oe ^ r.oe) | (plotted(sim.rows[n]) ^ plotted(r))) & mask)) n++;
      if (level(r)) {
        ctx.fillStyle = color + '13';
        ctx.fillRect(x(k), top + 5, x(n) - x(k), 25);
      }
      if (!drive) ctx.setLineDash([4, 3]);
      line(x(k), y(r), x(n), y(r), color);
      ctx.setLineDash([]);
      if (n < end) line(x(n), y(r), x(n), y(sim.rows[n]), color);
      k = n;
    }
    ctx.lineWidth = 1;
  }
  if (mode.value === 'rails') {
    for (let k = first; k < first + span; k++) {
      const bit = sim.rows[k].out & 3;
      if ((bit !== 1 && bit !== 2) || (k && sim.rows[k - 1].out & 3)) continue;
      let n = k + 1;
      while (n < first + span && (sim.rows[n].out & 3) === bit) n++;
      if (x(n) - x(k) > 20) label(bit - 1, (x(k) + x(n)) / 2 - 4, 53 + 48 * (bit - 1), traces[bit - 1]);
    }
  }
  const p = x(at + 0.5);
  line(p, 29, p, height - 6, '#ffffffbb');
  for (const [j, bit] of channels.entries()) {
    ctx.beginPath();
    ctx.arc(p, 35 + 48 * j + ((plotted(sim.rows[at]) >> bit) & 1 ? 5 : 30), 3.6, 0, Math.PI * 2);
    ctx.fillStyle = bit === 9 ? '#ffa4bd' : bit === 8 ? '#f5d77c' : traces[bit];
    ctx.fill();
  }
  $('measure').textContent = (presets[mode.value].hz || 40) + ' MHz  ·  ' + span + ' clocks';
}
function cursor(n, center = false) {
  if (!sim) return;
  at = Math.min(Math.max(n, 0), sim.rows.length - 1);
  if (center || at < first || at >= first + span)
    first = Math.min(sim.rows.length - span, Math.max(0, at - Math.floor(span / 2)));
  slider.value = at;
  const row = sim.rows[at];
  let msg = 'CLK ' + at + '  ·  ';
  if (sim.recall) {
    msg += sim.relapse >= 0 && at >= sim.relapse ? 'Stopped after relapse' :
      at < sim.cost ? 'Learning' : at < sim.stop ? 'In service' :
      at < sim.retry ? 'Disconnected' : at < sim.trial.start ? 'Relearning' :
      at < sim.finish ? 'Private trial' : sim.restored ? 'Restored · cut ' + row.cut : 'Stopped';
  } else if (sim.vigil && sim.stop >= 0 && at >= sim.stop) msg += 'Outputs released';
  else if (sim.history && sim.locked && at >= sim.cost) msg += 'Bank ' + row.bank + ' · cut ' + row.cut;
  else if (mode.value === 'query' || sim.history) msg += at < sim.cost ? 'Asking the teacher' : sim.locked ? 'Serving requests' : 'Rejected';
  else if (syncView(mode.value)) msg += row.damage ? 'Damage flagged' : row.lock ? 'In service' : 'Listening';
  else if (mode.value === 'recover') msg += row.lock ? 'In service · short through ' + row.cut : 'Listening';
  else if (mode.value === 'echo') msg += row.lock ? 'Locked at ' + row.cut : 'Training';
  else
    msg += lanes
      .map((i) => {
        const item = sim.images[i][row.issue[i]],
          box = $('nums' + i);
        box.querySelector('.active')?.classList.remove('active');
        if (item) box.children[item.number - 1]?.classList.add('active');
        return 'AB'[i] + ' ' + (item ? item.text : '—');
      })
      .join('   /   ');
  $('inspect').textContent = msg;
  draw();
}
function zoom(n) {
  if (sim) {
    span = Math.min(sim.rows.length, Math.max(1, n));
    cursor(at, true);
  }
}
$('plus').onclick = () => zoom(Math.ceil(span / 2));
$('minus').onclick = () => zoom(span * 2);
$('fit').onclick = () => zoom(sim?.rows.length);
$('next').onclick = () => cursor(at + 1);
$('prev').onclick = () => cursor(at - 1);
slider.oninput = () => cursor(+slider.value);
wave.onpointerdown = (e) => {
  if (sim) cursor(first + Math.min(span - 1, Math.max(0, Math.floor(((e.offsetX - left) / width) * span))));
};
window.addEventListener('resize', draw);
$('csv').onclick = () =>
  download(
    'loom.csv',
    'clock,input_hex,out_hex,oe_hex,resolved_hex,issue_a,issue_b,sample,damage\n' +
      sim.rows
        .map((r, i) =>
          [i, hex(r.input), hex(r.out), hex(r.oe), hex(r.level), ...r.issue, r.sample, r.damage].join(','),
        )
        .join('\n'),
  );
function snapshot() {
  return {
    src: lanes.map((i) => $('src' + i).value),
    data: lanes.map((i) => $('data' + i).value),
    clocks: +$('duration').value,
    external: $('float').value,
  };
}
function clearTrace() {
  sim = null;
  ctx.clearRect(0, 0, wave.width, wave.height);
  $('measure').textContent = '';
  $('inspect').textContent = 'Run to capture';
  for (const id of ['bin0', 'bin1', 'csv', 'cursor', 'prev', 'next', 'fit', 'plus', 'minus'])
    $(id).disabled = true;
  for (const i of lanes) {
    $('result' + i).textContent = '';
    $('size' + i).textContent = '';
    $('nums' + i)
      .querySelector('.active')
      ?.classList.remove('active');
  }
}
function showQuery() {
  const { probes, cost, tests, locked, status, history } = sim;
  const missed = (tests || []).filter(t => !t.match).length;
  const cuts = [...new Set((tests || []).map(t => t.cut))];
  const text = locked ? (history ? 'Cuts ' + cuts.join(' / ') : 'Cut ' + (status & 63)) + ' · ' + (tests.length - missed) + '/' + tests.length + ' matched'
                      : 'Rejected · replica released';
  if (!sim.vigil) message(probes.length + (probes.length === 1 ? ' probe · ' : ' probes · ') + text, missed > 0 || !locked);
  const box = $('probeList');
  box.replaceChildren();
  const choose = (b, start, duration, caption) => {
    for (const el of box.children) el.setAttribute('aria-pressed', String(el === b));
    span = Math.min(sim.rows.length, duration);
    cursor(start, true);
    $('probeNote').textContent = caption;
  };
  function add(title, start, duration, caption) {
    const b = document.createElement('button');
    b.textContent = title;
    b.onclick = () => choose(b, start, duration, caption);
    box.append(b);
    return b;
  }
  if (sim.seed != null) {
    const { trials, seed, period, scenario, finish } = sim;
    const fooled = period && scenario !== 'clock11';
    message(!period ? (scenario === 'gaps' ? 'Gap watcher' : 'Script') + ' rejected on trial ' + trials.length : fooled ?
      'False match · outputs off' : '11 clocks confirmed · outputs off', !period || fooled);
    add('First repeat', trials[10].start + 471, 100,
      'Trials 11 and 22 both lost a sample. Echo predicts an eleven-clock cycle and chooses the following start phases.');
    let selected;
    for (const [j, trial] of trials.slice(22).entries()) {
      const at = trial.start + 471;
      const expect = !!((seed | 0xc000) >> j & 1);
      const actual = !(sim.rows[at].input & 1);
      const wrong = expect !== actual;
      const button = add((wrong ? '× ' : '') + (23+j), at, 84,
        'Trial ' + (23+j) + ' · ' + (trial.start - trials[21+j].start) + ' clocks since the last start. ' +
        (expect ? 'Echo predicted a missing sample. ' : 'Echo predicted a complete reply. ') +
        (actual ? 'The leading sample is missing.' : 'The leading sample is present.') +
        (wrong ? ' Echo drops the estimate.' : ''));
      if (wrong) button.className = 'miss';
      if (wrong || j === 4 || !selected) selected = button;
    }
    const verdict = add('Verdict', finish + 25, 112,
      !period ? (scenario === 'gaps' ? 'The teacher flips its answer whenever the interval differs from 660. Two different timings can both be clean.' : 'Read 05 returns zero. The recorded answers no longer fit the timing.') :
      scenario === 'follower' ? 'The teacher follows the phase on the wire. It would change behavior on trial 39, one trial beyond the test.' :
      fooled ? 'Reusing A35 let the script match all sixteen predictions. Choose Shuffle for a fresh challenge.' :
      'Read 05 returns 11 after sixteen correct predictions. A private fault always keeps the replica disabled.');
    (fooled ? verdict : selected).click();
    return;
  }
  if (sim.period != null) {
    const { trials, period, finish } = sim;
    message(period ? period + ' clocks · fault returned on trial ' + trials.length :
      'Clock hypothesis rejected on trial ' + trials.length, !period);
    const focus = (n, title, note) => {
      const at = trials[n - 1].start + 471;
      const present = sim.rows[at].input & 1;
      const button = add(title, at, 84, 'Trial ' + n + ' · ' +
        (present ? 'Leading sample present. ' : 'Leading sample missing. ') + note);
      if (!present) button.className = 'miss';
      return button;
    };
    add('First fault', sim.stop, 100, 'The client sees the original error. Echo releases both outputs and starts a full scan.');
    focus(11, '11 · First repeat', 'A clean run of eight would have let this fault through.');
    focus(22, '22 · Prediction', 'Eleven trials apart. The same sequence could come from a clock or a word counter.');
    const shift = focus(33, '33 · Delay one clock', period ?
      'A single extra clock moved the reply off the bad phase. Echo will add ten more to restore it.' :
      'The error persisted after a one-clock shift. A single bad phase cannot explain these replies.');
    if (period) focus(trials.length, '44 · Return', 'The error came back on schedule after Echo restored the original phase.');
    add('Stopped', finish + 25, 112, 'Both outputs remain disabled. Host read 05 returned ' + period +
      (period ? ' for the inferred period.' : ' for an unresolved fault.'));
    shift.click();
    return;
  }
  if (sim.trials) {
    const { trials, stop, passed, finish, restored, relapse } = sim;
    const single = relapse >= 0;
    message(single ? 'One clean trial · fault returned in service' :
      restored ? '8 clean trials · reconnected' : passed + ' clean trials · rejected on trial ' + trials.length,
      single || !restored);
    add('First fault', stop, 104, 'This reply changed during service. Echo disconnects the client and records the six requests.');
    const overview = add('All trials', Math.floor((trials[0].start + finish) / 2), finish - trials[0].start + 80,
      'The same six requests start 659 clocks apart. Each replay visits a new phase of the eight-clock cycle. The replica stays disabled.');
    let last;
    for (const [i, trial] of trials.entries()) {
      const failed = i >= passed;
      const label = (failed ? '× ' : '') + (i + 1);
      last = add(label, trial.start + 472, 96,
        'Trial ' + (i + 1) + ' · start phase ' + (trial.start % 8) + ' of 0–7. ' +
        (failed ? 'The leading sample is missing again. Echo keeps both outputs disconnected.' :
          'The last reply agrees with the replacement. The output stays disabled during the check.'));
      if (failed) last.className = 'miss';
    }
    const verdict = add(single ? 'Relapse' : restored ? 'Reconnected' : 'Stopped',
      single ? relapse : finish + 27, 158,
      single ? 'The first trial passed. A live request reached the bad phase again and the output was cut off after the error.' :
        restored ? 'All eight trials passed. The client can receive replies from the replacement.' :
        'The eighth trial exposed a missing sample. New client traffic gets no reply.');
    (single ? verdict : restored ? overview : last).click();
    if (single) overview.hidden = true;
    return;
  }
  if (sim.recall) {
    const { counter, word, stop, trial, retry, finish, restored } = sim;
    message(word.length + ' saved requests · ' + (restored ? 'Restored at cut ' + (status & 63) :
      'Trial failed · outputs released'), !restored);
    add('First fault', stop, 105,
      'The teacher and replica first disagree here. The enable drops four clocks after the wrong replica sample.');
    add('Relearn', retry + 960, 1920,
      'The learner starts over and scans every width. Only the teacher sees these probes.');
    const duration = finish - trial.start + 60;
    const saved = counter ? '39 requests of width 1' : trial.widths.join(' → ');
    const replay = add('Private trial', trial.start - 30 + Math.floor(duration/2), duration,
      'Saved widths · ' + saved + '. Echo repeats the sequence with 74 low clocks between requests. The replica output stays disabled.');
    const decision = add(restored ? 'Reconnected' : 'Still stopped', finish + 85, 290,
      restored ? 'The trial passed. After a reset gap the new replica answers 12 and 23 as short, then 24 as long.' :
      'The 39th reply failed again. The client continues, but neither output is enabled. No further retry is allowed.');
    (restored ? replay : decision).click();
    return;
  }
  if (sim.vigil) {
    const { stop, count } = sim;
    const summary = !locked ? 'Rejected before service' : stop >= 0 ?
      'Stopped on request ' + count : count + ' requests verified';
    message(probes.length + ' probes · ' + summary, !locked || stop >= 0);
    const last = probes.at(-1);
    if (!locked) {
      add('Rejected', last.start, 280,
        'The full scan found a silent switch at width 7. The replica stayed disabled.').click();
      return;
    }
    const word = probes.slice(-38);
    const duration = last.start + last.width - word[0].start + 140;
    add('38 probes', word[0].start + Math.floor(duration / 2), duration,
      'This final sequence uses 38 requests without resetting the teacher. The learner extended the test because the prefix repeats.');
    add('Start service', cost, 340, 'Both sides return to bank 0 before A2 turns on. A3 now forwards client requests to B.');
    const steady = add('Compare', tests[1].start, 230,
      'A3 forwards the client pulse. The teacher comes back two clocks after the replica. The hardware aligns them before comparing.');
    if (stop < 0) {
      steady.click();
    } else {
      add('Silent switch', tests[2].start + 12, 99,
        'The third reply still matches. B has silently returned to bank 0, while A stays in bank 1.');
      add('Disagreement', stop, 126,
        'B replies earlier than predicted. The monitor releases A2 and A3 when the synchronized mismatch arrives. OE shows whether A2 is enabled.').click();
      add('After stop', tests[5].start, 225,
        'New client pulses still arrive, but the replica and forwarding pins stay released until rearmed.');
    }
    return;
  }
  const fast = probes.slice(0, 10);
  const endpoint = probes[probes.length - 1];
  const first = add('Search', Math.floor((fast[fast.length - 1].start + 70) / 2),
    fast[fast.length - 1].start + 125,
    'Widths tried in order · ' + fast.map(p => p.width).join(' → ') +
    (history ? '. A repeats a question after different first requests to expose memory.'
      : '. The first two questions establish the response shapes. Later questions narrow the boundary.'));
  if (history && locked)
    add('Holdout', endpoint.start - 160, 640, 'The last four requests form the final word. A checks all 16 four-request words made from widths 1 and 63.');
  else if (!history && probes.length > 10)
    add('Audit', endpoint.start, 360, 'Each width is checked against the frozen model. Last width tested · ' + endpoint.width + '.');
  let selected = first;
  if (locked) {
    selected = add('Compare', tests[0].start + 88, 216,
      'Training took ' + cost + ' clocks. The teacher and replica now receive identical requests. ' +
      (history ? (missed ? 'The silent change at 7 escaped the search.' : 'Watch the two different replies to 7 on either side of 12.') :
       missed ? 'Width 7 escaped the search. Run the full scan to catch it.' : 'All eight responses agree clock by clock.'));
    for (const test of tests) {
      const label = history ? 'B' + test.bank + ' · ' : '';
      const b = add((test.match ? '' : '× ') + label + test.width, test.start + test.width, 116,
        (history ? 'Replica bank ' + test.bank + ' · cut ' + test.cut + '. ' : '') + 'Request width · ' + test.width + ' clocks. ' + (test.match ? 'Every output clock matches.' : history ? 'The previous reply hid a state change. Run the full scan to catch it.' : 'The replica guessed wrong. The full scan tests this width before enabling it.'));
      if (!test.match) {
        b.className = 'miss';
        if (!selected.classList.contains('miss')) selected = b;
      }
    }
  } else {
    selected = add('Rejection', endpoint.start + endpoint.width + 16, 154,
      probes.length === 1 ? 'No reply arrived by the deadline. Echo released both outputs.'
        : history ? 'Width ' + probes.at(-2).width + ' silently switched banks. The following probe exposed the change. Echo released both outputs.'
        : 'The teacher broke the learned rule at width ' + endpoint.width + '. Echo released both outputs.');
  }
  selected.click();
}
function execute() {
  if (busy) return;
  clearTrace();
  busy = true;
  message('Simulating…');
  document.querySelectorAll('input,select,textarea,#run,#reset,#original,#randomize').forEach((x) => (x.disabled = true));
  setTimeout(() => {
    try {
      const key = mode.value,
        spec = snapshot();
      $('gapChoice').hidden = !syncView(key) || $('damage').value !== 'twins';
      if (key === 'shuffle') {
        const value = $('seed').value.trim();
        if (!/^[a-f0-9]{1,3}$/i.test(value)) throw Error('Enter one to three hex digits.');
        spec.seed = parseInt(value,16);
        spec.recall = $('sourceKind').value;
      } else if (key === 'period') spec.recall = $('periodDevice').value;
      else if (key === 'trials') spec.recall = $('trialPolicy').value;
      else if (key === 'recall') spec.recall = $('change').value;
      else if (key === 'history' || key === 'vigil') spec.query = { history: true, vigil: key === 'vigil', device: $('bankPeer').value, audit: $('depth').value === 'all' };
      else if (key === 'query') spec.query = { device: $('peer').value, audit: $('depth').value === 'all' };
      else if (syncView(key)) spec.echo = syncStream($('damage').value, +$('receiver').value, +$('erased').value);
      else if (key === 'recover') spec.echo = recovery($('scenario').value, +$('policy').value);
      else if (key === 'echo') spec.echo = { ...teacher($('teacher').value), command: +$('counter').value };
      else spec.input = bytes(spec.external, 1)[0] ?? 0;
      sim = run(spec);
      let mask = sim.rows.reduce((m, r) => m | r.oe, 0);
      for (const k of Object.keys(presets[key].pins)) mask |= 1 << k;
      channels = Array.from({ length: 8 }, (_, i) => i).filter((i) => (mask >> i) & 1);
      first = 0;
      span = sim.rows.length;
      slider.max = span - 1;
      for (const id of ['csv', 'prev', 'next', 'fit', 'plus', 'minus']) $(id).disabled = false;
      if (spec.query || spec.recall) {
        channels = sim.vigil ? [1, 3, 0, 2, 8] : [3, 0, 1, 2];
        showQuery();
      } else if (syncView(key)) {
        channels = [0, 8, 1, 2];
        if (key === 'consensus') {
          channels.unshift(9);
          sim.rows.forEach((row, i) => (row.intended = spec.echo.intended[i] ?? 0));
        }
        const box = $('syncFrames');
        box.replaceChildren();
        const frames = syncGrades(spec.echo, sim.rows);
        for (const f of frames.slice(1)) {
          const b = document.createElement('button');
          b.textContent = f.name + ' · ' + f.right + '/' + f.tests.length;
          b.onclick = () => {
            for (const c of box.children) c.setAttribute('aria-pressed', String(c === b));
            const fault = $('damage').value;
            const n = f.name === 'Next packet' ? 0 : fault === 'twins' ? +$('erased').value + 1 : fault === 'truncate' ? 10 : 11;
            span = fault === 'noise' ? 240 : 440;
            cursor(f.tests[n][0] - (fault === 'twins' && n ? 40 : 45), true);
            message(
              f.right + ' correct · ' + f.wrong + ' wrong · ' + f.silent + ' silent · ' + f.extra + ' extra',
              f.wrong + f.extra > 0,
            );
            const why = {
              noise: 'Each data low has a three-clock spike. Each high has a two-clock notch.',
              mark: 'Erasing a mark joins two lows into a 96-clock low.',
              gap: 'Erasing a gap joins two highs into a 116-clock high.',
              truncate: 'Only eleven requests arrive before the next header.',
              alias: 'A missing mark creates a 58-clock low. It looks legal but exceeds the learned ceiling of 43.',
              twins: 'Two 12-clock highs and a lost 40-clock gap look like one 64-clock high. Every visible pulse could hide the pair.',
              fast: 'A 44-clock symbol breaks the learned 52-clock floor. Two shorts now look exactly like a trained long.',
            };
            $('syncVerdict').textContent =
              f.name === 'Next packet'
                ? 'The same chip hears a fresh header and forty requests. No host intervention.'
                : why[fault] + (spec.echo.command === 86 ? ' Broad limits allow more possible merges.'
                  : spec.echo.command === 87 ? ' Mode 57 trusts the timing of the first packet.' : '');
          };
          box.append(b);
        }
        box.firstChild.click();
      } else if (key === 'recover') {
        const frames = gradeRecovery(spec.echo, sim.rows);
        const box = $('frames');
        box.replaceChildren();
        for (const f of frames) {
          const b = document.createElement('button');
          b.textContent = f.name + (f.tests.length ? ' · ' + f.right + '/' + f.tests.length : '');
          b.onclick = () => {
            for (const child of box.children) child.setAttribute('aria-pressed', String(child === b));
            span = 480;
            cursor(f.tests[0] ?? f.start + 480, true);
            $('verdict').textContent = f.tests.length
              ? 'Same mark · 27 clocks low, 23 high. Expected ' +
                (f.expected === 2 ? 'short' : 'long') +
                '. ' +
                f.right +
                ' correct, ' +
                f.wrong +
                ' wrong, ' +
                f.missing +
                ' silent.'
              : 'This frame supplies training data. Only the repeated marks in later frames count toward the score.';
          };
          box.append(b);
        }
        const sum = (k) => frames.reduce((n, f) => n + f[k], 0);
        message(
          sum('right') + ' correct · ' + sum('wrong') + ' wrong · ' + sum('missing') + ' silent',
          sum('wrong') > 0,
        );
        box.children[
          $('scenario').value === 'limit' || $('scenario').value === 'noise' ? 2 : frames.length - 1
        ].click();
      } else if (spec.echo) {
        const { a, b, p } = spec.echo,
          r = sim.rows.findIndex((x) => x.out);
        const reply = r < 0 ? 'No reply' : sim.rows[r].out === 2 ? 'Short' : 'Long';
        const limit = $('teacher').value === 'alias',
          wrong = $('teacher').value === 'long' ? reply !== 'Long' : reply !== 'Short';
        const count = sim.rows.filter((x) => x.out).length / 3;
        $('echoInfo').textContent =
          'Training (low, high) · (' +
          a.join(', ') +
          ') and (' +
          b.join(', ') +
          ') × 20. Probe · (' +
          p.join(', ') +
          ') × 40. ' +
          (limit
            ? 'Two devices can send this exact waveform and require opposite replies.'
            : 'Expected ' + ($('teacher').value === 'long' ? 'long' : 'short') + '.');
        message(
          reply + ' · ' + count + ' replies · ' + (limit ? 'Ambiguous' : wrong ? 'Mismatch' : 'Match'),
          limit || wrong,
        );
        span = 370;
        cursor(Math.max(0, r), true);
      } else {
        for (const i of lanes) {
          const image = sim.images[i];
          $('size' + i).textContent = image.length + ' / 64';
          $('bin' + i).disabled = !image.length;
          $('result' + i).textContent = 'RX  ' + (sim.results[i].map((x) => hex(x)).join(' ') || '—');
        }
        const faults = sim.rows.some((r) => r.afault || r.bfault);
        const edges = sim.rows.reduce((n, r, i) => n + Number(i > 0 && r.level !== sim.rows[i - 1].level), 0);
        message(
          faults
            ? 'Program fault · check the end of the image'
            : edges + ' transitions · ' + (span / (presets[key].hz || 40)).toFixed(2) + ' µs',
          faults,
        );
        cursor(
          Math.max(
            0,
            sim.rows.findIndex((x) => (key === 'rails' ? x.out & 16 : x.out)),
          ),
        );
      }
    } catch (e) {
      clearTrace();
      message(e.message, true);
    } finally {
      document.querySelectorAll('input,select,textarea,#run,#reset,#original,#randomize').forEach((x) => (x.disabled = false));
      slider.disabled = !sim;
      busy = false;
    }
  }, 25);
}
let current;
function select(reset = false) {
  if (current && !['echo', 'recover', 'sync', 'consensus', 'query', 'history', 'vigil', 'recall', 'trials', 'period', 'shuffle'].includes(current) && !reset) drafts.set(current, snapshot());
  if (current !== mode.value && ['vigil', 'history', 'query'].includes(mode.value)) {
    $('bankPeer').value = mode.value === 'vigil' ? 'banks_exception' : 'banks';
    $('depth').value = 'fast';
  }
  current = mode.value;
  const querying = ['query', 'history', 'vigil', 'recall', 'trials', 'period', 'shuffle'].includes(current),
    echo = current === 'echo',
    recoveryMode = current === 'recover',
    syncMode = syncView(current);
  $('gapChoice').hidden = true;
  if (syncMode) {
    $('damage').value = current === 'sync' ? 'noise' : 'twins';
    $('receiver').value = current === 'sync' ? '92' : '87';
    $('erased').value = '10';
  }
  document.querySelectorAll('.query').forEach((el) => (el.hidden = !querying));
  $('peer').parentElement.hidden = current !== 'query';
  document.querySelectorAll('.shuffle').forEach(el => el.hidden = current !== 'shuffle');
  $('periodLabel').hidden = current !== 'period';
  $('trialLabel').hidden = current !== 'trials';
  $('changeLabel').hidden = current !== 'recall';
  $('depth').parentElement.hidden = !querying || current === 'recall' || current === 'trials' || current === 'period' || current === 'shuffle';
  $('bankLabel').hidden = !['history', 'vigil'].includes(current);
  document.querySelectorAll('.sync').forEach((el) => (el.hidden = !syncMode));
  document.querySelectorAll('.recovery').forEach((el) => (el.hidden = !recoveryMode));
  document.querySelectorAll('.standard').forEach((el) => (el.hidden = querying || echo || recoveryMode || syncMode));
  document.querySelectorAll('.echo').forEach((el) => (el.hidden = !echo));
  $('hint').textContent = presets[current].hint;
  if (reset) {
    drafts.delete(current);
    $('seed').value = 'A25';
    $('sourceKind').value = 'script';
    $('periodDevice').value = 'clock11';
    $('trialPolicy').value = 'phase8';
    $('change').value = 'move';
    $('peer').value = 'a';
    $('bankPeer').value = current === 'vigil' ? 'banks_exception' : 'banks';
    $('depth').value = 'fast';
    $('teacher').value = 'slip';
    $('counter').value = '89';
    $('scenario').value = 'restart';
    $('policy').value = '88';

  }
  if (!querying && !echo && !recoveryMode && !syncMode) {
    const spec = drafts.get(current) || presetSpec(current);
    for (const i of lanes) {
      $('src' + i).value = spec.src[i];
      $('data' + i).value = spec.data[i];
      numbers(i);
    }
    $('duration').value = spec.clocks;
    $('float').value = spec.external ?? '00';
  }
  if (current !== 'blank' || drafts.has(current)) execute();
  else {
    clearTrace();
    message('Ready for a program');
  }
}
mode.onchange = () => select();
$('original').onclick = () => { $('seed').value = 'A35'; execute(); };
$('randomize').onclick = () => {
  const seed = crypto.getRandomValues(new Uint16Array(1))[0] & 4095;
  $('seed').value = seed.toString(16).toUpperCase().padStart(3,'0');
  execute();
};
$('sourceKind').onchange =
  $('periodDevice').onchange =
  $('trialPolicy').onchange =
  $('change').onchange =
  $('bankPeer').onchange =
  $('peer').onchange =
  $('depth').onchange =
  $('erased').onchange =
  $('damage').onchange =
  $('receiver').onchange =
  $('scenario').onchange =
  $('policy').onchange =
  $('teacher').onchange =
  $('counter').onchange =
  $('run').onclick =
    execute;
$('reset').onclick = () => select(true);
document.querySelectorAll('textarea,#duration,#float,#data0,#data1').forEach((e) =>
  e.addEventListener('input', () => {
    if (sim) clearTrace();
    message('Edited · run to update');
  }),
);
document.addEventListener('keydown', (e) => {
  if ((e.metaKey || e.ctrlKey) && e.key === 'Enter') {
    e.preventDefault();
    execute();
  }
});
const initial = location.hash.slice(1);
if (Object.hasOwn(presets, initial)) mode.value = initial;
select();
