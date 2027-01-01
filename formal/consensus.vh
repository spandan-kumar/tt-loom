    // Auxiliary symbolic inputs describe a possible pair behind this fall.
    // No assumption on the observed label or on earlier votes.
    (* anyconst *) reg [6:0] a, b;
    (* anyconst *) reg [7:0] x, y;
    wire [8:0] first = {2'b0,a} + {1'b0,x};
    wire [8:0] second = {2'b0,b} + {1'b0,y};
    wire legal = minimum >= 27 && a >= 21 && b >= 21 && x >= 6 && y >= 6 &&
                 first >= {1'b0,minimum} && second >= {1'b0,minimum};
    wire mark = {2'b0,saved} == first + {2'b0,b} && width == y;
    wire gap = saved == a && {1'b0,width} == second + {1'b0,x};
    // Restrict to totals which can reach the decision unit without saturation.
    wire merged = legal && x <= 163 && y <= 163 && (mark || gap);
    (* keep *) wire caught = !merged || possible;
    // Long trailing marks require >=21 high clocks. For a missing mark
    // the denominator only increases, so a trailing short still has q <=16.
    (* keep *) wire no_short_error = !(merged && allow && q <= 12 && y >= 21);
    (* keep *) wire no_long_error = !(merged && gap && allow && q >= 17);
    (* keep *) wire no_trailer = !(suspect && last && allow);
    (* keep *) wire no_guess = !(allow && (q < 4 || (q > 12 && q < 17)));
    (* keep *) wire fresh = flags[4:1] == 0;
    (* keep *) wire reset_ok = !locked && floor_time == 127 && longest == 0 && fresh;
    (* keep *) wire bounds = floor_time >= 27;
    (* keep *) wire uncertain = accepted && locked && possible;
    (* keep *) wire remembered = suspect;
    (* keep *) wire live = locked;
    (* keep *) wire safe_hold = !broken || !allow;
    reg [6:0] old_floor, old_max;
    always @(posedge clk) begin
        old_floor <= floor_time;
        old_max <= longest;
    end
    (* keep *) wire frozen = locked && old_floor == floor_time && old_max == longest;
