    // Combinational guards name the preconditions for a single planner step.
    (* keep *) wire initial_ok = phase == BASE && !two && fresh && question == 1 && !target;
    (* keep *) wire running = !locked && !failed;
    (* keep *) wire too_soon = !locked && !(phase == CHECK && (vigil ? tail == 10 : part == 3) && word_id == 15);
    (* keep *) wire wrong_word = phase == CHECK && reply != check_row[10:0];
    (* keep *) wire wrong_access = phase == LEARN && prefix && reply != (access ? root1 : root0);
    wire final_answer = phase == LEARN && !prefix && !(measure && two);
    (* keep *) wire alien = final_answer && two && reply != base && reply != tag;
    (* keep *) wire mismatch = final_answer && step == SCAN && observed != expected;
    (* keep *) wire different = phase == NEAR && !fresh && reply != (word_id[0] ? root1 : root0);
    (* keep *) wire splitting = final_answer && step == SPLIT && upper > lower && upper - lower >= 2;
    (* keep *) wire interior = lower < mid && mid < upper;
    reg [60:0] previous;
    reg [5:0] probe;
    reg [10:0] answer;
    always @(posedge clk) begin
        previous <= {two,limit_a,limit_b,a0,a1,b0,b1};
        probe <= question;
        answer <= reply;
    end
    (* keep *) wire stable = locked && previous == {two,limit_a,limit_b,a0,a1,b0,b1};
    (* keep *) wire discovered = phase == LEARN && two && fresh && distinguish == probe && tag == answer;
