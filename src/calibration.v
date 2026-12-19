// SPDX-License-Identifier: MIT
`default_nettype none
module calibration(
    input wire clk, input wire clear, input wire valid, input wire [5:0] width,
    output wire ready, output wire fault, output wire [5:0] cut
);
    reg [5:0] count, hits_a;
    reg [5:0] a_lo, a_hi, b_lo, b_hi;

    // The first sample opens A. Grow it only while its diameter stays <= 4.
    // Everything else goes to B, whose diameter is checked at the end.
    wire joins_a = (width + 7'd4 >= {1'b0, a_hi}) && (a_lo + 7'd4 >= {1'b0, width});
    wire done = count == 6'd40;
    always @(posedge clk) begin
        if (clear) begin
            count <= 0;
            hits_a <= 0;
            a_lo <= 63;
            a_hi <= 0;
            b_lo <= 63;
            b_hi <= 0;
        end else if (valid && !done) begin
            count <= count + 1'b1;
            if (joins_a) begin
                hits_a <= hits_a + 1'b1;
                if (width < a_lo) a_lo <= width;
                if (width > a_hi) a_hi <= width;
            end else begin
                if (width < b_lo) b_lo <= width;
                if (width > b_hi) b_hi <= width;
            end
        end
    end

    // A can be the short or long population. Split the empty interior.
    wire first_short = a_hi + 7'd8 <= {1'b0, b_lo};
    wire separated = first_short || b_hi + 7'd8 <= {1'b0, a_lo};
    wire supported = hits_a >= 4 && hits_a <= 36;
    wire [5:0] short_max = first_short ? a_hi : b_hi;
    wire [5:0] long_min = first_short ? b_lo : a_lo;
    // A legal short center lies in 6..42, long in short+12..63.
    // With +/-2 jitter the lowest short must be >=4, the highest
    // short <=44 and the lowest long >=16. Together with separation
    // these bounds admit at least one pair of nominal centers.
    wire [5:0] short_min = first_short ? a_lo : b_lo;
    wire possible = short_min >= 4 && short_max <= 44 && long_min >= 16;
    wire qualified = supported && possible && separated && b_lo + 7'd4 >= {1'b0, b_hi};
    // Sum upper halves and carry if both LSBs are set.
    assign cut = short_max[5:1] + long_min[5:1] + {5'd0, short_max[0] & long_min[0]};
    assign ready = done && qualified;
    assign fault = done && !qualified;
endmodule
`default_nettype wire
