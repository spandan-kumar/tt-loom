# SPDX-License-Identifier: MIT
"""End-to-end observations independent of the controller model."""
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

here = Path(__file__).resolve().parent
src = here.parents[1]/"src"
cases = [(p,1,(p*397)&4095) for p in range(2,17)]
cases += [(11,2,-1),(11,2,0xa25),(11,3,0xa35),(11,3,0xa25),(11,0,1)]
cases += [(11,k,x) for k in (4,5) for x in (0,1,0xfff,0x555,0xa25,0xa35,0x203,0x91e)]
with TemporaryDirectory() as tmp:
    exe = Path(tmp)/"pads"
    subprocess.run(["iverilog","-g2012","-s","pads","-o",exe,here/"pads.sv",*sorted(src.glob("*.v"))],check=True)
    data = "".join(f"{p} {m} {s}\n" for p,m,s in cases)
    proc = subprocess.run(["vvp",exe],input=data,capture_output=True,text=True,timeout=400)
    assert not proc.returncode, proc.stdout[-500:] + proc.stderr
    lines = proc.stdout.splitlines()
assert len(lines) == len(cases)
results = {tuple(a[:3]):a[3:] for a in (list(map(int,s.split())) for s in lines)}
assert set(results)==set(cases)
for (p,kind,seed),(n,live,period,hits) in results.items():
    assert live == int(kind==0)
    if kind==4:
        assert period==0 and n<=36
    if kind in (1,5) or (kind==3 and seed==0xa35):
        assert p+17 <= n <= 2*p+16 and period==p and hits==5+seed.bit_count()
assert results[11,0,1]==[16,1,0,1]
assert results[11,2,-1]==[44,0,11,4]
assert results[11,2,0xa25]==[23,0,0,3]
assert results[11,3,0xa25]==[27,0,0,6]
print(json.dumps(dict(total=len(lines),periods=15,watcher_rejected=8,adaptive_matches=8,verdicts=lines)))
