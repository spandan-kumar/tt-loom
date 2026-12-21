// SPDX-License-Identifier: MIT
`default_nettype none
// Occupancy and four parallel support counts. The smallest occupied
// bin determines which of the candidate thresholds can be trusted.
module skew(input wire clk, input wire clear, input wire valid, input wire [4:0] q,
            output wire ready, output wire fault, output wire [4:0] cut);
    reg [5:0] count, n12, n14, n15, n16;
    reg [31:0] seen;
    wire done = count == 40;
    always @(posedge clk) begin
        if (clear) begin
            count <= 0;
            n12 <= 0;
            n14 <= 0;
            n15 <= 0;
            n16 <= 0;
            seen <= 0;
        end else if (valid && !done) begin
            count <= count + 1'b1;
            if (q <= 12) n12 <= n12 + 1'b1;
            if (q <= 14) n14 <= n14 + 1'b1;
            if (q <= 15) n15 <= n15 + 1'b1;
            if (q <= 16) n16 <= n16 + 1'b1;
            seen <= seen | (32'b1 << q);
        end
    end

    wire low = |seen[8:4];
    wire [4:0] split = low ? 12 : seen[9] ? 14 : seen[10] ? 15 : 16;
    wire [5:0] support = low ? n12 : seen[9] ? n14 : seen[10] ? n15 : n16;
    // Ticks 13..16 may be short or long. Assign them only after training.
    wire [16:4] s = {seen[16] && split == 16, seen[15] && split >= 15,
                     seen[14:13] & {2{!low}}, seen[12:4]};
    wire [31:13] t = {seen[31:17], seen[16] && split < 16, seen[15] && split < 15,
                      seen[14:13] & {2{low}}};

    // Reject incompatible endpoints within either group and across the gap.
    wire short_bad = (s[4] && |s[16:9]) || (s[5] && |s[16:10]) ||
                     (s[6] && |s[16:11]) || (s[7] && |s[16:12]) ||
                     (s[8] && |s[16:13]) || (s[9] && |s[16:15]) || (s[10] && s[16]);
    wire long_bad = (t[13] && |t[31:19]) || (t[14] && |t[31:21]) ||
                    (t[15] && |t[31:22]) || (t[16] && |t[31:23]) ||
                    (t[17] && |t[31:24]) || (t[18] && |t[31:26]) ||
                    (t[19] && |t[31:27]) || (t[20] && |t[31:29]) ||
                    (t[21] && |t[31:30]) || (t[22] && t[31]);
    wire near = (s[8] && t[13]) || (s[9] && |t[14:13]) ||
                (s[10] && |t[15:13]) || (s[11] && |t[16:13]) ||
                (|s[13:12] && |t[17:13]) || (s[14] && |t[18:13]) ||
                (|s[16:15] && |t[19:13]);
    wire qualified = !(|seen[3:0] || short_bad || long_bad || near) &&
                     support >= 4 && support <= 36;
    assign ready = done && qualified;
    assign fault = done && !qualified;
    assign cut = ready ? split : 0;
endmodule
`default_nettype wire
