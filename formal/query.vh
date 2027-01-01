// Injected only into query_plan. No delay counter or I/O is assumed here.
    (* keep *) wire initial_ok = phase == FIRST && question == 1 && cut == 1 && upper == 63;
    (* keep *) wire running = !locked && !failed;
    (* keep *) wire alien = phase == SEARCH && reply != first && reply != second;
    (* keep *) wire before_end = !locked && !(phase == AUDIT && scan == 63);
    (* keep *) wire mismatch = phase == AUDIT && reply != (scan <= cut ? first : second);
    (* keep *) wire walking = phase == AUDIT && scan < 63 && !mismatch;
    reg [5:0] next_scan, old_cut;
    reg [10:0] old_first, old_second;
    always @(posedge clk) begin
        next_scan <= scan + 1'b1;
        old_first <= first;
        old_second <= second;
        old_cut <= cut;
    end
    (* keep *) wire advanced = phase == AUDIT && question == next_scan;
    (* keep *) wire stable = locked && old_first == first && old_second == second && old_cut == cut;

    // An arbitrary but stationary two-template teacher. Constrain inputs
    // at each exchange. The learner receives only the reply to its question.
    (* anyconst *) reg [5:0] target;
    (* anyconst *) reg [10:0] a, b;
    (* keep *) wire teacher_ok = target > 0 && target < 63 && a != b &&
                                reply == (question <= target ? a : b);
    (* keep *) wire learned = locked && cut == target && first == a && second == b;
