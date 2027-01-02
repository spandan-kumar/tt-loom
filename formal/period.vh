    // Arbitrary one-step properties over the private diagnostic controller.
    wire private_step = diagnose && (phase == PLAY || phase == DRAIN);
    (* keep *) wire safe_reset = period == 0 && stage == SEARCH && !dirty && !extending;
    (* keep *) wire observed = private_step && (stage != SEARCH || hit);
    (* keep *) wire marked = stop || (!external && (dirty || stage != SEARCH));
    (* keep *) wire waiting_first = private_step && stage == SEARCH && passes != 15;
    (* keep *) wire prior_fault = private_step && stage != SEARCH;
    (* keep *) wire sealed = !external && stage != SEARCH;
    (* keep *) wire begin_measure = diagnose && boundary && stage == SEARCH && hit;
    (* keep *) wire measuring = stage == MEASURE && passes == 0 && phase == PLAY;
    (* keep *) wire begin_test = diagnose && boundary && stage == MEASURE && hit && passes != 0;
    (* keep *) wire measuring_now = phase == PLAY && stage == SHIFT && passes == 0;
    (* keep *) wire probing = !shuffle && diagnose && phase == DRAIN && timer == 1 && !alarm && !client &&
                              stage == SHIFT && !hit && !extending && slot && span != 0;
    (* keep *) wire nudge = probing && passes + 1'b1 == span;
    (* keep *) wire compensate = probing && last;
    (* keep *) wire extra_tick = phase == DRAIN && timer == 1 && extending;
    (* keep *) wire extra_span = phase == DRAIN && timer == {4'b0,span} && extending;
    (* keep *) wire release_shift = !shuffle && diagnose && boundary && stage == SHIFT && last && !hit;
    (* keep *) wire recheck = phase == PLAY && stage == RETURN && !extending && passes == 0;
    (* keep *) wire impostor = !shuffle && diagnose && boundary && !identified && stage == SHIFT && hit;
    (* keep *) wire unresolved = phase == REJECT && period == 0;
    (* keep *) wire timed_out = diagnose && boundary && !identified && stage == MEASURE && !hit && passes == 15;
    (* keep *) wire exact = diagnose && boundary && stage == RETURN && last && hit;
    (* keep *) wire report = phase == REJECT && period == {1'b0,span} + 5'd1;
    (* keep *) wire no_match = !shuffle && private_step && !identified && !exact;
    (* keep *) wire aborting = private_step && client && !identified;
    (* keep *) wire stopped_busy = phase == BUSY && period == 0;
    (* keep *) wire good = diagnose && boundary && stage == SEARCH && !hit && passes == 15;
    (* keep *) wire reconnected = phase == RESTORED;
    (* keep *) wire walking = private_step && !boundary;
    reg [3:0] old11, old13, prior_pass;
    always @(posedge clk) begin
        old11 <= mod11;
        old13 <= mod13;
        prior_pass <= passes;
    end
    (* keep *) wire step_ok = mod11 == (old11 == 10 ? 4'd0 : old11 + 4'd1) &&
                              mod13 == (old13 == 12 ? 4'd0 : old13 + 4'd1);
    (* keep *) wire stored = measuring_now && span == prior_pass;
    (* keep *) wire slot_ok = slot == (aligned && (!diagnose || (mod11 != 10 && mod13 != 12)));
