// SPDX-License-Identifier: MIT
// Pick a frame envelope and any genuine count it can produce. Track only
// evidence relevant to that one count. The induction ranges over all picks.
    (* anyconst *) reg [5:0] choice;
    (* anyconst *) reg [4:0] probe;
    reg [19:0] endpoints;
    always @* begin
        case (choice)
            // BANDS
            default: endpoints = 0;
        endcase
    end
    wire [4:0] a,b,c,d;
    assign {a,b,c,d} = endpoints;
    wire long_probe = c <= probe && probe <= d;
    wire genuine = (a <= q && q <= b) || (c <= q && q <= d);
    wire anchor = (q >= 4 && q <= 12) || q == 17 || q >= 23;
    (* keep *) wire premise = a != 0 && ((a <= probe && probe <= b) || long_probe);
    reg [1:0] errors, evidence;
    always @(posedge clk) begin
        if (clear || wake) begin
            errors <= 0;
            evidence <= 0;
        end else if (valid) begin
            if (!genuine && errors != 3) errors <= errors + 1'b1;
            if (genuine && anchor && evidence != 3) evidence <= evidence + 1'b1;
        end
    end
    wire [1:0] s0,s1,s2,s3,l0,l1,l2,l3;
    assign {l3,l2,l1,l0,s3,s2,s1,s0} = counts;
    wire [1:0] yes_s = probe == 13 ? s0 : probe == 14 ? s1 : probe == 15 ? s2 : s3;
    wire [1:0] yes_l = probe == 13 ? l0 : probe == 14 ? l1 : probe == 15 ? l2 : l3;
    wire ambiguous = probe >= 13 && probe <= 16;
    (* keep *) wire invariant =
        s0 >= s1 && s1 >= s2 && s2 >= s3 && l0 <= l1 && l1 <= l2 && l2 <= l3 &&
        (!ambiguous || ((long_probe ? yes_s : yes_l) <= errors &&
                         (long_probe ? yes_l : yes_s) >= evidence));
    wire request = !wake && !clear && locked && valid && q == probe && errors < 3;
    (* keep *) wire outcome =
        (!allow || (!wake && !clear && locked && valid && q >= 4)) &&
        (!request || ((!allow || ((q > threshold) == long_probe)) &&
                      (allow || (ambiguous && evidence != 3))));
