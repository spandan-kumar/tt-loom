// SPDX-License-Identifier: MIT
`default_nettype none
// A complete lesson can define a tighter clock contract. Keep the limits
// frozen during service. Only the next qualified header clears uncertainty.
module consensus(
    input wire clk, clear, wake, fit, steady, start, accepted, last,
    input wire [6:0] low,
    input wire [7:0] width,
    input wire [4:0] q,
    output reg locked,
    output wire allow,
    output wire [4:0] flags
);
    reg [6:0] saved, floor_time, longest;
    reg suspect, broken, disputed, withheld;
    wire [8:0] total = {2'b0,saved} + {1'b0,width};
    wire [7:0] minimum = steady ? {1'b0,floor_time} : 8'd27;
    wire [7:0] ceiling = steady ? {1'b0,longest} + 8'd3 : 8'd93;
    wire outside = total < {1'b0,minimum} || {1'b0,saved} > ceiling;
    // A deleted high joins two lows. A deleted low joins two highs.
    // Either way, the observed interval still spans two entire symbols.
    wire possible = total >= {minimum,1'b0} &&
                    ({1'b0,saved} >= minimum + 8'd21 || width >= minimum + 8'd6);
    wire short_bit = q >= 4 && q <= 12;
    wire long_bit = q >= 17;
    // A long high needs at least 21 ticks. A lost gap followed by
    // a long needs at least 6 + 21 + 21. A merged low needs 21 + 6 + 21.
    wire same_short = width < 21 || (saved < 48 && width < 48);
    wire same_long = width < 33;
    wire agreed = (short_bit && (!possible || same_short)) ||
                  (long_bit && (!possible || same_long));
    assign allow = accepted && locked && !broken && !outside &&
                   !(last && suspect) && agreed;
    assign flags = {broken, withheld, disputed, suspect, steady};

    wire [8:0] slack = total > 31 ? total - 9'd4 : 9'd27;
    always @(posedge clk) begin
        if (start) saved <= low;
        if (clear || wake) begin
            suspect <= 0;
            broken <= 0;
            withheld <= 0;
            disputed <= 0;
        end else if (accepted && locked) begin
            if (possible || outside) suspect <= 1;
            if (total < {1'b0,minimum}) broken <= 1;
            if (!allow) withheld <= 1;
            if (!short_bit && !long_bit) disputed <= 1;
        end
        if (clear || (wake && !locked && !fit)) begin
            locked <= 0;
            floor_time <= 127;
            longest <= 0;
        end else if (wake && fit) begin
            locked <= 1;
        end else if (!locked && accepted) begin
            if (slack < {2'b0,floor_time}) floor_time <= slack[6:0];
            if (saved > longest) longest <= saved;
        end
    end
endmodule
`default_nettype wire
