// SPDX-License-Identifier: MIT
// Pin-only runner. No references into the design hierarchy.
`timescale 1ns/1ps
module blind;
  reg clk=0, rst_n=0;
  reg [7:0] ui=0, pins=0;
  wire [7:0] reply, oe, out;
  tt_um_spandan_loom chip(.clk(clk), .rst_n(rst_n), .ena(1'b1),
    .ui_in(ui), .uo_out(reply), .uio_in(pins), .uio_oe(oe), .uio_out(out));

  integer file, words, cases, index, role, datum, variant, n, i, k;
  integer clocks, errors, bad, nbytes;
  reg [23:0] word, sample;
  reg [15:0] expected;
  reg [6:0] response;
  reg [3:0] high;
  task tick;
    begin #12.5; clk=1; #12.5; clk=0; end
  endtask
  task command(input [6:0] value);
    integer tries;
    begin
      ui={~ui[7],value};
      tries=0;
      while (reply[7] !== ui[7] && tries<8) begin
        tick; tries=tries+1;
      end
      if (reply[7] !== ui[7] || ^reply === 1'bx) $fatal(1,"host failure at cmd %h",value);
      response=reply[6:0];
    end
  endtask
  task fail(input string reason);
    begin
      if (bad==0 && errors<3)
        $display("FAIL role=%0d byte=%02x variant=%0d t=%0d %s",role,datum[7:0],variant,i,reason);
      bad=1;
    end
  endtask
  task load_image;
    begin
      if ($fscanf(file,"%d %d %d",role,words,cases)!=3 || words<1 || words>64 || cases<1)
        $fatal(1,"bad header");
      ui=0; pins=0; rst_n=0;
      repeat(6) tick;
      if (oe!==0 || reply!==0) $fatal(1,"reset failure");
      rst_n=1;
      command('h10);
      for (i=0;i<words;i=i+1) begin
        if ($fscanf(file,"%h",word)!=1) $fatal(1,"bad image");
        for (k=5;k>=0;k=k-1) command({3'b000,word[k*4 +: 4]});
        command('h11);
      end
      command('h34);
      if (response!==words[6:0]) $fatal(1,"bad length");
    end
  endtask
  initial begin
    file=$fopen("vectors.txt","r");
    if (!file) $fatal(1,"missing vectors");
    load_image;
    errors=0; clocks=0;
    for (index=0;index<cases;index=index+1) begin
      if ($fscanf(file,"%d %d %d %d %h",datum,variant,n,nbytes,expected)!=5)
        $fatal(1,"bad vector");
      bad=0;
      if (role!=1) begin
        command(datum[7:4]);
        command({3'b010,datum[3:0]});
      end
      command('h12);
      for (i=0;i<n;i=i+1) begin
        if ($fscanf(file,"%h",sample)!=1) $fatal(1,"short trace");
        // At t=0 the start command has just been acknowledged.
        pins=sample[23:16];
        if (i>0) tick;
        if ({oe,out} !== sample[15:0])
          fail($sformatf("expected oe/out=%04h got=%02h%02h",sample[15:0],oe,out));
        clocks=clocks+1;
      end
      pins=0;
      command('h30);
      if (response!==((nbytes==0)?7'd0:7'd2))
        fail($sformatf("unexpected terminal status %02h",response));
      for (k=0;k<nbytes;k=k+1) begin
        command('h32); high=response[3:0];
        command('h33);
        if ({high,response[3:0]}!==expected[k*8 +: 8])
          fail($sformatf("result[%0d] expected %02h got %02h",k,expected[k*8 +: 8],{high,response[3:0]}));
        command('h30);
        if (response!==((k+1<nbytes)?7'd2:7'd0)) fail("wrong result queue depth");
      end
      command('h37);
      if (response[2]!==1'b1) fail("unused payload");
      if (bad!=0) begin
        errors=errors+1;
        // A failed image could leave a FIFO dirty. Stop before counting
        // any later transaction that it could have corrupted.
        $fatal(1,"first counterexample after %0d successful frames",index);
      end
    end
    $display("PASS role=%0d words=%0d frames=%0d clocks=%0d",role,words,cases,clocks);
    $finish;
  end
endmodule
