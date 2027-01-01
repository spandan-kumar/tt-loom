// SPDX-License-Identifier: MIT
`default_nettype none
// The two header states live above the payload range in the same counter.
// A candidate gap interrupts any packet. Only a confirmed header starts one.
module framer(
    input wire clk, clear, heal, cautious, level,
    input wire [8:0] low_run, input wire [7:0] width,
    output wire wake, slot, last, output reg damaged
);
    reg [5:0] left;
    reg wide;
    reg [6:0] reference;
    wire start = level && width == 0;
    wire fall = !level && width != 0;
    wire gap = !level && low_run == (cautious ? 351 : heal ? 159 : 191);
    wire first_ok = width >= 8 && width <= 63;
    wire second_ok = width >= 32 && width <= 127;
    wire data = left != 0 && left <= 40;
    // A missing high merges two low intervals. A missing low can
    // similarly merge highs. Skip both symbols only on visible overflow.
    // For measured low L and the specified skew, any legal high is at
    // most 2*max(27,L)+1. A larger ratio can expose a deleted space.
    wire pair_lost = wide || width > 180 || width[7:1] > reference;
    assign wake = heal ? (left == 41 && fall && second_ok) : gap;
    assign last = left == 1;
    assign slot = data && !(heal && pair_lost);
    always @(posedge clk) begin
        if (clear) begin
            left <= 0;
            wide <= 0;
            reference <= 0;
            damaged <= 0;
        end else begin
            if (start) begin
                wide <= low_run >= 96;
                reference <= low_run < 27 ? 7'd27 : low_run[6:0];
            end
            if (gap) begin
                left <= 42;
                if (heal && data) damaged <= 1;
            end else if (fall && left != 0) begin
                if (heal && ((left == 42 && !first_ok) || (left == 41 && !second_ok))) begin
                    left <= 0;
                    damaged <= 1;
                end else if (heal && data && pair_lost) begin
                    left <= left > 1 ? left - 6'd2 : 0;
                    damaged <= 1;
                end else begin
                    left <= left - 1'b1;
                    if (wake) damaged <= 0;
                end
            end
        end
    end
endmodule
`default_nettype wire
