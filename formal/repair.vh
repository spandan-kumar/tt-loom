// SPDX-License-Identifier: MIT

    // True history in an independent delay queue. A legal source changes
    // only after its high or low dwell has expired.
    (* anyseq *) reg target;
    reg [4:0] history;
    reg [3:0] observed, wait_left;
    wire change = history[4] != history[3];
    always @(posedge clk) begin
        if (clear) begin
            history <= 0;
            observed <= 0;
            wait_left <= 0;
        end else begin
            history <= {history[3:0],target};
            observed <= {pin, observed[3:1]};
            if (change) wait_left <= history[3] ? 5 : 15;
            else if (wait_left != 0) wait_left <= wait_left - 1'b1;
        end
    end
    wire [4:0] truth = {history[3:0],target};
    wire [4:0] damaged = {observed[0],observed[1],observed[2],observed[3],pin};
    wire [4:0] flips = truth ^ damaged;
    wire stable = (&truth) || !(|truth);
    // Sufficient noise model. Every true edge has four clean samples.
    // A contrary run in stable territory is isolated by four clean
    // samples from the next burst or edge and lasts at most three.
    wire isolated = !flips[0] && !(&flips[3:1]);
    wire start_ok = !wait_left && stable && !(|flips[4:1]);
    (* keep *) wire legal = change ? start_ok :
         (wait_left != 0 || !flips[4] || (stable && isolated));
    wire [3:0] expected_wait = level ? ((age >= 5) ? 0 : 4'd5-age) : 4'd15-age;
    (* keep *) wire invariant = level == history[4] && wait_left == expected_wait &&
            {observed[0],observed[1],observed[2],observed[3]} == pipe;
    (* keep *) wire restored = clean == history[3];
    (* keep *) wire rise = !level && clean;
    (* keep *) wire fall = level && !clean;
