// SPDX-License-Identifier: MIT
`default_nettype none
// A single retry. Use ten (width, repetitions) pairs in the offline
// program image. The original shift path appends one six-bit chunk.
module recall(
    input wire clk, clear, ready, alarm, failed, client, sweep, diagnose, mismatch, shuffle,
    input wire [1:0] cards,
    output wire draw,
    input wire start, accept, high,
    input wire [5:0] width, newest, copies, oldest, times,
    input wire [8:0] low,
    output wire shift, increment, restart, external, private_high, stop,
    output wire [5:0] data,
    output reg [3:0] phase, passes,
    output wire [4:0] period
);
    localparam LIVE=0, RESTORED=1, COOL=8, TRAIN=9, PLAY=10, DRAIN=11,
               REJECT=12, LOST=13, RELAPSE=14, BUSY=15;
    reg [3:0] runs, saved_runs;
    // Count the elapsed clocks from the first high, modulo 2*3*5*7.
    // A repeat may start on this edge if elapsed+1 is coprime to 210.
    // A fixed stride with that property visits all phases for periods 2..8.
    reg [7:0] elapsed;
    wire [7:0] advance = elapsed == 209 ? 8'd0 : elapsed + 1'b1;
    reg aligned;
    always @* begin
        case (elapsed)
            0,10,12,16,18,22,28,30,36,40,42,46,
            52,58,60,66,70,72,78,82,88,96,100,102,
            106,108,112,120,126,130,136,138,142,148,150,156,
            162,166,168,172,178,180,186,190,192,196,198,208: aligned = 1;
            default: aligned = 0;
        endcase
    end
    // Diagnosis adds the two remaining primes through 16. All clocks
    // between successive starts count, including the final idle clock.
    reg [7:0] timer;
    reg [3:0] mod11, mod13;
    wire slot = aligned && (!diagnose || (mod11 != 10 && mod13 != 12));
    localparam SEARCH=0, MEASURE=1, SHIFT=2, RETURN=3;
    reg [1:0] stage;
    reg dirty, identified, extending;
    reg [3:0] span;  // candidate period minus one
    wire hit = dirty || mismatch;
    wire last = passes == span;
    wire exhausted = passes == 15;
    // A failure makes the attempt ineligible for restoration forever.
    // In SHIFT delay the predicted third hit one clock. Then add p-1
    // to the next interval to return to the original phase.
    // During MEASURE each word is timed modulo its distance from
    // the last fault. At the next fault keep this counter running.
    // Its zero phase is now the inferred failing start phase.
    reg [3:0] wheel;
    wire [3:0] limit = stage == MEASURE ? passes : span;
    wire wraps = wheel == limit;
    wire play_card = shuffle && stage == SHIFT;
    wire choose = play_card || (shuffle && stage == MEASURE && hit && passes != 0);
    // A repeat of a clean answer need not repeat its timing.
    // Alternate the two good phases when the period permits it.
    wire alternate = play_card && !passes[0] && span > 1;
    wire target = cards[1] ? wraps : wheel == {3'b0,alternate};
    wire finish = play_card ? (hit != cards[0] || exhausted) :
                  stage == SEARCH ? exhausted && !hit :
                  stage == MEASURE ? (hit ? passes == 0 : exhausted) :
                  stage == SHIFT ? hit : hit || last;
    wire more = diagnose ? !finish : sweep && passes < 7;
    wire challenge = diagnose && !shuffle && stage == SHIFT &&
                     (passes + 1'b1 == span || last);
    wire pause = more && (choose ? !target : !(diagnose && extending) && (!slot || challenge));
    wire boundary = phase == DRAIN && timer == 1 && !pause && !client && !alarm;
    assign draw = boundary && choose && more;
    assign period = identified ? {1'b0,span} + 5'd1 : 5'd0;

    wire rotate = sweep && (phase == PLAY || phase == DRAIN);
    reg [4:0] padding;
    reg [5:0] remaining;
    reg bad, append_count, sending;
    wire record = phase == LIVE && ready && !bad && accept;
    wire same = runs != 0 && width == newest;
    wire overflow = same ? copies == 63 : runs == 10;
    wire append_width = record && !same && !overflow;
    assign increment = record && same && !overflow;
    assign shift = (sweep && phase == DRAIN && padding != 0) ||
                   append_width || append_count || (phase == COOL && padding != 0) ||
                   (phase == PLAY && remaining == 0 && timer >= 73);
    assign data = rotate ? oldest : append_width ? width : append_count ? 6'd1 : 0;
    assign restart = phase == COOL;
    assign external = phase == LIVE || phase == RESTORED;
    assign private_high = phase == PLAY && sending;
    assign stop = phase >= REJECT;

    always @(posedge clk) begin
        if (clear || !shuffle || phase == TRAIN || (boundary && !draw))
            wheel <= 0;
        else if (phase == PLAY || phase == DRAIN)
            wheel <= wraps ? 4'd0 : wheel + 1'b1;
    end

    always @(posedge clk) begin
        if (clear || phase == TRAIN) begin
            mod11 <= 0;
            mod13 <= 0;
            dirty <= 0;
            stage <= SEARCH;
            span <= 0;
            identified <= 0;
            extending <= 0;
        end else if (diagnose && (phase == PLAY || phase == DRAIN)) begin
            mod11 <= mod11 == 10 ? 0 : mod11 + 1'b1;
            mod13 <= mod13 == 12 ? 0 : mod13 + 1'b1;
            if (mismatch) dirty <= 1;
            if (phase == DRAIN && timer == 1 && slot && challenge && more)
                extending <= 1;
            if (boundary) begin
                dirty <= 0;
                extending <= 0;
                mod11 <= 0;
                mod13 <= 0;
                if (stage == SEARCH && hit) stage <= MEASURE;
                if (stage == MEASURE && hit && !finish) begin
                    span <= passes;
                    stage <= SHIFT;
                end
                if (!shuffle && stage == SHIFT && last && !hit) stage <= RETURN;
                if (play_card && exhausted) identified <= hit == cards[0];
                if (stage == RETURN && last && hit) identified <= 1;
            end
        end
    end

    always @(posedge clk) begin
        if (clear) begin
            phase <= LIVE;
            elapsed <= 0;
            passes <= 0;
            saved_runs <= 0;
            sending <= 0;
            bad <= 0;
            runs <= 0;
            append_count <= 0;
            timer <= 0;
            remaining <= 0;
            padding <= 0;
        end else begin
            append_count <= append_width;
            case (phase)
                LIVE: begin
                    if (ready && start) begin
                        if (low >= 196) begin
                            bad <= 0;
                            runs <= 0;
                        end else if (low != 74) bad <= 1;
                    end
                    if (ready && high && width == 63) bad <= 1;
                    if (record && overflow) bad <= 1;
                    if (append_width) runs <= runs + 1'b1;
                    if (alarm) begin
                        // Only attribute a mismatch inside the response window.
                        if (bad || runs == 0 || low < 7 || low > 65 || client)
                            phase <= LOST;
                        else begin
                            phase <= COOL;
                            saved_runs <= runs;
                            timer <= 196;
                            padding <= 5'd20 - {runs,1'b0};
                        end
                    end
                end
                RESTORED: if (alarm) phase <= RELAPSE;
                COOL: begin
                    if (client) phase <= BUSY;
                    else if (timer == 1) phase <= TRAIN;
                    else timer <= timer - 1'b1;
                    if (padding != 0) padding <= padding - 1'b1;
                end
                TRAIN: begin
                    if (client) phase <= BUSY;
                    else if (alarm || failed) phase <= REJECT;
                    else if (ready) begin
                        phase <= PLAY;
                        padding <= 20;
                        elapsed <= 0;
                        sending <= 1;
                        timer <= {2'b0,oldest};
                        remaining <= times;
                    end
                end
                PLAY: begin
                    elapsed <= advance;
                    // Rotate one pair per consumed run. Finish the
                    // 20-chunk revolution during the idle drain.
                    if (shift) padding <= padding - 1'b1;
                    if (client) phase <= BUSY;
                    else if (alarm) phase <= REJECT;
                    else if (timer != 1) timer <= timer - 1'b1;
                    else if (sending) begin
                        sending <= 0;
                        remaining <= remaining - 1'b1;
                        timer <= 74;
                        if (remaining == 1) begin
                            runs <= runs - 1'b1;
                            if (runs == 1) begin
                                phase <= DRAIN;
                                timer <= 196;
                            end
                        end
                    end else begin
                        sending <= 1;
                        timer <= {2'b0,oldest};
                        if (remaining == 0) remaining <= times;
                    end
                end
                DRAIN: begin
                    elapsed <= advance;
                    if (padding != 0) padding <= padding - 1'b1;
                    if (boundary) begin
                        if (play_card) passes <= passes + 1'b1;
                        else if (diagnose && (hit || (stage == SHIFT && last))) passes <= 0;
                        else passes <= passes + 1'b1;
                    end
                    if (client) phase <= BUSY;
                    else if (alarm) phase <= REJECT;
                    else if (timer == 1 && pause)
                        timer <= !choose && slot && last ? {4'd0,span} : 8'd1;
                    else if (timer == 1 && more) begin
                        phase <= PLAY;
                        sending <= 1;
                        runs <= saved_runs;
                        timer <= {2'b0,oldest};
                        remaining <= times;
                        padding <= 20;
                        elapsed <= 0;
                    end else if (timer == 1 && diagnose && stage != SEARCH) phase <= REJECT;
                    else if (timer == 1) phase <= RESTORED;
                    else timer <= timer - 1'b1;
                end
                default: phase <= phase;
            endcase
        end
    end
endmodule
`default_nettype wire
