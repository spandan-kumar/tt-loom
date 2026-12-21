// SPDX-License-Identifier: MIT
`default_nettype none
// Countdown to the next fraction of a reference pulse, retaining overshoot.
module normalize(input wire clk, input wire skew_mode, input wire clear, input wire start,
                 input wire [6:0] low, input wire high, output wire [5:0] value,
                 output reg [4:0] ticks);
    reg [6:0] period, remaining;
    // In skew mode a short low could be a clipped reference.
    wire [6:0] reference = skew_mode && low < 27 ? 7'd27 : low;
    wire [6:0] step = skew_mode ? 7'd18 : 7'd16;
    wire cross_now = remaining <= step;
    // Subtraction wraps modulo 128. The corrected result lies in 1..period.
    wire [6:0] next_distance = remaining - step + (cross_now ? period : 7'd0);

    always @(posedge clk) begin
        if (clear) begin
            ticks <= 0;
            period <= 0;
            remaining <= 0;
        end else if (start) begin
            period <= reference;
            remaining <= reference == step ? step : reference - step;
            ticks <= {4'd0, reference == step};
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
