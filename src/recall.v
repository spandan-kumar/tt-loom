// SPDX-License-Identifier: MIT
`default_nettype none
// A single retry. Use ten (width, repetitions) pairs in the offline
// program image. The original shift path appends one six-bit chunk.
module recall(
    input wire clk, clear, ready, alarm, failed, client,
    input wire start, accept, high,
    input wire [5:0] width, newest, copies, oldest, times,
    input wire [8:0] low,
    output wire shift, increment, restart, external, private_high, stop,
    output wire [5:0] data,
    output reg [3:0] phase
);
    localparam LIVE=0, RESTORED=1, COOL=8, TRAIN=9, PLAY=10, DRAIN=11,
               REJECT=12, LOST=13, RELAPSE=14, BUSY=15;
    reg [3:0] runs;
    reg [4:0] padding;
    reg [7:0] timer;
    reg [5:0] remaining;
    reg bad, append_count, sending;
    wire record = phase == LIVE && ready && !bad && accept;
    wire same = runs != 0 && width == newest;
    wire overflow = same ? copies == 63 : runs == 10;
    wire append_width = record && !same && !overflow;
    assign increment = record && same && !overflow;
    assign shift = append_width || append_count || (phase == COOL && padding != 0) ||
                   (phase == PLAY && remaining == 0 && timer >= 73);
    assign data = append_width ? width : append_count ? 6'd1 : 0;
    assign restart = phase == COOL;
    assign external = phase == LIVE || phase == RESTORED;
    assign private_high = phase == PLAY && sending;
    assign stop = phase >= REJECT;

    always @(posedge clk) begin
        if (clear) begin
            phase <= LIVE;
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
                        sending <= 1;
                        timer <= {2'b0,oldest};
                        remaining <= times;
                    end
                end
                PLAY: begin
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
                    if (client) phase <= BUSY;
                    else if (alarm) phase <= REJECT;
                    else if (timer == 1) phase <= RESTORED;
                    else timer <= timer - 1'b1;
                end
                default: phase <= phase;
            endcase
        end
    end
endmodule
`default_nettype wire
