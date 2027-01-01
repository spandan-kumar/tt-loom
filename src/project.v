// SPDX-License-Identifier: MIT
// Loom. The host request toggle crosses independently of its bundled payload.
`default_nettype none
module tt_um_spandan_loom (
    input wire [7:0] ui_in, output wire [7:0] uo_out,
    input wire [7:0] uio_in, output wire [7:0] uio_out, uio_oe,
    input wire ena, clk, rst_n
);
    reg [7:0] pins_meta, pins;
    reg req_meta, req_sync, req, ack;
    reg [6:0] payload, reply;
    wire [6:0] answer_a, answer_b, echo_status;
    reg echo_mode, loopback;
    wire access = req != ack;
    // 7c/7d enter with built-in strobes. 7e/7f calibrate a loaded table.
    // 5d/5f use the preceding low to track a changing timebase.
    // 59/5b tolerate independent timing errors on both pulse halves.
    // 58/5a monitor subsequent frames and recover without the host.
    // 5c/5e add edge repair and qualified frame acquisition.
    // 56/57 require agreement under broad or learned timing limits.
    // 55 actively measures a teacher on A0 using A3, then clones it on A2.
    wire preset = rst_n && ena && access && (payload == 7'h55 || payload[6:1] == 6'h2b || payload[6:1] == 6'h3e || payload[6:1] == 6'h2e || payload[6:1] == 6'h2c);
    wire teach = access && (payload[6:1] == 6'h3f || payload[6:1] == 6'h2f || payload[6:1] == 6'h2d);
    wire enter = preset || (access && (payload == 7'h78 || payload == 7'h7b));
    wire leave = access && payload == 7'h7a;
    wire arm = access && payload == 7'h79;
    wire echo_write = access && echo_mode && !payload[6];
    always @(posedge clk) begin
        if (!rst_n || !ena) begin
            {req_meta, req_sync, req, ack} <= 0;
            {echo_mode,loopback} <= 0;
            {pins_meta, pins, payload, reply} <= 0;
        end else begin
            pins_meta <= uio_in;
            pins <= pins_meta;
            payload <= ui_in[6:0];
            {req_meta, req_sync, req, ack} <= {ui_in[7], req_meta, req_sync, req};
            if (enter) begin
                echo_mode <= 1;
                loopback <= payload == 7'h7b;
            end else if (leave) echo_mode <= 0;
            if (access) reply <= echo_mode && (!payload[6] || arm || teach) ?
                                echo_status : payload[6] ? answer_b : answer_a;
        end
    end
    assign uo_out = {ack, reply};

    wire [7:0] ab, ba;
    wire empty_ab, empty_ba, pop_ab, pop_ba;
    wire [7:0] enables;
    assign uio_oe = enables & {8{ena && rst_n}};
    wire active = rst_n && ena;
    wire together = access && !echo_write && payload[5:0] == 6'h14;
    wire [3:0] a_out, a_oe, echo_out, echo_oe;
    assign uio_out[3:0] = echo_mode ? echo_out : a_out;
    assign enables[3:0] = echo_mode ? echo_oe : a_oe;
    loom_echo echo (
        .clk(clk), .active(active && echo_mode), .clear(enter || leave),
        .write(echo_write), .arm(arm), .preset(preset), .teach(teach), .chunk(payload[5:0]),
        .watch(loopback), .client(pins[1]), .source(loopback ? uio_out[4] : uio_in[0]),
        .out(echo_out), .oe(echo_oe), .status(echo_status)
    );

    loom_engine a (
        .clk(clk), .active(active && !echo_mode && !enter), .pins(pins),
        .out(a_out), .oe(a_oe),
        .host(access && !payload[6]), .cmd(payload[5:0]),
        .together(together), .answer(answer_a),
        .incoming(ba), .dry(empty_ba), .take(pop_ba),
        .outgoing(ab), .empty(empty_ab), .taken(pop_ab)
    );
    loom_engine b (
        .clk(clk), .active(active), .pins(pins),
        .out(uio_out[7:4]), .oe(enables[7:4]),
        .host(access && payload[6]), .cmd(payload[5:0]),
        .together(together), .answer(answer_b),
        .incoming(ab), .dry(empty_ab), .take(pop_ab),
        .outgoing(ba), .empty(empty_ba), .taken(pop_ba)
    );
endmodule
