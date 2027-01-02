# SPDX-License-Identifier: MIT
"""Independent launch oracle for private challenges and fixed scripts."""
import argparse
import json
from math import gcd
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
RTL = HERE.parents[1]/'src/recall.v'


def population(full):
    for p in range(2,17):
        width = 1 + (p*23) % 63
        for phase in range(p):
            yield width,p,phase,(phase*137+p)&4095,0,0
        yield width,p,0,0,1,0
        yield width,p,0,0xfff,4,0
        yield width,p,0,0,3,0
    for n in range(1,17):
        yield 11,11,0,0xa35,5,n
        yield 11,11,0,0xa35,6,n
    for seed in (range(4096) if full else (0,1,0xa25,0xa35,0xfff)):
        yield 11,11,0,seed,2,0
        yield 11,11,0,seed,0,0


def check(case, line):
    width,p,offset,seed,kind,pos = case
    *starts,draws,phase,result = map(int,line.split())
    step = width+196
    while gcd(step,30030)!=1:
        step += 1
    first = next(i+1 for i in range(p) if i*step%p==offset)
    second = first+p
    if kind==3:
        assert (starts,draws,phase,result)==([step*i for i in range(16)],0,1,0)
        return 0
    expected = [step*i for i in range(second)]
    origin = expected[-1]
    for j in range(16):
        bad = (seed | 0xc000)>>j & 1
        low = expected[-1]+width+196
        target_phase = 0 if bad else 1 + (j%2 if p>2 else 0)
        expected.append(low+(origin+target_phase-low)%p)
        if kind in (5,6) and j+1==pos:
            break
        if kind==1 and bad != (j+1==2*p):
            break
        if kind==2 and bad != (0xca35>>j & 1):
            break
        if kind==4 and bad != ((j+1)%p==0):
            break
    correct = kind==0 or (kind==2 and seed==0xa35)
    assert starts==expected and draws==len(starts)-second,(case,line,expected)
    assert (phase,result)==(15 if kind==6 else 12,p if correct else 0),(case,line)
    return result


def run(full):
    cases=list(population(full))
    with TemporaryDirectory() as tmp:
        shutil.copy(RTL,tmp)
        shutil.copy(HERE/'bench.cpp',tmp)
        subprocess.run(['verilator','--cc','--exe','--build','-j','4','--quiet','-CFLAGS','-std=c++17',
                        'recall.v','bench.cpp'],cwd=tmp,check=True,stdout=subprocess.DEVNULL,timeout=100)
        data=''.join(' '.join(map(str,c))+'\n' for c in cases)
        sim=subprocess.run(['obj_dir/Vrecall'],cwd=tmp,input=data,capture_output=True,text=True,timeout=140)
        assert sim.returncode==0,sim.stderr[-400:]+sim.stdout[-300:]
    lines=sim.stdout.splitlines()
    assert len(lines)==len(cases)
    copied=[]
    schedules=set()
    for c,line in zip(cases,lines):
        result=check(c,line)
        if c[4]==2 and result:
            copied.append(c[3])
        if c[4]==0 and c[:3]==(11,11,0):
            schedules.add(tuple(line.split()[:-3]))
    assert copied==[0xa35] and len(schedules)==(4096 if full else 5)
    return dict(cases=len(cases),phases=135,schedules=len(schedules),script_matches=copied,
                legacy_rejected=15,counters_rejected=15,clean=15,flips=16,interruptions=16)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--full',action='store_true')
    print(json.dumps(run(parser.parse_args().full)))
