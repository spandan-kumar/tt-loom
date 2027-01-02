    // Model the opt-in setting and arbitrary probe data. The top-level
    // shift register and the teacher are exercised by the pin tests.
    (* keep *) wire active_test = diagnose && shuffle && sweep && (phase == PLAY || phase == DRAIN);
    (* keep *) wire exposed = active_test && (stage != SEARCH || hit);
    (* keep *) wire contained = !external && (dirty || stage != SEARCH || stop);
    (* keep *) wire armed = active_test && phase == DRAIN && timer == 1 && !alarm && !client;
    (* keep *) wire first = armed && stage == MEASURE && hit && passes != 0;
    (* keep *) wire card = armed && stage == SHIFT;
    (* keep *) wire expect_more = (card && hit == cards[0] && !exhausted) || first;
    // SHIFT is entered only at a recurrence distance of at least two.
    (* keep *) wire valid = stage != SHIFT || span != 0;
    (* keep *) wire valid_step = active_test && valid;
    (* keep *) wire fire = expect_more && draw && valid;
    (* keep *) wire stay = expect_more && !draw;
    (* keep *) wire refused = card && !identified && hit != cards[0];
    (* keep *) wire match_end = card && hit == cards[0] && exhausted;
    (* keep *) wire held_off = phase == REJECT && period == 0;
    (* keep *) wire confirmed = phase == REJECT && period == {1'b0,span} + 5'd1;
    (* keep *) wire no_estimate = active_test && stage != RETURN && !identified && !match_end;
    (* keep *) wire interrupted = active_test && client && !identified;
    (* keep *) wire busy_stop = phase == BUSY && period == 0;
    (* keep *) wire positioning = active_test && (!boundary || draw);
    (* keep *) wire new_word = active_test && boundary && !draw;
    (* keep *) wire slot_rule = !expect_more || (draw == (cards[1] ?
        wheel == (first ? passes : span) :
        (first || passes[0] || span < 2 ? wheel == 0 : wheel == 1)));
    (* keep *) wire takes_one = !active_test || !draw || (expect_more && phase == DRAIN);
    reg [3:0] old_pos, old_limit, old_index;
    reg was_first, wanted, other;
    always @(posedge clk) begin
        old_pos <= wheel;
        old_limit <= stage == MEASURE ? passes : span;
        old_index <= passes;
        was_first <= first;
        wanted <= cards[1];
        other <= !first && !passes[0] && span >= 2;
    end
    (* keep *) wire positioned = wheel == (old_pos == old_limit ? 4'd0 : old_pos + 4'd1);
    (* keep *) wire landed = phase == PLAY && stage == SHIFT && !external &&
        passes == (was_first ? 4'd0 : old_index + 4'd1) && span == old_limit &&
        wheel == (wanted ? 4'd0 : other ? 4'd2 : 4'd1);
    (* keep *) wire waiting = phase == DRAIN && timer == 1 && passes == old_index;
