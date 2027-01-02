// SPDX-License-Identifier: MIT
// Drive only the controller interface. The recording here is a single
// run of length one. Full-chip tests separately check register rotation.
#include "Vrecall.h"
#include <iostream>
#include <stdexcept>
#include <vector>
using namespace std;

int main(int argc, char **argv) {
    Verilated::commandArgs(argc, argv);
    Vrecall d;
    int width,p,offset,seed,kind,abortAt;
    while (cin >> width >> p >> offset >> seed >> kind >> abortAt) {
        int time = 0, draws = 0, cards = seed<<1;
        auto tick = [&]() {
            d.cards = cards & 3;
            d.clk = 0; d.eval();
            bool draw = d.draw;
            d.clk = 1; d.eval();
            if (draw) {cards = (cards>>1) | 0x4000; ++draws;}
            ++time;
        };
        d.clear=1; d.ready=1; d.alarm=d.client=d.mismatch=d.accept=0;
        d.failed=d.start=d.high=d.newest=d.copies=0;
        d.low=12; d.width=d.oldest=width; d.times=1;
        d.sweep=d.diagnose=d.shuffle=1;
        tick(); d.clear=0;
        d.accept=1; tick(); d.accept=0; tick();
        d.alarm=1; tick(); d.alarm=0;
        for (int i=0;i<196;i++) tick();
        tick(); int start=time;
        for (int i=1; d.phase==10; ++i) {
            if(i>48 || d.period || d.external) throw runtime_error("unbounded or published");
            int now=time-start;
            bool missed = now%p==offset;
            if (kind==1) missed=i==1 || i==1+p || i==1+3*p;
            if (kind==2) missed=i==1 || i==1+p ||
                (i>1+p && ((0xca35 >> (i-p-2))&1));
            if (kind==3) missed=false;
            if (kind==4) missed=(i-1)%p==0;
            if (kind==5 && i==1+p+abortAt) missed=!missed;
            cout << now << " ";
            for (int j=0;j<width;j++) {
                if (d.phase!=10 || !d.private_high || d.external || d.period)
                    throw runtime_error("pulse or isolation");
                tick();
            }
            int gap=0;
            while (d.phase==11) {
                if (d.external || d.private_high || d.period || gap>217)
                    throw runtime_error("drain or isolation");
                d.mismatch=missed && gap==((seed&1)?195:17);
                d.client=kind==6 && i==1+p+abortAt && gap==195;
                tick(); ++gap;
            }
            d.mismatch=d.client=0;
            if (gap<196 || gap>217) throw runtime_error("guard length");
        }
        if (d.external!=(d.phase==1) || d.stop!=(d.phase>=12)) throw runtime_error("terminal status");
        cout << draws << " " << int(d.phase) << " " << int(d.period) << "\n";
    }
}
