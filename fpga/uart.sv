// SPDX-License-Identifier: MIT
// Passive USB-serial receiver. Sample in the middle of each bit with an
// independent timebase. Change firmware after A6, then recover after A7.
`timescale 1ns/1ps
module uart;
    reg clk=0;
    reg [2:1] btn=0;
    wire [7:0] led, gp;
    wire ftdi_rxd;
    loom_board board(.*);
    always #20 clk = !clk;
    integer period, i, j;
    reg [7:0] value;
    reg [95:0] line;
    initial begin
        if (!$value$plusargs("period=%d", period)) period=8681;
        repeat (8) @(negedge clk);
        if (ftdi_rxd !== 1) $fatal(1,"UART not idle");
        for (j=0; j<3; j=j+1) begin
            repeat (12) begin
                @(negedge ftdi_rxd);
                #(period/2);
                if (ftdi_rxd !== 0) $fatal(1,"bad start");
                for (i=0; i<8; i=i+1) begin
                    #period;
                    value[i] = ftdi_rxd;
                end
                #period;
                if (ftdi_rxd !== 1) $fatal(1,"bad stop");
                line = {line[87:0],value};
            end
            if (line !== {j==0 ? "A6/0 + ---" : j==1 ? "A7/0 ! 04C" : "A8/0 + ---",16'h0d0a})
                $fatal(1,"unexpected line %h",line);
            $write("%s",line);
            btn[1] = (j==0);
        end
        if (led[7:5] !== 3'b110) $fatal(1,"missing recovery or alarm");
        $display("PASS bit period %0d ns",period);
        $finish;
    end
    initial #4000000 $fatal(1,"UART timeout");
endmodule
