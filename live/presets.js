// SPDX-License-Identifier: MIT
const presets = {
  rails: {
    title: 'Dual-rail handshake',
    programs: ['rails_a', 'rails_b'],
    data: ['96', ''],
    clocks: 232,
    pins: { 0: 'Zero', 1: 'One', 4: 'Ack' },
    hint: 'A sends 96. B acknowledges each bit and returns 96 XOR A5 = 33. Change B’s nop @4 to nop @8 and run again.',
  },
  spi: {
    title: 'SPI · full duplex',
    programs: ['spi0', ''],
    data: ['A6', ''],
    clocks: 210,
    pins: { 0: 'MOSI', 1: 'Clock', 2: 'Select', 3: 'MISO' },
    hint: 'MISO defaults to low. Set floating pins to 08 to pull it high. Try changing the clock durations or queue a second byte and capture 420 clocks.',
  },
  pair: {
    title: 'SPI · two engines',
    programs: ['spi_pair', 'spi_target'],
    data: ['D2', '69'],
    clocks: 215,
    pins: { 0: 'MOSI', 1: 'Clock', 2: 'Select', 7: 'MISO' },
    hint: 'A is the controller. B is the target. They read each other’s pins through the input synchronizers. Edit either byte and watch the two host results swap.',
  },
  uart: {
    title: 'UART · loopback',
    programs: ['uart_tx', 'uart_rx'],
    data: ['96', ''],
    clocks: 3700,
    pins: { 0: 'TX / RX' },
    hint: 'A sends 8N1. B samples A0 and reports the byte. Change one of the delays in A to see how much skew B will tolerate.',
  },
  usb: {
    title: 'USB · DATA0',
    programs: ['usb_a', 'usb_b'],
    data: ['', 'FF FF 00 01'],
    clocks: 2070,
    hz: 36,
    pins: { 0: 'D−', 1: 'D+' },
    hint: 'B builds a DATA0 packet and computes its CRC. A inserts stuff bits and emits NRZI. Replace the four bytes with zeros to move the end of the packet.',
  },
  ethernet: {
    title: 'Ethernet · ARP',
    programs: ['manchester_a', 'arp_b'],
    data: ['', ''],
    clocks: 2360,
    pins: { 0: 'TX+', 1: 'TX−' },
    hint: 'B produces an ARP request. A launches Manchester half-bits and computes the FCS. Zoom in to see the two-clock half-bits. Edit a byte in B and compare the tail.',
  },
  shuffle: {
    title: 'Echo · catch a recorded script',
    pins: { 1: 'Client', 3: 'Teacher in', 0: 'Reply', 2: 'Replica', 8: 'Enabled' },
    hint: 'The teacher memorized the replies to A35. Try A25 to change one prediction, then switch to a real clock fault or a teacher that watches the gaps. Each check below is a private replay.',
  },
  period: {
    title: 'Echo · clock or counter?',
    pins: { 1: 'Client', 3: 'Teacher in', 0: 'Reply', 2: 'Replica', 8: 'Enabled' },
    hint: 'Two devices fail on trials 11 and 22. Echo delays trial 33 by one clock. Switch devices and watch the green reply at the cursor. The replica stays disconnected throughout.',
  },
  trials: {
    title: 'Echo · catch an intermittent fault',
    pins: { 1: 'Client', 3: 'Teacher in', 0: 'Reply', 2: 'Replica', 8: 'Enabled' },
    hint: 'Seven clean trials can hide a bad replacement. Compare the same peripheral after a single replay and eight differently timed replays. The yellow line shows when the client can see a reply.',
  },
  recall: {
    title: 'Echo · relearn after a fault',
    pins: { 1: 'Client', 3: 'Teacher in', 0: 'Reply', 2: 'Replica', 8: 'Enabled' },
    hint: 'Echo saves the failing requests and tries them again with the output disconnected. Switch to the counter to see a teacher that passes retraining but fails the private trial.',
  },
  vigil: {
    title: 'Echo · verify live replies',
    pins: { 1: 'Client', 3: 'Forward', 0: 'Teacher', 2: 'Replica', 8: 'Enabled' },
    hint: 'The faulty teacher changes banks on request 3. Watch the output enable fall on request 4. Choose Two banks for the clean run or use the full scan to catch the fault before service.',
  },
  history: {
    title: 'Echo · discover hidden state',
    pins: { 3: 'Probe', 0: 'Teacher', 1: 'Client', 2: 'Replica' },
    hint: 'Try 7, then 12, then 7 again. The middle request changes banks silently. Switch to the faulty teacher and run the full scan to catch a second silent change.',
  },
  query: {
    title: 'Echo · teach one engine with the other',
    pins: { 3: 'Probe', 0: 'Teacher', 1: 'Client', 2: 'Replica' },
    hint: 'A asks B questions on A3 and measures the answers on A0. After training, the same client requests go to both engines. Look for matching pulses on A0 and A2.',
  },
  consensus: {
    title: 'Echo · when to stay silent',
    pins: { 9: 'Intended', 0: 'Wire', 8: 'Sample', 1: 'Short', 2: 'Long' },
    hint: 'TX shows the intended message. Move the erased gap. All 39 messages look identical on A0. Compare 5C with 57, then try noise or a faster sender to see the cost of trusting the lesson.',
  },
  sync: {
    title: 'Echo · self-healing sync',
    pins: { 0: 'Wire', 8: 'Sample', 1: 'Short', 2: 'Long' },
    hint: 'Compare A0 with the internal sample (RX). Change the damage or receiver, then inspect the disturbed packet and its successor.',
  },
  recover: {
    title: 'Echo · autonomous recovery',
    pins: { 0: 'Input', 1: 'Short', 2: 'Long' },
    hint: 'One host command. Devices A and B send the same pulse with opposite meanings. Choose a frame below to inspect it. Compare 58 with the frozen 59 fit.',
  },
  echo: {
    title: 'Echo · timing test',
    pins: { 0: 'Input', 1: 'Short', 2: 'Long' },
    hint: 'The first frame teaches Echo. The second repeats a probe 40 times. Compare old and new counters on the same input. The limit case has two valid interpretations.',
  },
  blank: {
    title: 'New program',
    programs: ['', ''],
    data: ['', ''],
    clocks: 128,
    pins: { 0: 'Signal' },
    hint: 'Write a program on A, B or both. Start with drive 1 1 @16 followed by halt. Download the assembled bytes to use with tools/host.py.',
  },
};
function presetSpec(key) {
  const p = presets[key];
  if (key === 'shuffle') return { recall: 'script', seed: 0xa25 };
  if (key === 'period') return { recall: 'clock11' };
  if (key === 'trials') return { recall: 'phase8' };
  if (key === 'recall') return { recall: 'move' };
  if (key === 'vigil') return { query: { history: true, vigil: true, device: 'banks_exception', audit: false } };
  if (key === 'history') return { query: { history: true, device: 'banks', audit: false } };
  if (key === 'query') return { query: { device: 'a', audit: false } };
  if (key === 'consensus') return { echo: syncStream('twins', 87) };
  if (key === 'sync') return { echo: syncStream('noise', 92) };
  if (key === 'recover') return { echo: recovery('restart', 88) };
  if (key === 'echo') return { echo: { ...teacher('slip'), command: 89 } };
  return {
    src: p.programs.map((k) => (k ? examples[k] : '')),
    data: p.data.slice(),
    clocks: p.clocks,
    input: 0,
  };
}
