// SPDX-License-Identifier: MIT
`default_nettype none
// Confirm a candidate four samples later. An interior witness
// rejects two isolated spikes. A solid run also survives a missing endpoint.
module repair(input wire clk, clear, pin, output wire clean);
    reg [3:0] pipe;
    reg [3:0] age;
    reg level;
    wire armed = level ? age >= 5 : &age;
    wire [2:0] interior = pipe[2:0] ^ {3{level}};
    wire vote = (&interior) || ((|interior) && (pin != level));
    assign clean = armed && vote ? pipe[3] : level;
    always @(posedge clk) begin
        if (clear) begin
            pipe <= 0;
            age <= 15;
            level <= 0;
        end else begin
            pipe <= {pipe[2:0],pin};
            level <= clean;
            if (clean != level) age <= 0;
            else if (!(&age)) age <= age + 1'b1;
        end
    end
endmodule
`default_nettype wire
