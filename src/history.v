// SPDX-License-Identifier: MIT
`default_nettype none
// Identify a resettable one- or two-state pulse transducer.
// A descriptor is {successor, delay-4, delay+duration-4}.
module history(
    input wire clk, clear, thorough, vigil, valid, invalid,
    input wire [10:0] reply,
    input wire bank, symbol,
    output reg [5:0] question,
    output wire fresh, locked, failed,
    output reg two,
    output wire [5:0] cut,
    output wire [11:0] row
);
    localparam BASE=0, SEEK=1, LEARN=2, CHECK=3, DONE=4, FAIL=5, NEAR=6;
    localparam LOW=0, HIGH=1, SPLIT=2, SCAN=3;
    reg [2:0] phase;
    reg [1:0] step, part;
    reg [3:0] word_id;
    reg access, witness, target, predicted;
    reg [5:0] distinguish;
    reg [5:0] limit_a, limit_b, upper, scan;
    // If both rows agree at 1 and 63, the only observable difference
    // under the model is a different cut. Test either side of our cut.
    wire [5:0] adjacent = word_id[0] && limit_a != 63 ? limit_a + 1'b1 : limit_a;
    reg [10:0] root0, root1, tag, observation;
    reg [11:0] a0, a1, b0, b1;
    wire [11:0] left = target ? b0 : a0;
    wire [11:0] right = target ? b1 : a1;
    wire [5:0] lower = target ? limit_b : limit_a;
    wire [5:0] mid = {1'b0,lower[5:1]} + {1'b0,upper[5:1]} + {5'd0,lower[0] & upper[0]};
    wire [5:0] x = step == LOW ? 1 : step == HIGH ? 63 : step == SCAN ? scan : mid;
    wire prefix = target && part == 0;
    wire measure = part == {1'b0,target};
    // In the final 14 positions, x[i+4] XOR x[i] follows
    // 0001011100, covering all 7-bit windows across the 16 words.
    reg [2:0] lap;
    reg [3:0] tail;
    reg crossed, silent;
    wire periodic = word_id[3:2] == word_id[1:0];
    wire invert = tail == 4 || tail == 6 || tail == 7 || tail == 10;
    wire base_bit = part == 0 ? word_id[3] : part == 1 ? word_id[2] :
                    part == 2 ? word_id[1] : word_id[0];
    wire test_bit = base_bit ^ invert;
    wire [10:0] base = witness ? root1 : root0;
    wire [11:0] observed = two ? {reply == tag,observation} : {1'b0,reply};
    wire [11:0] expected = x <= lower ? left : right;
    wire [5:0] check_cut = predicted ? limit_b : limit_a;
    wire check_long = (test_bit ? 6'd63 : 6'd1) > check_cut;
    wire [11:0] check_row = predicted ? (check_long ? b1 : b0) : (check_long ? a1 : a0);
    wire change = check_row[11] != predicted;
    wire hidden_change = change && (predicted ? b0[10:0] == b1[10:0] : a0[10:0] == a1[10:0]);
    wire [2:0] last_lap = periodic || silent || hidden_change ? 6 :
                          crossed || change ? 2 : 0;
    assign fresh = part == 0 && (phase != CHECK || (lap == 0 && tail == 0));
    assign locked = phase == DONE;
    assign failed = phase == FAIL;
    assign cut = bank ? limit_b : limit_a;
    assign row = bank ? (symbol ? b1 : b0) : (symbol ? a1 : a0);

    always @* begin
        case (phase)
            BASE: question = word_id[0] ? 63 : 1;
            SEEK: question = (fresh ? word_id[1] : word_id[0]) ? 63 : 1;
            NEAR: question = fresh ? (word_id[1] ? 63 : 1) : adjacent;
            LEARN: question = prefix ? (access ? 63 : 1) :
                              measure ? x : distinguish;
            default: question = test_bit ? 63 : 1;
        endcase
    end

    task next_bank;
        begin
            step <= LOW;
            upper <= 63;
            scan <= 1;
            if (!two) begin
                phase <= NEAR;
                word_id <= 0;
            end else if (!target) target <= 1;
            else begin
                phase <= CHECK;
                word_id <= 0;
                predicted <= 0;
            end
        end
    endtask

    task finish_cut;
        begin
            if (thorough) step <= SCAN;
            else next_bank;
        end
    endtask

    always @(posedge clk) begin
        if (clear) begin
            lap <= 0;
            tail <= 0;
            crossed <= 0;
            silent <= 0;
            phase <= BASE;
            part <= 0;
            step <= LOW;
            word_id <= 0;
            two <= 0;
            target <= 0;
            access <= 0;
            witness <= 0;
            distinguish <= 1;
            predicted <= 0;
            upper <= 63;
            scan <= 1;
            limit_a <= 1;
            limit_b <= 1;
        end else if (!locked && !failed) begin
            if (invalid) phase <= FAIL;
            else if (valid) begin
                case (phase)
                    BASE: begin
                        if (word_id[0]) begin
                            root1 <= reply;
                            word_id <= 0;
                            phase <= SEEK;
                        end else begin
                            root0 <= reply;
                            word_id <= 1;
                        end
                    end
                    SEEK, NEAR: if (fresh) begin
                        if (reply != (word_id[1] ? root1 : root0)) phase <= FAIL;
                        part <= 1;
                    end else begin
                        part <= 0;
                        if (reply != (word_id[0] ? root1 : root0)) begin
                            access <= word_id[1];
                            distinguish <= question;
                            limit_a <= 1;
                            witness <= word_id[0];
                            tag <= reply;
                            two <= 1;
                            phase <= LEARN;
                        end else if (word_id == 3) begin
                            phase <= phase == NEAR ? CHECK : LEARN;
                            word_id <= 0;
                        end
                        else word_id <= word_id + 1'b1;
                    end
                    LEARN: if (prefix) begin
                        if (reply != (access ? root1 : root0)) phase <= FAIL;
                        part <= 1;
                    end else if (measure && two) begin
                        observation <= reply;
                        part <= part + 1'b1;
                    end else begin
                        part <= 0;
                        if (two && reply != base && reply != tag) phase <= FAIL;
                        else case (step)
                            LOW: begin
                                if (target) b0 <= observed;
                                else a0 <= observed;
                                step <= HIGH;
                            end
                            HIGH: begin
                                if (target) b1 <= observed;
                                else a1 <= observed;
                                if (observed == left) begin
                                    if (target) limit_b <= 63;
                                    else limit_a <= 63;
                                    finish_cut;
                                end else step <= SPLIT;
                            end
                            SPLIT: begin
                                if (observed == left) begin
                                    if (target) limit_b <= mid;
                                    else limit_a <= mid;
                                    if (upper == mid + 1'b1) finish_cut;
                                end else if (observed == right) begin
                                    upper <= mid;
                                    if (mid == lower + 1'b1) finish_cut;
                                end else phase <= FAIL;
                            end
                            SCAN: begin
                                if (observed != expected) phase <= FAIL;
                                else if (scan == 63) next_bank;
                                else scan <= scan + 1'b1;
                            end
                        endcase
                    end
                    CHECK: begin
                        if (reply != check_row[10:0]) phase <= FAIL;
                        else if (vigil ? tail == 10 : part == 3) begin
                            lap <= 0;
                            tail <= 0;
                            crossed <= 0;
                            silent <= 0;
                            part <= 0;
                            predicted <= 0;
                            if (word_id == 15) phase <= DONE;
                            else word_id <= word_id + 1'b1;
                        end else begin
                            predicted <= check_row[11];
                            crossed <= crossed || change;
                            silent <= silent || hidden_change;
                            if (tail != 0) tail <= tail + 1'b1;
                            else if (part == 3) begin
                                if (lap == last_lap) tail <= 1;
                                else lap <= lap + 1'b1;
                            end
                            part <= part + 1'b1;
                        end
                    end
                    default: phase <= FAIL;
                endcase
            end
        end
    end
endmodule
`default_nettype wire
