// SPDX-License-Identifier: MIT
`default_nettype none
// Countdown to the next sixteenth of a reference pulse, retaining overshoot.
module normalize(input wire clk, input wire clear, input wire start,
                 input wire [6:0] low, input wire high, output wire [5:0] value);
    reg [6:0] period, remaining;
    reg [4:0] ticks;
    wire cross_now = remaining <= 7'd16;
    // Subtraction wraps modulo 128. The corrected result lies in 1..period.
    wire [6:0] next_distance = remaining - 7'd16 + (cross_now ? period : 7'd0);

    always @(posedge clk) begin
        if (clear) begin
            ticks <= 0;
            period <= 0;
            remaining <= 0;
        end else if (start) begin
            period <= low;
            remaining <= low == 16 ? 7'd16 : low - 7'd16;
            ticks <= {4'd0, low == 16};
        end else if (high) begin
            remaining <= next_distance;
            if (cross_now && !(&ticks)) ticks <= ticks + 1'b1;
        end
    end

    // Keep 16..22 within four codes for long sensor marks. Seven
    // increments must still separate distinct modes by at least five.
    wire [5:0] t = {1'b0,ticks};
    assign value = ticks < 8  ? 6'd8 + t :
                   ticks < 16 ? 6'd4 + t + (t >> 1) :
                   ticks < 19 ? 6'd12 + t :
                   ticks < 22 ? 6'd11 + t :
                                6'd10 + t;
endmodule
`default_nettype wire
