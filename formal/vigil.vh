    (* keep *) wire initial_ok = quiet == 0 && pipe == 0 && !fault && cause == 0 && count == 0;
    (* keep *) wire settling = !fault && quiet < 127;
    (* keep *) wire finish = !fault && quiet == 127 && !client && !sample;
    (* keep *) wire early = !fault && quiet < 128 && (client || sample);
    (* keep *) wire stopped = fault && !ready;
    (* keep *) wire premature = stopped && cause == 2;
    (* keep *) wire no_reply = !observe && ready && pipe[2] && !sample;
    (* keep *) wire extra = !observe && ready && !pipe[2] && sample;
    (* keep *) wire missing_ok = stopped && cause == 0;
    (* keep *) wire extra_ok = stopped && cause == 1;
    (* keep *) wire match = ready && pipe[2] == sample;
    (* keep *) wire saturated = count == 63;
    reg [7:0] before_fault;
    reg [2:0] history;
    always @(posedge clk) begin
        before_fault <= {cause,count};
        history <= {history[1:0],predicted};
    end
    (* keep *) wire frozen = stopped && before_fault == {cause,count};
    (* keep *) wire aligned = history[2] == pipe[2];
    (* keep *) wire clean_idle = quiet < 128 && !fault && !client && !sample;
    reg [7:0] next_quiet;
    always @(posedge clk) next_quiet <= quiet + 1'b1;
    (* keep *) wire progress = quiet == next_quiet && !fault;
