    // One arbitrary controller step. No reachability assumption on registers.
    (* keep *) wire initial_ok = passes == 0 && elapsed == 0 && phase == LIVE;
    (* keep *) wire in_word = phase == PLAY && !client && !alarm;
    (* keep *) wire last_high = in_word && sending && timer == 1 && remaining == 1 && runs == 1;
    (* keep *) wire before_next = last_high && sweep && passes < 7;
    (* keep *) wire before_last = last_high && sweep && passes == 7;
    (* keep *) wire next_trial = !diagnose && !shuffle &&  phase == DRAIN && timer == 1 && sweep && passes < 7 && aligned && !client && !alarm;
    (* keep *) wire verdict = !diagnose && !shuffle &&  phase == DRAIN && timer == 1 && sweep && passes == 7 && !client && !alarm;
    (* keep *) wire private_phase = phase == PLAY || phase == DRAIN;
    (* keep *) wire must_stay_off = !diagnose && !shuffle &&  private_phase && sweep && passes < 7;
    (* keep *) wire disturbed = private_phase && (alarm || client);
    (* keep *) wire recirculate = sweep && private_phase && shift;
    (* keep *) wire preserved = data == oldest;
    (* keep *) wire turning = phase == DRAIN && sweep && padding > 0 && !client && !alarm && timer > 1;
    wire [7:0] candidate = elapsed + 1'b1;
    (* keep *) wire legal = elapsed < 210;
    (* keep *) wire rule = aligned == (candidate[0] && candidate % 8'd3 != 8'd0 &&
                                      candidate % 8'd5 != 8'd0 && candidate % 8'd7 != 8'd0);
    (* keep *) wire pending = !diagnose && !shuffle &&  phase == DRAIN && timer == 1 && more && !aligned && !client && !alarm;
    reg [7:0] prior;
    reg [3:0] total, size;
    reg [4:0] turns;
    reg [5:0] first_width, first_count;
    always @(posedge clk) begin
        prior <= elapsed;
        total <= passes;
        size <= saved_runs;
        turns <= padding;
        first_width <= oldest;
        first_count <= times;
    end
    (* keep *) wire blocked = phase == DRAIN && timer == 1 && passes == total;
    (* keep *) wire offset = phase == DRAIN && timer == 196;
    (* keep *) wire plain = phase == DRAIN && timer == 196;
    (* keep *) wire advanced = phase == PLAY && private_high && passes == total + 1'b1 &&
        elapsed == 0 && runs == size && padding == 20 && remaining == first_count &&
        timer == {2'b0,first_width};
    (* keep *) wire done = phase == RESTORED && passes == 8;
    (* keep *) wire held = stop && passes == total;
    (* keep *) wire ticked = elapsed == (prior == 209 ? 8'd0 : prior + 1'b1);
    (* keep *) wire rotated = padding == turns - 1'b1;
