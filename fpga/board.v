// SPDX-License-Identifier: MIT
// Self-contained Needle Pass fixture. Only the ordinary TT ports reach Loom.
`default_nettype none
module loom_board #(parameter BAUD_DIV = 217) (
    input wire clk, input wire [2:1] btn, output wire [7:0] led,
    output wire [7:0] gp, output wire ftdi_rxd
);
    reg [2:1] meta = 0, buttons = 0;
    reg [3:0] boot = 0;
    always @(posedge clk) begin
        meta <= btn;
        buttons <= meta;
        boot <= {boot[2:0], 1'b1};
    end
    wire reset = !boot[3] || buttons[2];

    localparam INIT=0, FETCH=1, ISSUE=2, ACK=3, RUN=4, REPORT=5, NEXT=6, LOCK=7;
    localparam LENGTH=113, HIGH=114, LOW=115, START=116, STATUS=117;
    reg [2:0] state;
    reg [9:0] frame;
    wire [7:0] data = 8'ha6 + frame[7:0];
    reg inject, good, sticky, bad;
    reg [9:0] first_bad, tick;
    reg [6:0] index;
    reg [3:0] watchdog;
    reg [7:0] ui;
    wire [7:0] response, oe, out;
    reg [5:0] commands [0:255];
    reg [23:0] schedules [0:1023];
    reg [5:0] command;
    reg [23:0] schedule;
    initial begin
        $readmemh("../build/fpga/commands.hex", commands);
        $readmemh("../build/fpga/schedule.hex", schedules);
    end
    always @(posedge clk) begin
        command <= commands[{inject,index}];
        schedule <= schedules[frame];
    end

    // phase is relative to the current rising edge. The first idle interval
    // wraps through zero. No negative phase overlaps a legal request.
    reg [7:0] phase, turns, bits;
    reg [13:0] gaps;
    reg [2:0] number;
    reg request, turn;
    wire last = number == 7;
    wire [7:0] gap = 8'd84 + {4'b0,gaps[1:0],2'b00};
    // Present inputs before the sampling edge. Probes and comparator see
    // the corresponding post-edge outputs alongside the same tick's inputs.
    wire advance = !last && phase == gap - 1'b1;
    wire next_req = state == RUN && (advance || phase == 255 || phase < 59);
    wire next_turn = next_req && (advance ? turns[1] : turns[0]);
    always @(posedge clk) begin
        request <= !reset && next_req;
        turn <= !reset && next_turn;
    end
    tt_um_spandan_loom chip(
        .clk(clk), .ena(1'b1), .rst_n(!reset),
        .ui_in(ui), .uo_out(response), .uio_in({6'b0,next_turn,next_req}),
        .uio_out(out), .uio_oe(oe)
    );

    // Compare all eight enables, and all driven values. TURN is retained
    // in the schedule even after the 60-clock request has fallen.
    wire exit_bit = bits[0] ^ turns[0];
    wire [7:0] age = phase - (exit_bit ? 8'd40 : 8'd32);
    wire drive = state == RUN && age < 16;
    wire lane = age[3] ? exit_bit : bits[0];
    wire mismatch = oe != (drive ? 8'h0c : 0) ||
                    (out & oe) != (drive ? (lane ? 8'h08 : 8'h04) : 0);
    wire launch = state == ACK && index == START && response[7] == ui[7];
    wire observed = launch || state == RUN;
    wire [7:0] levels = out & oe;
    // Register the whole probe bank together. Shift the error by one sample
    // so a trigger on GP7 always has the offending tick just before it.
    reg [5:0] probes;
    reg trigger;
    assign gp = {trigger,probes,clk};
    assign led = {sticky,good,inject,frame[4:0]};

    // 115200 8N1. A6/0 + --- or A6/0 ! 050 (first error, hex).
    function [7:0] digit(input [3:0] v);
        digit = v < 10 ? 8'h30 + v : 8'h37 + v;
    endfunction
    reg [3:0] column, serial_bit;
    reg [7:0] char_out;
    reg [9:0] serial;
    reg [7:0] divider;
    assign ftdi_rxd = serial[0];
    always @* begin
        case (column)
            0: char_out = digit(data[7:4]);
            1: char_out = digit(data[3:0]);
            2: char_out = "/";
            3: char_out = digit({2'b0,frame[9:8]});
            5: char_out = bad ? "!" : "+";
            7: char_out = bad ? digit({2'b0,first_bad[9:8]}) : "-";
            8: char_out = bad ? digit(first_bad[7:4]) : "-";
            9: char_out = bad ? digit(first_bad[3:0]) : "-";
            10: char_out = 13;
            11: char_out = 10;
            default: char_out = " ";
        endcase
    end

    always @(posedge clk) begin
        if (reset) begin
            state <= INIT;
            frame <= 0;
            ui <= 0;
            {sticky,good,inject,bad,trigger} <= 0;
            probes <= 0;
            serial <= 10'h3ff;
        end else begin
            probes <= observed ? {&oe[3:2],levels[3:2],turn,request,1'b1} : 0;
            trigger <= sticky;
            if (observed && mismatch && !bad) begin
                bad <= 1;
                sticky <= 1;
                first_bad <= tick;
            end
            case (state)
                INIT: begin
                    inject <= buttons[1];
                    index <= 0;
                    bad <= 0;
                    tick <= 0;
                    state <= FETCH;
                end
                FETCH: state <= ISSUE;
                ISSUE: begin
                    ui[7] <= !ui[7];
                    ui[6] <= 0;
                    case (index)
                        HIGH: ui[5:0] <= {2'b0,data[7:4]};
                        LOW: ui[5:0] <= {2'b10,data[3:0]};
                        START: ui[5:0] <= 6'h12;
                        STATUS: ui[5:0] <= 6'h30;
                        default: ui[5:0] <= command;
                    endcase
                    watchdog <= 0;
                    state <= ACK;
                end
                ACK: begin
                    if (response[7] == ui[7]) begin
                        if (index == START) begin
                            // Tick zero is visible now. Prepare tick one.
                            phase <= 8'd225 - {4'b0,schedule[1:0],2'b00};
                            tick <= 1;
                            turns <= schedule[23:16];
                            gaps <= schedule[15:2];
                            bits <= data;
                            number <= 0;
                            state <= RUN;
                        end else if (index == STATUS) begin
                            if (response[6:0] != 0 && !bad) begin
                                sticky <= 1;
                                bad <= 1;
                                first_bad <= 10'h3ff;
                            end
                            good <= !bad && response[6:0] == 0;
                            column <= 0;
                            state <= REPORT;
                        end else if (index == LENGTH && response[6:0] != 16)
                            state <= LOCK;
                        else begin
                            index <= index + 1'b1;
                            state <= FETCH;
                        end
                    end else if (&watchdog) state <= LOCK;
                    else watchdog <= watchdog + 1'b1;
                end
                RUN: begin
                    tick <= tick + 1'b1;
                    phase <= phase + 1'b1;
                    if (last && phase == 111) begin
                        index <= STATUS;
                        state <= FETCH;
                    end else if (advance) begin
                        phase <= 0;
                        number <= number + 1'b1;
                        bits <= bits >> 1;
                        turns <= turns >> 1;
                        gaps <= gaps >> 2;
                    end
                end
                REPORT: begin
                    serial <= {1'b1,char_out,1'b0};
                    serial_bit <= 0;
                    divider <= BAUD_DIV - 1;
                    state <= NEXT;
                end
                NEXT: begin
                    if (divider != 0) divider <= divider - 1'b1;
                    else begin
                        divider <= BAUD_DIV - 1;
                        serial <= {1'b1,serial[9:1]};
                        serial_bit <= serial_bit + 1'b1;
                        if (serial_bit == 9) begin
                            if (column == 11) begin
                                frame <= frame + 1'b1;
                                state <= INIT;
                            end else begin
                                column <= column + 1'b1;
                                state <= REPORT;
                            end
                        end
                    end
                end
                default: begin
                    state <= LOCK;
                    good <= 0;
                    sticky <= 1;
                end
            endcase
        end
    end
endmodule
