// SPDX-License-Identifier: MIT
const $ = id => document.getElementById(id);
const profiles = {
  peer: {
    hint: 'The controller chooses whether each reply switches lanes. The finishing lane sets the delay. Watch the two reply wires change halfway through a pulse.',
    lanes: [['Request','input',0],['Turn','input',1],['Lane 0','out',2],['Lane 1','out',3],['Enable','oe',2]],
    patch: ['wait 0 1 @28','wait 0 1 @29'], cases:['Schedule A','Schedule B','Schedule C','Schedule D','Boundary gaps']
  },
  rx: {
    hint: 'A sensor alternates its fresh bit between two wires. The other wire repeats the previous bit. Can the program recover the byte and locate every corrupted echo?',
    lanes: [['Strobe','input',2],['Wire A','input',0],['Wire B','input',1],['Enable','oe',0]],
    patch: ['put host tx','put host rx'], cases:['Clean A','Clean B','Single fault','Burst faults','Boundary gaps']
  },
  tx: {
    hint: 'A transmitter encodes each bit twice. The leading rail identifies the bit, and the width of its pulse confirms it. Each pair occupies exactly 88 clocks.',
    lanes: [['Marker','out',0],['Rail A','out',1],['Rail B','out',2],['Enable','oe',0]],
    patch: ['get host @10','get host @11'], cases:['Fixed']
  }
};
let active='peer', payload=0xa6, broken=false, trace=[], image=[], mismatch=-1;
function simulate(role, byte, variant, alter) {
  const p=profiles[role], d=blindData[role];
  const [expected,runs]=d.rows[byte*p.cases.length+variant];
  const code=alter?d.src.replace(...p.patch):d.src;
  const program=assemble(code), log=[], hw=bench(log);
  hw.load(program,role==='rx'?[]:[byte],0);
  hw.cmd(18);
  const initial=log[log.length-1];
  const ticks=[];
  let first=-1;
  for(const run of runs) {
    const input=(run>>8)&15, enable=(run>>4)&15, value=run&15;
    for(let i=0;i<(run>>12);i++) {
      const r=ticks.length?hw.tick(input):{oe:initial[6],out:initial[5],issue:[-1]};
      if(first<0 && (r.oe!==enable || r.out!==value)) first=ticks.length;
      ticks.push({input,oe:r.oe,out:r.out,pc:r.issue[0],enable,value});
    }
  }
  const status=hw.cmd(48), results=hw.read(0);
  const ok=first<0 && status===(expected.length?2:0) && results.join()===expected.join();
  return {ticks,first,program,results,expected,code,ok};
}
function inspect() {
  const t=Number($('cursor').value), r=trace[t];
  const cursor=$('needle');
  if(cursor) cursor.setAttribute('transform','translate('+((t+0.5)*Number(cursor.dataset.scale))+',0)');
  const issue=r.pc>=0?'PC '+hex(r.pc)+' · '+image[r.pc].text:'no instruction issued';
  $('probe').textContent='t '+t+'   ·   IN '+hex(r.input)+'   ·   OE '+hex(r.oe)+'   ·   OUT '+hex(r.out)+'   ·   '+issue;
}
function plot(){
  const svg=$('chart'), w=Math.max(265,svg.clientWidth), x0=w<500?62:83, dx=(w-x0-4)/trace.length;
  const lanes=profiles[active].lanes, height=lanes.length*40+26;
  svg.setAttribute('viewBox','0 0 '+w+' '+height);
  svg.style.height=height+'px';
  let body='';
  for(let i=0;i<trace.length;i+=w<500?200:100) {
    const x=x0+i*dx;
    body+='<path d="M'+x+' 0V'+(height-21)+'" stroke="#345158"/><text x="'+x+'" y="'+(height-4)+'" fill="#93b0b2" font-size="11">'+i+'</text>';
  }
  if(mismatch>=0) body+='<rect x="'+(x0+mismatch*dx-2)+'" y="0" width="5" height="'+(height-21)+'" fill="#ff8758"/>';
  lanes.forEach(([label,key,bit],j)=>{
    const y=32+j*40, color=key==='input'?'#75dadd':key==='oe'?'#efcb81':'#b9f295';
    body+='<text x="0" y="'+(y-8)+'" fill="'+color+'" font-size="'+(w<500?11:13)+'">'+label+'</text>';
    let d='',prev=-1;
    trace.forEach((row,i)=>{
      const value=(row[key]>>bit)&1;
      if(prev!==value) d+=(i?'H'+(x0+i*dx)+'V':'M'+x0+' ')+(y-22*value);
      prev=value;
    });
    body+='<path stroke="'+color+'" fill="none" stroke-width="1.8" d="'+d+'H'+(w-4)+'"/>';
  });
  svg.innerHTML=body+'<g id="needle" data-scale="'+dx+'"><path stroke="#fff" stroke-dasharray="3 3" d="M'+x0+' 0V'+(height-20)+'"/></g>';
  svg.onclick=e=>{ $('cursor').value=Math.floor((e.clientX-svg.getBoundingClientRect().left-x0)/dx);inspect(); };
  inspect();
}
function refresh(){
  const variant=$('variant').selectedIndex, p=profiles[active];
  const r=simulate(active,payload,variant,broken);
  trace=r.ticks; image=r.program; mismatch=r.first;
  $('bits').querySelectorAll('button').forEach((b,i)=>{
    const v=(payload>>(7-i))&1;
    b.textContent=v; b.setAttribute('aria-pressed',String(!!v));
  });
  $('hex').textContent='0x'+hex(payload);
  $('fault').setAttribute('aria-pressed',String(broken));
  $('fault').textContent=broken?'Restore program':active==='rx'?'Break fault reporting':'Delay one tick';
  $('summary').textContent=image.length+' words · '+trace.length+' clocks';
  $('verdict').textContent=r.ok?'PASS · exact match':mismatch>=0?'FAIL · first difference at t '+mismatch:'FAIL · result mismatch';
  $('verdict').classList.toggle('bad',!r.ok);
  $('listing').textContent='View running assembly · '+image.length+' of 64 words';
  $('code').textContent=image.map((row,i)=>hex(i)+'   '+row.text).join('\n');
  const pair=a=>a.map(v=>hex(v)).join('  ');
  if(active==='rx') $('result').textContent='Reading and fault mask in hex · expected '+pair(r.expected)+' · received '+pair(r.results);
  else if(mismatch>=0) {
    const t=trace[mismatch];
    $('result').textContent='At clock '+mismatch+' the reference expects OE '+hex(t.enable)+' and OUT '+hex(t.value)+'. The program produced OE '+hex(t.oe)+' and OUT '+hex(t.out)+'.';
  } else $('result').textContent='Every output level and enable matched the reference. Click the trace or scrub the timeline to inspect an instruction.';
  $('cursor').max=trace.length-1;
  $('cursor').value=mismatch>=0?mismatch:active==='rx'?trace.findIndex(x=>x.input&4)+3:trace.findIndex(x=>x.oe);
  plot();
}
function choose(key){
  active=key;broken=false;
  for(const b of document.querySelectorAll('nav button')) b.setAttribute('aria-pressed',String(b.dataset.role===key));
  $('hint').textContent=profiles[key].hint;
  $('variant').replaceChildren(...profiles[key].cases.map(x=>new Option(x)));
  $('variant').selectedIndex=key==='rx'?2:0;
  $('pattern').style.display=key==='tx'?'none':'flex';
  refresh();
}
function launchBlind(){
  for(let i=7;i>=0;i--) {
    const b=document.createElement('button');
    b.setAttribute('aria-label','Toggle bit '+i);
    b.onclick=()=>{payload^=1<<i;refresh();};
    $('bits').appendChild(b);
  }
  for(const b of document.querySelectorAll('nav button')) b.onclick=()=>choose(b.dataset.role);
  $('fault').onclick=()=>{broken=!broken;refresh();};
  $('cursor').oninput=inspect;
  $('variant').onchange=refresh;
  window.addEventListener('resize',plot);
  choose('peer');
}
if(typeof document!=='undefined') launchBlind();
