// SPDX-License-Identifier: MIT
// Replay the browser's raw host transactions and compare every clock.
`timescale 1ns/1ps
module tb;
    reg clk=0, ena, rst_n;
    reg [7:0] ui_in, uio_in;
    wire [7:0] uo_out, uio_out, uio_oe;
    tt_um_spandan_loom dut(.*);
    integer n, fields, uo, out, oe, a, b, sampled, damage;
    initial begin
        n=0;
        while ($fscanf(32'h80000000,"%d",ui_in)==1) begin
            fields=$fscanf(32'h80000000,"%d%d%d%d%d%d%d%d%d%d",uio_in,rst_n,ena,uo,out,oe,a,b,sampled,damage);
            if(fields!=10) $fatal(1,"incomplete row");
            #4;
            if (rst_n && ena) begin
                if ((dut.a.fire ? {26'd0,dut.a.pc} : -1) !== a ||
                    (dut.b.fire ? {26'd0,dut.b.pc} : -1) !== b)
                    $fatal(1,"issue mismatch at %0d",n);
            end
            #1 clk=1; #1;
            if ({uo_out,uio_out,uio_oe} !== {uo[7:0],out[7:0],oe[7:0]})
                $fatal(1,"cycle %0d RTL %h JS %h",n,{uo_out,uio_out,uio_oe},{uo[7:0],out[7:0],oe[7:0]});
            if ({dut.echo.pin_sync,dut.echo.damaged} !== {sampled[0],damage[0]})
                $fatal(1,"input repair mismatch at %0d",n);
            #4 clk=0;
            n=n+1;
        end
        $display("matched %0d",n);
        $finish;
    end
endmodule
