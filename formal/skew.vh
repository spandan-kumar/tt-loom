// SPDX-License-Identifier: MIT
// Inserted by skew.py in a temporary copy. Choose one fixed pair of
// containing intervals, then allow arbitrary symbols in either interval.
    (* anyconst *) reg [5:0] choice;
    reg [19:0] endpoints;
    always @* begin
        case (choice)
            // BANDS
            default: endpoints = 0;
        endcase
    end
    wire [4:0] a, b, c, d;
    assign {a,b,c,d} = endpoints;
    wire [31:0] small_mask = (32'hffffffff << a) & (32'hffffffff >> (31-b));
    wire [31:0] large_mask = (32'hffffffff << c) & (32'hffffffff >> (31-d));
    wire small_q = q >= a && q <= b;
    wire large_q = q >= c && q <= d;
    (* keep *) wire premise = a != 0;
    (* keep *) wire admissible = clear || !valid || small_q || large_q;
    reg [5:0] total, shorts;
    always @(posedge clk)
        if (clear) begin
            total <= 0;
            shorts <= 0;
        end else if (valid && total < 40) begin
            total <= total + 1'b1;
            shorts <= shorts + small_q;
        end
    // Any threshold in the empty gap counts exactly the short inputs.
    (* keep *) wire invariant = total == count && total <= 40 && shorts <= total &&
        (seen & ~(small_mask | large_mask)) == 0 &&
        (|(seen & small_mask)) == (shorts != 0) &&
        (|(seen & large_mask)) == (total != shorts) &&
        (b > 12 || c <= 12 || shorts == n12) &&
        (b > 14 || c <= 14 || shorts == n14) &&
        (b > 15 || c <= 15 || shorts == n15) &&
        (b > 16 || c <= 16 || shorts == n16);
    wire supported = shorts >= 4 && shorts <= 36;
    (* keep *) wire outcome = total < 40 ? !(ready || fault) :
        !supported || (ready && !fault && b <= cut && cut < c);
