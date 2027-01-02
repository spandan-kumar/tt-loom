// SPDX-License-Identifier: MIT
// The peripheral sees only the pad levels and its own free-running clock.
// Its sixth answer can slip on one residue of a hidden clock.
module pads;
    reg clk=0,rst_n=0,ena=1;
    reg [7:0] ui_in=0,uio_in=0;
    wire [7:0] uio_out,uio_oe,uo_out;
    tt_um_spandan_loom chip(.*);
    reg [63:0] reply;
    reg client, prefix;
    integer t,last,high,n,epoch,hit,delay,p,mode,d,slip,j,trial,start_t,done;
    integer widths[0:5];
    integer seed, prev, prior, report, age;
    task tick;
        begin
            if (uio_oe[3] && uio_out[3]) begin
                if (!high && t-last>=128) begin n=0; prefix=1; end
                high=high+1;
            end else if (high) begin
                last=t;
                if (n>=6) prefix=0;
                else if (widths[n]!=high) prefix=0;
                n=n+1;
                d=high<=11 ? delay : 18;
                slip=0;
                if (prefix && n==6) begin
                    if (epoch<0) epoch=t%p;
                    trial=trial+1;
                    case (mode)
                        0: slip=trial==0;
                        1: slip=t%p==epoch;
                        2: slip=trial==0 || trial==11 || trial==22 || trial==44;
                        3: slip=trial==0 || trial==11 || trial==22 ||
                                 (trial>22 && ((32'hca35 >> (trial-23)) & 1)!=0);
                        5: begin
                            // Stronger teacher tracks phase after the prefix
                            // but deliberately stops matching on word 39.
                            if (trial<=22) begin
                                age=0;
                                slip=trial==0 || trial==11 || trial==22;
                            end else begin
                                age=(age+t-prev)%11;
                                slip=(age==0) ^ (trial>=39);
                            end
                        end
                        4: begin
                            // This teacher sees only intervals between observed words.
                            // It counts the prefix, then repeats or flips its last reply.
                            if (trial<=22) slip=trial==0 || trial==11 || trial==22;
                            else slip=(t-prev==660) ? prior : 1-prior;
                        end
                    endcase
                    hit=hit+slip;
                    prev=t; prior=slip;
                end
                reply=reply | ((slip ? 64'd30 : 64'd31)<<d);
                high=0;
            end
            uio_in={6'd0,client,reply[0]}; reply=reply>>1;
            #1 clk=1; #1 clk=0; #1; t=t+1;
        end
    endtask
    task cmd(input [6:0] code);
        begin ui_in={~ui_in[7],code}; repeat(4) tick; if(uo_out[7]!==ui_in[7]) $fatal(1,"ack"); end
    endtask
    initial begin
        widths[0]=1; widths[1]=1; widths[2]=63; widths[3]=7; widths[4]=7; widths[5]=11;
        while ($fscanf(32'h80000000,"%d%d%d",p,mode,seed)==3) begin
            delay=10; client=0; high=0; t=0; epoch=-1; trial=-1; hit=0; last=-500;
            ui_in=0; rst_n=0; reply=0; repeat(6) tick; rst_n=1; repeat(5) tick;
            cmd(123);
            if (seed<0) cmd(16);
            else begin cmd(32); cmd(seed>>6); cmd(seed&63); end
            cmd(85);
            while(uio_oe!==12 && t<65000) tick;
            if(uio_oe!==12 || epoch!=-1) $fatal(1,"first lock");
            for(j=0;j<6;j=j+1) begin
                client=1; repeat(widths[j]) tick;
                client=0; repeat(74) tick;
            end
            if (uio_oe!==0 || hit!=1 || trial!=0) $fatal(1,"missed first fault");
            start_t=t;
            while(uio_oe===0 && t-start_t<500) tick;
            while(uio_oe===8 && t-start_t<100000) begin
                if (uio_out[2]) $fatal(1,"leak");
                tick;
            end
            done=uio_oe==12;
            cmd(3);
            if (uo_out[6:0] !== (done?7'd1:7'd12)) $fatal(1,"phase");
            cmd(5);
            report=uo_out[6:0];
            if (^uo_out === 1'bx) $fatal(1,"undefined result");
            $display("%0d %0d %0d %0d %0d %0d %0d",p,mode,seed,trial,done,report,hit);
        end
        $finish(0);
    end
endmodule
