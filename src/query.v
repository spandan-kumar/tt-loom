// SPDX-License-Identifier: MIT
`default_nettype none
// Learn two pulse templates and the last width mapped to the first.
// All probe choices are made here. Feedback supplies timing, never a label.
module query_plan(
    input wire clk, clear, thorough, valid, invalid,
    input wire [10:0] reply,
    output reg [5:0] question,
    output reg [5:0] cut,
    output reg [10:0] first, second,
    output wire locked, failed
);
    localparam FIRST=0, SECOND=1, SEARCH=2, CHECK_HI=3, CHECK_LO=4,
               AUDIT=5, LOCK=6, FAIL=7;
    reg [2:0] phase;
    reg [5:0] upper, scan;
    wire [5:0] mid = {1'b0,cut[5:1]} + {1'b0,upper[5:1]} + {5'd0,cut[0] & upper[0]};
    wire lower_match = reply == first;
    wire upper_match = reply == second;
    assign locked = phase == LOCK;
    assign failed = phase == FAIL;
    always @* begin
        case (phase)
            FIRST:    question = 1;
            SECOND:   question = 63;
            SEARCH:   question = mid;
            CHECK_HI: question = upper;
            CHECK_LO: question = cut;
            default:  question = scan;
        endcase
    end
    always @(posedge clk) begin
        if (clear) begin
            phase <= FIRST;
            cut <= 1;
            upper <= 63;
            scan <= 1;
            first <= 0;
            second <= 0;
        end else if (!locked && !failed) begin
            if (invalid) phase <= FAIL;
            else if (valid) begin
                case (phase)
                    FIRST: begin
                        first <= reply;
                        phase <= SECOND;
                    end
                    SECOND: begin
                        second <= reply;
                        phase <= lower_match ? FAIL : SEARCH;
                    end
                    SEARCH: begin
                        if (lower_match) begin
                            cut <= mid;
                            if (upper == mid + 1'b1) phase <= CHECK_HI;
                        end else if (upper_match) begin
                            upper <= mid;
                            if (mid == cut + 1'b1) phase <= CHECK_HI;
                        end else phase <= FAIL;
                    end
                    CHECK_HI: phase <= !upper_match ? FAIL : CHECK_LO;
                    CHECK_LO: phase <= !lower_match ? FAIL : thorough ? AUDIT : LOCK;
                    AUDIT: begin
                        if (!(scan <= cut ? lower_match : upper_match)) phase <= FAIL;
                        else if (scan == 63) phase <= LOCK;
                        else scan <= scan + 1'b1;
                    end
                    default: phase <= FAIL;
                endcase
            end
        end
    end
endmodule

module query(
    input wire clk, clear, thorough, sample, memory_mode, vigil, bank, symbol,
    output wire two,
    output wire [11:0] learned_row,
    output reg probe,
    output wire locked, failed,
    output wire [5:0] cut,
    output wire [10:0] first, second
);
    localparam QUIET=0, SEND=1, LISTEN=2;
    reg [1:0] phase;
    reg [6:0] age;
    reg seen, done;
    reg [4:0] lo;
    reg [5:0] hi;
    wire [5:0] simple_question, memory_question, simple_cut, memory_cut;
    wire simple_locked, simple_failed, memory_locked, memory_failed, fresh;
    wire [5:0] question = memory_mode ? memory_question : simple_question;
    assign cut = memory_mode ? memory_cut : simple_cut;
    assign locked = memory_mode ? memory_locked : simple_locked;
    assign failed = memory_mode ? memory_failed : simple_failed;
    // Age 0 is the first pad sampling edge after the registered probe
    // falls. Subtract two synchronizer ticks and the four-tick Ribbon base.
    wire [5:0] offset = age[5:0] - 6'd6;
    wire listen = phase == LISTEN;
    wire finish = listen && age == 67;
    wire invalid = sample ? (!listen || done || age < 6 || age >= 64 ||
                             (!seen && age > 33)) :
                   ((listen && seen && !done && offset - {1'b0,lo} > 31) ||
                    (finish && !done));
    query_plan plan(.clk(clk), .clear(clear || memory_mode), .thorough(thorough),
        .valid(finish), .invalid(invalid), .reply({lo,hi}), .question(simple_question),
        .locked(simple_locked), .failed(simple_failed), .cut(simple_cut), .first(first), .second(second));
    history memory(.clk(clk), .vigil(vigil), .clear(clear || !memory_mode), .thorough(thorough),
        .valid(finish), .invalid(invalid), .reply({lo,hi}), .question(memory_question),
        .locked(memory_locked), .failed(memory_failed), .bank(bank), .symbol(symbol),
        .fresh(fresh), .two(two), .cut(memory_cut), .row(learned_row));

    always @(posedge clk) begin
        if (clear || locked || failed || invalid) begin
            phase <= QUIET;
            age <= 0;
            probe <= 0;
            seen <= 0;
            done <= 0;
            lo <= 0;
            hi <= 0;
        end else begin
            age <= age + 1'b1;
            case (phase)
                QUIET: if (age == (memory_mode && fresh ? 7'd127 : 7'd5)) begin
                    age <= 0;
                    phase <= SEND;
                    probe <= 1;
                end
                SEND: if (age[5:0] == question - 1'b1) begin
                    age <= 0;
                    phase <= LISTEN;
                    probe <= 0;
                end
                default: begin
                    if (sample && !seen) begin
                        seen <= 1;
                        lo <= offset[4:0];
                    end
                    if (!sample && seen && !done) begin
                        done <= 1;
                        hi <= offset;
                    end
                    if (finish) begin
                        phase <= QUIET;
                        age <= 0;
                        seen <= 0;
                        done <= 0;
                    end
                end
            endcase
        end
    end
endmodule
`default_nettype wire
