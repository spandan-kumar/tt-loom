// SPDX-License-Identifier: MIT
`default_nettype none
// A3 mirrors the synchronized A1. The teacher reply sampled on A0
// trails A2 by two clocks. Compare after synchronizing that reply.
module vigil_monitor(
    input wire clk, clear, sample, client, predicted, request,
    input wire observe,
    output wire ready, mismatch,
    output reg fault,
    output reg [1:0] cause,
    output reg [5:0] count
);
    reg [7:0] quiet;
    reg [2:0] pipe;
    assign ready = quiet[7] && !fault;
    assign mismatch = ready && sample != pipe[2];
    always @(posedge clk) begin
        if (clear) begin
            quiet <= 0;
            pipe <= 0;
            fault <= 0;
            cause <= 0;
            count <= 0;
        end else if (!fault) begin
            if (!quiet[7]) begin
                // Complete the 196-clock idle after the 68-clock listen.
                quiet <= quiet + 1'b1;
                if (client || sample) begin
                    fault <= 1;
                    cause <= 2;
                end
            end else begin
                pipe <= {pipe[1:0], predicted};
                if (request && count != 63) count <= count + 1'b1;
                if (mismatch && !observe) begin
                    fault <= 1;
                    cause <= {1'b0,sample};
                end
            end
        end
    end
endmodule
`default_nettype wire
