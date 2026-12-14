'use strict';
// Run with --expose-gc --max-old-space-size=192. Keep the native heap budget:
// raising it would conceal retention of retired rolling plans.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const P=require('./live-stair-planner.cjs'),K=require('../../Labs/FootIKLab/footik.js'),R=require('../../Labs/FootIKLab/recovery.js');
const folder=path.resolve(__dirname,'../../Saved/Diagnostics/FootIKPort20261030');
const settle=async()=>{await new Promise(resolve=>setImmediate(resolve));global.gc();return process.memoryUsage().heapUsed/1048576;};
async function check(gait){
 const input=JSON.parse(fs.readFileSync(path.join(folder,gait+'-flat.input.json'))),run=K.decode(input.source,input.parents);
 const speed=gait==='walk'?2:5;
 function window(start,end){
  const roots=[],poses=[];
  for(let tick=start;tick<=end;tick+=4){
   const t=tick/120,p=K.at(run,t%run.duration),root=[0,0,speed*t],delta=R.sub(root,p.points[0]);
   roots.push(root);poses.push({points:p.points.slice(1).map(v=>R.add(v,delta)),axes:p.axes.slice(1)});
  }
  const duration=(end-start)/120;
  return {...input.source,roots,poses,duration,totalDuration:duration,rootYawDegrees:roots.map(()=>0),directionMeta:{...input.source.directionMeta,totalDuration:duration}};
 }
 const planner=P.create({...input,source:window(0,240),settings:{...input.settings,terrain:'flat'},handoff:false}),samples=[];
 await planner.plan();let maxRetained=0;
 for(let second=0;second<=120;second++){
  const tick=second*120;
  for(let i=planner.status.through+1;i<=tick;i++){
   const f=planner.commit(i);assert(Math.abs(f.root[2]-speed*i/120)<1e-8);
   assert.equal(f.influence,0);assert.deepEqual(f.pose,f.raw);
  }
  maxRetained=Math.max(maxRetained,planner.status.retainedFrames);
  if(second%10===0)samples.push({second,heapMB:await settle()});
  if(second===120)break;
  const start=Math.max(0,tick-88),next=await planner.plan({source:window(start,tick+144),sourceStartTick:start});
  assert(next.ready,JSON.stringify(next.continuity));
 }
 const steady=samples.filter(s=>s.second>=20),growth=steady.at(-1).heapMB-steady[0].heapMB;
 assert(maxRetained<=216);assert(growth<8,'Retired live plans remain reachable: '+growth+' MB');
 planner.cancel();const afterCloseMB=await settle();
 return {gait,seconds:120,plans:planner.status.plans,maxRetained,growthMB:growth,afterCloseMB,samples};
}
async function main(){
 assert.equal(typeof global.gc,'function','Use node --expose-gc --max-old-space-size=192');
 const reports=[];for(const gait of ['walk','run'])reports.push(await check(gait));
 const terrain=[];
 for(const name of ['walk-stairs','run-stairs','walk-down','run-down']){
  const input=JSON.parse(fs.readFileSync(path.join(folder,name+'.input.json'))),refs=[],prepare=K.prepare;
  K.prepare=(...args)=>{const model=prepare(...args);refs.push(new WeakRef(model));return model;};
  const planner=P.create({...input,handoff:false});
  try{
   assert((await planner.plan()).ready);
   for(let round=0;round<12;round++){
    for(let i=planner.status.through+1;i<=round*12;i++)planner.commit(i);
    assert((await planner.plan({settings:input.settings})).ready);
    await settle();
   }
   const heapMB=await settle(),retainedModels=refs.filter(ref=>ref.deref()).length;
   assert(retainedModels<=2,name+' retains '+retainedModels+' completed plans');
   terrain.push({name,plans:refs.length,retainedModels,heapMB});
  }finally{K.prepare=prepare;planner.cancel();}
 }
 const report={passed:true,reports,terrain,note:'Recorded NN sources through the real rolling planner; no live NN inference or Unreal frame-rate claim.'};
 console.log(JSON.stringify(report,null,2));
 if(process.argv.includes('--write'))fs.writeFileSync(path.join(folder,'live-planner-memory.json'),JSON.stringify(report,null,2));
}
main().catch(error=>{console.error(error);process.exitCode=1;});
