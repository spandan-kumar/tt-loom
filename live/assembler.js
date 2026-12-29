// SPDX-License-Identifier: MIT
// Browser front end. live/check.py compares the words with tools/loom.py.
function assemble(source) {
  const labels = new Map(),
    lines = [];
  source.split(/\r?\n/).forEach((text, i) => {
    let s = text.split('#')[0].trim().toLowerCase();
    const n = s.indexOf(':');
    if (n !== -1) {
      const k = s.slice(0, n);
      if (!/^[a-z_]\w*$/.test(k) || labels.has(k))
        throw Error('Line ' + (i + 1) + ' · invalid or duplicate label');
      labels.set(k, lines.length);
      s = s.slice(n + 1).trim();
    }
    if (s) lines.push({ number: i + 1, text: s });
  });
  if (lines.length > 64 || !lines.length) throw Error('Expected 1–64 instructions');
  if ([...labels.values()].includes(lines.length)) throw Error('Label past program end');
  return lines.map(({ number, text }) => {
    const [op, ...args] = text.split(/\s+/);
    const fail = (s) => {
      throw Error('Line ' + number + ' · ' + s);
    };
    const take = () => args.shift() ?? fail('missing operand');
    function integer(s) {
      if (!/^(0+|[1-9]\d*|0x[0-9a-f]+|0b[01]+|0o[0-7]+)$/.test(s)) fail('expected integer, got ' + s);
      return Number(s);
    }
    function field(w = 8) {
      const v = integer(take());
      if (v >= 2 ** w) fail(v + ' exceeds ' + w + ' bits');
      return v;
    }
    function target() {
      const k = take();
      return labels.get(k) ?? fail('unknown label ' + k);
    }
    function choice(opts, s = take()) {
      const k = opts.split(' ').indexOf(s);
      if (k < 0) fail('invalid operand ' + s);
      return k;
    }
    const cycles = args.at(-1)?.startsWith('@') ? integer(args.pop().slice(1)) : 1;
    if (cycles < 1 || cycles > 256) fail('duration outside 1–256');
    function word(code, arg = 0) {
      if (args.length) fail('unexpected operand ' + args[0]);
      return { number, text, word: (code << 20) | ((cycles - 1) << 12) | arg };
    }
    const launch = { drive: 0, lsb: 1, msb: 2, tap: 14, drain: 15 };
    if (Object.hasOwn(launch, op))
      return word(launch[op], (field(4) << 8) | (field(4) << 4) | (args.length ? field(4) : 0));
    switch (op) {
      case 'nop':
        return word(12, 0xf00);
      case 'sample':
        return word(3, field(3) | (choice('lsb msb') << 3) | (args.length ? choice('plain crc') << 4 : 0));
      case 'if':
        return word(5, (field(3) << 9) | (field(1) << 8) | target());
      case 'wait':
        return word(4, (field(3) << 9) | (field(1) << 8) | (args.length ? 128 | target() : 0));
      case 'count':
        return word(6, (choice('x y') << 11) | field());
      case 'loop':
        return word(
          7,
          (choice('x y') << 11) | target() | (args.length ? 1024 | (choice('host link') << 9) : 0),
        );
      case 'get':
        return word(8, choice('host link') << 9);
      case 'put': {
        const dst = choice('host link'),
          src = choice('rx tx imm lo hi pins crc yx');
        return word(9, (dst << 11) | (src << 8) | (src === 2 ? field() : 0));
      }
      case 'cfg': {
        const mode = choice('od limit_lo limit_hi mode seed poly rx mark');
        return word(10, (mode << 8) | (mode === 7 ? 0 : field([4, 8, 8, 2, 1, 8, 8][mode])));
      }
      case 'alu': {
        const sub = choice('load xor and or add rx pins ror rol lo crc');
        return word(11, (sub << 8) | (sub < 5 ? field() : 0));
      }
      case 'br': {
        const cond = take(),
          k = choice('always tx0 rx0 bit host link timeout equal crc0 parity x0 y0', cond.replace(/^!/, ''));
        return word(12, (k << 8) | (cond.startsWith('!') ? 128 : 0) | target());
      }
      case 'halt':
        if (cycles !== 1) fail('halt releases immediately');
        return word(13);
      default:
        fail('unknown opcode ' + op);
    }
  });
}
