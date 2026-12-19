// SPDX-License-Identifier: MIT
// Formal-only reference counters. Inserted inside the production module.
// The two centers are fixed over the transition, the order is arbitrary.
    (* anyconst *) reg [5:0] small_center, large_center;
    reg [5:0] seen, shorts;
    reg a_is_short;
    function fits;
        input [5:0] value, center;
        begin
            fits = value + 7'd2 >= {1'b0,center} && {1'b0,value} <= center + 7'd2;
        end
    endfunction
    wire s = fits(width, small_center);
    wire l = fits(width, large_center);
    (* keep *) wire premise = small_center >= 6 && small_center <= 42 &&
                   {1'b0,large_center} >= small_center + 7'd12;
    (* keep *) wire admissible = clear || !valid || (s || l);
    always @(posedge clk) begin
        if (clear) begin
            seen <= 0;
            shorts <= 0;
            a_is_short <= 0;
        end else if (valid && seen < 40) begin
            if (!seen) a_is_short <= s;
            seen <= seen + 1'b1;
            shorts <= shorts + s;
        end
    end
    wire [5:0] ca = a_is_short ? small_center : large_center;
    wire [5:0] cb = a_is_short ? large_center : small_center;
    wire inv_a = hits_a == 0 ? (a_lo == 63 && a_hi == 0) :
                  (a_lo <= a_hi && fits(a_lo,ca) && fits(a_hi,ca));
    wire inv_b = hits_a == seen ? (b_lo == 63 && b_hi == 0) :
                  (b_lo <= b_hi && fits(b_lo,cb) && fits(b_hi,cb));
    (* keep *) wire invariant = count == seen && seen <= 40 && shorts <= seen &&
                     (seen == 0 || hits_a != 0) &&
                     hits_a == (a_is_short ? shorts : seen-shorts) && inv_a && inv_b;
    wire enough = shorts >= 4 && shorts <= 36;
    (* keep *) wire outcome = seen < 40 ? !(ready || fault) :
                   enough ? (ready && !fault && {1'b0,cut} >= small_center + 7'd3 &&
                             cut + 7'd3 < {1'b0,large_center}) : (!ready && fault);

    // Converse. No restriction on widths. Track any one sample selected by
    // the solver and show the final result covers it. The witnesses for
    // the two centers depend only on the final endpoints, never on pick.
    (* anyseq *) reg pick;
    reg picked, group_a;
    reg [5:0] sample_width, members;
    always @(posedge clk) begin
        if (clear) begin
            picked <= 0;
            members <= 0;
        end else if (valid && seen < 40) begin
            if (joins_a) members <= members + 1'b1;
            if (pick) begin
                sample_width <= width;
                group_a <= joins_a;
                picked <= 1;
            end
        end
    end
    wire interval_a = hits_a == 0 ? (a_lo == 63 && a_hi == 0) :
                      (a_lo <= a_hi && {1'b0,a_hi} <= a_lo + 7'd4);
    wire interval_b = hits_a == count ? (b_lo == 63 && b_hi == 0) : b_lo <= b_hi;
    wire member_a = hits_a != 0 && a_lo <= sample_width && sample_width <= a_hi;
    wire member_b = hits_a < count && b_lo <= sample_width && sample_width <= b_hi;
    (* keep *) wire coverage = count == seen && seen <= 40 &&
                members == hits_a && members <= count && interval_a && interval_b &&
                (!picked || (group_a ? member_a : member_b));
    wire [5:0] left_center = short_max < 8 ? 6 : short_max - 2;
    wire [5:0] right_center = long_min > 61 ? 63 : long_min + 2;
    wire covered = group_a == first_short ? fits(sample_width,left_center) :
                                            fits(sample_width,right_center);
    (* keep *) wire sound = (count < 40 ? !(ready || fault) : (ready ^ fault)) &&
        (!ready || (left_center >= 6 && left_center <= 42 &&
                    {1'b0,right_center} >= left_center + 7'd12 &&
                    members >= 4 && members <= 36 && (!picked || covered)));
