// SPDX-License-Identifier: MIT
// Ribbon. Each pin has a moving bitmap of its future high clocks.
`default_nettype none
// Shares synchronized host command strobes with Loom.
module loom_echo (
    input wire clk, active, clear, write, arm, preset, teach, source, client, watch,
    input wire [5:0] chunk,
    output wire [3:0] out, oe,
    output wire [6:0] status
);
    reg pin_meta, raw_sync;
    reg running, learning, framed, tracking, skew_mode, recovering, healing, builtin_mode;
    reg cautious, steady, asking, thorough, memory_mode, vigil, auto_retry, sweep, diagnose, shuffle;
    reg [14:0] deck;
    wire draw;
    wire mismatch;
    wire [4:0] period;
    wire two_states;
    wire [11:0] learned_row;
    wire interrogate = chunk == 6'h15;
    wire passive = preset && !interrogate;
    wire probe, cloned, learned, failed, monitoring, alarm;
    wire [1:0] cause;
    wire [5:0] served;
    wire [5:0] boundary_width;
    wire [10:0] first_reply, second_reply;
    wire careful = chunk[5:1] == 5'b01011;
    reg [4:0] count;
    reg [129:0] image;
    wire loader = preset && interrogate && active && !running;
    wire seeded = count == 3 && image[17:12] == 32;
    wire recover_key = loader && watch && (seeded ||
                       (count == 1 && (image[5:0] == 1 || image[5:0] == 8 || image[5:0] == 16)));
    wire discover = loader && (count == 0 || recover_key);
    wire tape_shift, increment, reset_query, external, private_high, stopped;
    wire [5:0] tape_data;
    wire [3:0] retry_phase, passes;
    wire retrying = auto_retry && !external;
    wire published = cloned && !retrying;
    wire forwarded = retrying ? private_high : client;

    always @(posedge clk) begin
        if (!active || clear) {pin_meta,raw_sync} <= 0;
        else {pin_meta,raw_sync} <= {source,pin_meta};
    end

    // The host supplies twelve independent choices once per arming.
    // Consume low bit first, then require two clean and two faulty words.
    always @(posedge clk) begin
        if (preset) deck <= {2'b00,image[11:0],1'b0};
        else if (draw) deck <= {1'b1,deck[14:1]};
    end

    // The low chunk also feeds the replay counter. Initialize the entire
    // feedback path so a cold write never depends on unknown old bits.
    // On a preset edge the key and deck above still see the pre-edge image.
    // Count saturates so extra host writes cannot mutate a valid image.
    always @(posedge clk) begin
        if (!active || clear) begin
            image <= 0;
            count <= 0;
            running <= preset;
            learning <= passive;
            asking <= preset && interrogate;
            // A fresh, empty Echo loader (78) before 55 selects state discovery.
            memory_mode <= discover;
            auto_retry <= recover_key;
            sweep <= recover_key && (seeded || image[5:0] != 1);
            diagnose <= recover_key && (seeded || image[5:0] == 16);
            shuffle <= recover_key && seeded;
            // 7B leaves loopback asserted until the 55 command edge.
            vigil <= discover && watch;
            thorough <= preset && interrogate && client;
            cautious <= preset && careful;
            steady <= preset && careful && chunk[0];
            skew_mode <= passive && !chunk[5] && (careful || !chunk[2] || !chunk[0]);
            healing <= passive && !chunk[5] && chunk[2] && (careful || !chunk[0]);
            tracking <= passive && !chunk[5];
            recovering <= preset && !chunk[5] && !chunk[0];
            framed <= passive && (chunk[0] || !chunk[5]);
            builtin_mode <= preset;
        end else if (auto_retry && tape_shift) begin
            image <= {image[123:0],tape_data};
        end else if (auto_retry && increment) begin
            image[5:0] <= image[5:0] + 1'b1;
        end else if (!running) begin
            if (write && count < 22) begin
                image <= {image[123:0],chunk};
                count <= count + 1'b1;
            end
            if ((arm || teach) && count == 22) begin
                running <= 1;
                learning <= teach;
                skew_mode <= teach && !chunk[5] && (!chunk[2] || !chunk[0]);
                healing <= teach && !chunk[5] && chunk[2] && !chunk[0];
                tracking <= teach && !chunk[5];
                recovering <= teach && !chunk[5] && !chunk[0];
                framed <= teach && (chunk[0] || !chunk[5]);
            end
        end
    end


    // No queue or timestamps. The front of each 58-bit register directly
    // drives the current sample. A contribution at F+d spends d-4 shifts
    // reaching that front, including zero shifts when d=4.
    wire [5:0] cut0 = image[117:112];
    wire [5:0] cut1 = image[123:118];
    wire [5:0] cut2 = image[129:124];
    wire [13:0] rows [0:7];
    genvar i;
    generate for (i=0; i<8; i=i+1) begin : decode
        assign rows[i] = image[i*14 +: 14];
    end endgenerate

    reg [7:0] width;
    reg [1:0] symbol;
    reg event_valid, state;
    // The fixed responder emits one three-clock strobe at F+4.
    wire [13:0] row = memory_mode ? {learned_row[11],2'b10,learned_row[10:0]} :
                      asking ? {1'b0,2'b10,symbol[0] ? second_reply : first_reply} :
                      builtin_mode ?
                      {1'b0, symbol[0] ? 2'b10 : 2'b01, 5'd0, 6'd3} :
                      rows[{state,symbol}];
    reg [1:0] mask;
    reg [4:0] lo;
    reg [5:0] hi;
    reg [57:0] ribbon0, ribbon1;

    // In framed mode a long low starts a new packet. Exclude the
    // release and acknowledgment highs, then count exactly 40 data highs.
    reg [8:0] low_run;
    wire clear_path = !active || clear || !running;
    wire restored, wake, slot, damaged, last;
    query learner(.clk(clk), .clear(clear_path || !asking || (auto_retry && reset_query)),
        .thorough(thorough || retrying),
        .memory_mode(memory_mode), .vigil(vigil), .bank(state), .symbol(symbol[0]),
        .learned_row(learned_row), .two(two_states),
        .sample(raw_sync), .probe(probe), .locked(learned), .failed(failed),
        .cut(boundary_width), .first(first_reply), .second(second_reply));
    assign cloned = learned && (!vigil || monitoring);
    wire pin_sync = asking ? (cloned && forwarded) : healing ? restored : raw_sync;
    wire fall = !pin_sync && width != 0;
    wire data_slot = !framed || slot;
    repair filter(.clk(clk), .clear(clear_path || !healing), .pin(raw_sync), .clean(restored));
    framer frame(.clk(clk), .clear(clear_path || !framed), .heal(healing), .cautious(cautious),
                 .level(pin_sync), .low_run(low_run), .width(width),
                 .wake(wake), .slot(slot), .last(last), .damaged(damaged));

    // Sample the reference exactly once. Bad cells still consume one slot,
    // but never change the fitted split or advance the response table.
    wire start = pin_sync && width == 0;
    reg invalid_ref;
    wire [5:0] relative;
    wire [4:0] ticks;
    normalize normalizer(
        .skew_mode(skew_mode), .ticks(ticks),
        .clk(clk), .clear(clear_path || !tracking), .start(start),
        .low(low_run[6:0]), .high(pin_sync), .value(relative)
    );
    wire [5:0] measured = skew_mode ? {1'b0,ticks} : tracking ? relative : width[5:0];
    wire accepted = fall && data_slot &&
                    (!tracking || (!invalid_ref && width >= 6 && width <= 180));
    recall retrainer(
        .clk(clk), .clear(clear_path || !auto_retry), .ready(cloned),
        .alarm(alarm), .failed(failed), .client(client),
        .start(start), .accept(accepted), .high(pin_sync),
        .width(width[5:0]), .low(low_run),
        .newest(image[11:6]), .copies(image[5:0]),
        .oldest(image[119:114]), .times(image[113:108]),
        .shift(tape_shift), .increment(increment), .data(tape_data),
        .restart(reset_query), .external(external), .private_high(private_high),
        .shuffle(shuffle), .cards(deck[1:0]), .draw(draw),
        .diagnose(diagnose), .period(period), .mismatch(mismatch),
        .sweep(sweep), .passes(passes), .phase(retry_phase), .stop(stopped)
    );
    vigil_monitor supervisor(
        .clk(clk), .clear(clear_path || !vigil || !learned),
        .sample(raw_sync), .client(client), .predicted(ribbon1[0]), .request(accepted),
        .observe(diagnose && (retry_phase == 10 || retry_phase == 11)), .mismatch(mismatch),
        .ready(monitoring), .fault(alarm), .cause(cause), .count(served)
    );
    always @(posedge clk) begin
        if (clear_path || !tracking) invalid_ref <= 0;
        else if (start) invalid_ref <= low_run < 16 || low_run > 120;
        if (clear_path) width <= 0;
        else if (!pin_sync) width <= 0;
        else if (width != (tracking ? 8'd181 : 8'd63)) width <= width + 1'b1;
        if (clear_path || (!framed && !memory_mode)) begin
            low_run <= 0;
        end else begin
            if (pin_sync) low_run <= 0;
            else if (!(&low_run)) low_run <= low_run + 1'b1;
        end
    end

    wire base_ready, base_fault, skew_ready, skew_fault;
    wire [5:0] base_cut;
    wire [4:0] skew_cut;
    wire ready = skew_mode ? skew_ready : base_ready;
    wire fault = skew_mode ? skew_fault : base_fault;
    wire service, certified;
    wire [4:0] boundary;
    wire [5:0] learned_cut = asking ? boundary_width : cautious ? 6'd12 : recovering ? {1'b0,boundary} : skew_mode ? {1'b0,skew_cut} : base_cut;
    reg fixed_lock;
    wire consensus_lock, unanimous;
    wire [4:0] flags;
    consensus guard(.clk(clk), .clear(clear_path || !cautious), .wake(wake),
        .fit(skew_ready), .steady(steady), .start(start), .accepted(accepted),
        .last(last), .low(low_run[6:0]), .width(width), .q(ticks),
        .locked(consensus_lock), .allow(unanimous), .flags(flags));
    wire locked = asking ? cloned : cautious ? consensus_lock : recovering ? service : fixed_lock;
    // Consume the previous fit on the same edge that clears the fitter.
    recover monitor(
        .clk(clk), .clear(clear_path || !recovering), .wake(wake),
        .valid(accepted), .q(ticks), .ready(skew_ready), .fault(skew_fault),
        .cut(skew_cut), .locked(service), .threshold(boundary), .allow(certified)
    );
    // An interrupted first frame never spills training data into the next.
    wire restart = clear_path || !learning || (wake && framed && (cautious || recovering || (!ready && !fault)));
    skew robust(
        .clk(clk), .clear(restart || !skew_mode), .valid(accepted), .q(ticks),
        .ready(skew_ready), .fault(skew_fault), .cut(skew_cut)
    );
    calibration fitter(
        .clk(clk), .clear(restart || skew_mode),
        .valid(accepted), .width(measured), .ready(base_ready), .fault(base_fault), .cut(base_cut)
    );
    always @(posedge clk) begin
        if (clear_path || !learning) fixed_lock <= 0;
        else fixed_lock <= ready;
    end
    wire drive = running && ((!learning && !asking) || locked);
    assign status = diagnose && chunk == 5 ? {2'b0,period} :
                    sweep && !diagnose && chunk == 4 ? {3'b0,passes} :
                    auto_retry && chunk == 3 ? {3'b0,retry_phase} :
                    retrying ? {3'b0,retry_phase} :
                    vigil && chunk == 2 ? {1'b0,served} :
                    vigil && alarm ? {5'd1,cause} :
                    memory_mode && cloned && chunk == 1 ? {5'd0,two_states,state} :
                    asking ? (cloned ? {1'b1,boundary_width} : {5'd0,failed,thorough}) :
                    cautious ? {locked,damaged,flags} : healing ? {locked,damaged,locked ? boundary : {4'd0,fault}} :
                    learning ? (locked ? {1'b1,learned_cut} : {6'd0,fault}) :
                    {1'b1,running,count};

    // Half-open interval [lo, hi), described as two thermometers.
    wire [57:0] span;
    generate for (i=0; i<58; i=i+1) begin : expand
        if (i < 31) begin : left
            assign span[i] = lo <= i[4:0] && i[5:0] < hi;
        end else begin : right
            assign span[i] = i[5:0] < hi;
        end
    end endgenerate

    always @(posedge clk) begin
        if (clear_path || !drive || (recovering && wake) || (memory_mode && low_run >= 128)) begin
            symbol <= 0;
            event_valid <= 0;
            state <= 0;
            mask <= 0;
            lo <= 0;
            hi <= 0;
            ribbon0 <= 0;
            ribbon1 <= 0;
        end else begin
            // F+2. pin_sync now contains the first low sample.
            // A table may have lost its state. Resume at the next header.
            event_valid <= cautious ? unanimous : recovering ? (certified && (builtin_mode || !damaged)) : accepted;
            symbol <= (learning || asking) ? {1'b0, measured > learned_cut} :
                      (measured <= cut0) ? 0 :
                      (measured <= cut1) ? 1 :
                      (measured <= cut2) ? 2 : 3;
            // F+3. Read one transition and update the FSM.
            mask <= event_valid ? row[12:11] : 2'b00;
            if (event_valid) begin
                state <= row[13];
                lo <= row[10:6];
                hi <= row[5:0];
            end
            // F+4. Merge the selected interval into both output plans.
            ribbon0 <= {1'b0,ribbon0[57:1]} | (span & {58{mask[0]}});
            ribbon1 <= {1'b0,ribbon1[57:1]} | (span & {58{mask[1]}});
        end
    end

    assign out = {asking && (probe || (vigil && cloned && forwarded)),ribbon1[0] && (!auto_retry || published),ribbon0[0],1'b0};
    assign oe = asking ? (active && !failed && !(vigil && alarm) &&
                        !(auto_retry && (stopped || reset_query)) ? {1'b1,published,2'b00} : 4'h0) :
                (active && drive) ? 4'h6 : 0;
endmodule
`default_nettype wire
