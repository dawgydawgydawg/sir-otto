// Replay a real aseqdump capture (deck 2 platter) through the script.
// Run (from controllers/numark-ns7): node test/replay.js mapping/Numark-NS7-Serato-style.js reference/captures/capture-2026-12-09-platter.txt
const fs=require("fs");
const vals={}; let timers=[]; const G="[Channel2]";
global.engine={getValue:(g,k)=>vals[g+k]??0, setValue:(g,k,v)=>{vals[g+k]=v}, setParameter(){},
 makeConnection:(g,k,cb)=>({trigger(){cb(vals[g+k]??0)}}), beginTimer:(ms,f,once)=>{if(!once)timers.push(f);return 1}, stopTimer(){}, softTakeover(){}};
global.midi={sendShortMsg(){}, sendSysexMsg(){}}; global.script={toggleControl(){}};
eval(fs.readFileSync(process.argv[2],"utf8")+";global.NS7S=NS7S;");
let now=0; Date.now=()=>Math.floor(now);
NS7S.init(); const d=NS7S.decks[1];
vals[G+"duration"]=300; vals[G+"rate_ratio"]=1; vals[G+"play"]=1; let pos=60;
const lines=fs.readFileSync(process.argv[3],"utf8").split("\n").filter(l=>/controller 2,|Pitch bend\s+2,/.test(l));
let t0=null, lastT=null, lastTimer=null, switches=[], speeds={};
for(const l of lines){
  const t=parseFloat(l)*1000; if(t0===null){t0=t; lastT=t; lastTimer=t;}
  // engine integrates position between events
  const spd = vals[G+"scratch2_enable"] ? vals[G+"scratch2"] : 1;
  pos+=spd*(t-lastT)/1000; lastT=t; vals[G+"playposition"]=pos/300; now=t;
  while(t-lastTimer>20){ lastTimer+=20; timers.forEach(f=>f()); }
  const v=parseInt(l.split("value")[1]);
  const was=d.following;
  if(l.includes("Control change")) NS7S.platterEncoder(0,2,v,0xB0,G);
  else { const r=v+8192; NS7S.platterTiming(0,r&127,r>>7,0xE2,G); }
  if(was!==d.following) switches.push(((t-t0)/1000).toFixed(2)+(d.following?" follow":" normal"));
  const sec=Math.floor((t-t0)/1000); (speeds[sec]=speeds[sec]||[]).push(d.speed);
}
console.log("handovers:", switches.length, switches.slice(0,40).join(", "));
for(const sec of [3,8,12,26,30,58]){ const a=speeds[sec]; const m=a.reduce((x,y)=>x+y)/a.length; const sd=Math.sqrt(a.reduce((x,y)=>x+(y-m)**2,0)/a.length);
  console.log(`t=${sec}s speed mean ${m.toFixed(4)} sd ${sd.toFixed(4)} min ${Math.min(...a).toFixed(4)} max ${Math.max(...a).toFixed(4)}`); }
