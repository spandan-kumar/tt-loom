// SPDX-License-Identifier: MIT
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const html=fs.readFileSync(new URL('../../demo/blind.html',import.meta.url),'utf8');
const code=html.split('<script>')[1].split('</script>')[0];
const run=vm.runInThisContext(code+'\nsimulate');
let cases=0, clocks=0;
for(const [role,count] of [['peer',5],['rx',5],['tx',1]]){
  for(const byte of [0,0x59,0xa6,255])for(let v=0;v<count;v++){
    const r=run(role,byte,v,false);
    assert(r.ok, JSON.stringify({role,byte,v,first:r.first}));
    cases++;clocks+=r.ticks.length;
  }
  assert(!run(role,0xa6,role==='rx'?2:0,true).ok);
}
console.log(cases+' browser cases, '+clocks+' clocks, 3 controls');
