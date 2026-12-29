// SPDX-License-Identifier: MIT
`default_nettype none
// Only a complete fit can start service. A diverse frame can renew it. The old
// fit never labels a new pulse. Each frame builds its own certificates.
module recover(
    input wire clk, clear, wake, valid,
    input wire [4:0] q,
    input wire ready, fault,
    input wire [4:0] cut,
    output wire locked,
    output wire [4:0] threshold,
    output wire allow
);
    reg recent, prior;
    wire fit = ready && !fault && cut >= 12 && cut <= 16;
    // A wide timing spread can fail the stationary fit even when both
    // classes have ample unambiguous support. Never bootstrap from it.
    reg [1:0] shorts, longs;
    wire renew = fit || (locked && fault && &shorts && &longs);
    always @(posedge clk) begin
        if (clear || wake) begin
            shorts <= 0;
            longs <= 0;
        end else if (valid) begin
            if (q >= 4 && q <= 12 && !(&shorts)) shorts <= shorts + 1'b1;
            if (q >= 17 && !(&longs)) longs <= longs + 1'b1;
        end
    end
    always @(posedge clk) begin
        if (clear) begin
            recent <= 0;
            prior <= 0;
        end else if (wake) begin
            recent <= renew;
            prior <= recent;
        end
    end
    assign locked = recent || prior;

    // For each disputed count 13..16, count witnesses that rule out
    // a long (short vote) or a short (long vote). Saturate at three.
    wire low_band = q >= 4 && q <= 12;
    wire [3:0] short_vote, long_vote;
    assign short_vote[0] = (low_band && q >= 9)  || q >= 19;
    assign short_vote[1] = (low_band && q >= 9)  || q >= 21;
    assign short_vote[2] = (low_band && q >= 10) || q >= 22;
    assign short_vote[3] = (low_band && q >= 11) || q >= 23;
    assign long_vote[0] = (low_band && q <= 8)  || q == 17;
    assign long_vote[1] = (low_band && q <= 8)  || (q >= 17 && q <= 18);
    assign long_vote[2] = (low_band && q <= 9)  || (q >= 17 && q <= 19);
    assign long_vote[3] = (low_band && q <= 10) || (q >= 17 && q <= 19);
    wire [7:0] vote = {long_vote, short_vote};
    wire [7:0] enough;
    genvar i;
    generate for (i=0; i<8; i=i+1) begin : tally
        reg [1:0] n;
        assign enough[i] = &n;
        always @(posedge clk) begin
            if (clear || wake) n <= 0;
            else if (valid && vote[i] && !enough[i]) n <= n + 1'b1;
        end
    end endgenerate
    // Short evidence is a prefix, long evidence a suffix. Silence both
    // the unresolved gap and any overlap caused by inconsistent data.
    wire [4:0] lower = enough[3] ? 16 : enough[2] ? 15 :
                       enough[1] ? 14 : enough[0] ? 13 : 12;
    wire [4:0] upper = enough[4] ? 12 : enough[5] ? 13 :
                       enough[6] ? 14 : enough[7] ? 15 : 16;
    assign threshold = locked ? lower : 0;
    assign allow = valid && locked && !clear && !wake && q >= 4 &&
                   ((q <= lower) != (q > upper));
endmodule
`default_nettype wire
