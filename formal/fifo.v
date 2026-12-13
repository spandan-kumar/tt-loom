// SPDX-License-Identifier: MIT
// Refinement of the circular FIFO by a shift register, oldest byte first.
// Yosys exposes the actual storage for this miter, with no RTL changes.
module fifo_miter(
    input clk, clear, push, pop, input [7:0] data, output ok
);
    wire [7:0] front;
    wire empty, full;
    wire [3:0] rd, wr;
    wire [7:0] slot [0:7];
    loom_fifo dut(.clk(clk), .clear(clear), .push(push), .pop(pop),
                  .data(data), .front(front), .full(full), .empty(empty),
                  .rd(rd), .wr(wr),
                  .\mem[0] (slot[0]), .\mem[1] (slot[1]),
                  .\mem[2] (slot[2]), .\mem[3] (slot[3]),
                  .\mem[4] (slot[4]), .\mem[5] (slot[5]),
                  .\mem[6] (slot[6]), .\mem[7] (slot[7]));
    reg [3:0] size;
    reg [63:0] model;
    wire add = push && size < 8;
    wire remove = pop && size > 0;
    wire [3:0] tail = size - remove;
    always @(posedge clk) begin
        if (clear) size <= 0;
        else begin
            size <= tail + add;
            if (remove) model <= model >> 8;
            if (add) model[tail*8 +: 8] <= data;
        end
    end
    wire [7:0] consistent;
    genvar i;
    generate for (i = 0; i < 8; i = i+1) begin
        wire [2:0] physical = rd[2:0] + i[2:0];
        assign consistent[i] = size <= i || slot[physical] == model[i*8 +: 8];
    end endgenerate
    assign ok = size <= 8 && (wr - rd) == size &&
                (empty == (size == 0)) && (full == (size == 8)) &&
                (empty || front == model[7:0]) && (&consistent);
endmodule
