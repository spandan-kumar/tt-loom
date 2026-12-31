// SPDX-License-Identifier: MIT
// A proof over the actual parser, independent of payload and initial state.
    (* keep *) wire bound = left <= 42;
    (* keep *) wire quiet = !slot && !wake;
    (* keep *) wire waiting = left == 42;
    (* keep *) wire pending = left == 41;
    (* keep *) wire aligned = left == 40 && !damaged;
    (* keep *) wire confirm = !level && width >= 32 && width <= 127;
    (* keep *) wire release_ok = !level && width >= 8 && width <= 63;
    (* keep *) wire locked_out = !slot && left == 0;
    (* keep *) wire detected = !level && width != 0 && pair_lost && data;
    reg [5:0] expected;
    always @(posedge clk)
        expected <= left >= 2 ? left - 6'd2 : 0;
    (* keep *) wire skipped = damaged && left == expected;
    (* keep *) wire no_false = !wake || (pending && confirm && !slot);
    (* keep *) wire idle = left == 0 && !gap;
