'use strict';
// Same embedded V8 DLL/rolling planner as gameplay, with its 24/192 MB limits.
// Recorded NN windows isolate solver lifetime from cold policy preparation.
const fs=require('node:fs'),path=require('node:path'),cp=require('node:child_process');
const root=path.resolve(__dirname,'../..'),dir=path.join(root,'Saved/Diagnostics/FootIKPort20261030');
const script=path.join(dir,'live-embedded-memory.js');
fs.writeFileSync(script,`(function(){
const P=FootIKRequire('live-stair-planner.cjs'),K=FootIKRequire('footik.js'),R=FootIKRequire('recovery.js');
function check(ok,why){if(!ok)throw Error(why);}
const reports=[];
for(const gait of ['walk','run']){
 const input=JSON.parse(readFile(${JSON.stringify(dir.replaceAll('\\','/'))}+'/'+gait+'-flat.input.json')),run=K.decode(input.source,input.parents),speed=gait==='walk'?2:5;
 function window(start,end){
  const roots=[],poses=[];
  for(let tick=start;tick<=end;tick+=4){const time=tick/120,p=K.at(run,time%run.duration),root=[0,0,speed*time],delta=R.sub(root,p.points[0]);roots.push(root);poses.push({points:p.points.slice(1).map(v=>R.add(v,delta)),axes:p.axes.slice(1)});}
  const duration=(end-start)/120;return {...input.source,roots,poses,duration,totalDuration:duration,rootYawDegrees:roots.map(()=>0),directionMeta:{...input.source.directionMeta,totalDuration:duration}};
 }
 const planner=P.create({...input,source:window(0,240),settings:{...input.settings,terrain:'flat'},handoff:false}),cpu=nativeThreadMilliseconds(),wall=Date.now();
 check(planner.plan().ready,'Initial plan');let maxRetained=0;
 for(let tick=0;tick<=14400;tick+=24){
  for(let i=planner.status.through+1;i<=tick;i++){const f=planner.commit(i);check(Math.abs(f.root[2]-speed*i/120)<1e-8,'Root differs');check(f.influence===0&&f.feet.every(x=>x.state==='NN'),'Flat pose changed');}
  maxRetained=Math.max(maxRetained,planner.status.retainedFrames);
  if(tick===14400)break;
  const start=Math.max(0,Math.floor((tick-88)/4)*4);check(planner.plan({source:window(start,tick+144),sourceStartTick:start}).ready,'Replan failed');
 }
 check(maxRetained<=120,'History is not bounded');
 reports.push({gait,seconds:120,plans:planner.status.plans,frames:14401,maxRetained,cpuMs:nativeThreadMilliseconds()-cpu,wallMs:Date.now()-wall});planner.cancel();
}
print(JSON.stringify({passed:true,oldSpaceLimitMB:192,youngSpaceLimitMB:24,recordedNN:true,reports}));})();`);
const result=cp.spawnSync(path.join(dir,'math-build/Release/footik_v8_probe.exe'),[path.join(root,'Content/FootIKLab/Runtime.js'),script],{cwd:root,encoding:'utf8',windowsHide:true,timeout:180000,maxBuffer:1024*1024,env:{...process.env,FOOTIK_DIAG_NORMAL_PRIORITY:'1',FOOTIK_DIAG_LIVE_HEAP:'1',FOOTIK_V8_DLL:path.join(root,'Content/FootIKLab/V8/ClearScriptV8.win-x64.dll')}});
if(result.error||result.status!==0)throw result.error||Error(result.stderr||result.stdout);
const report=JSON.parse(result.stdout);fs.writeFileSync(path.join(dir,'live-embedded-memory.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report,null,2));
