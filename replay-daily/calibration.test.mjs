import assert from 'node:assert/strict';
import {calibrate} from './run.mjs';
import test from 'node:test';
test('interpolates clock drift only within clean brackets and preserves source rows',()=>{
 const sku='RE-V5RC-26-4961', id='gogNT8nHRmM', start=Date.parse('2026-11-07T12:00:00Z');
 const data={sku,rows:{},sources:{[id]:{id,start:new Date(start).toISOString(),end:new Date(start+4000000).toISOString()}},queue:[2]};
 const cfg={decisions:{}};
 for(let i=1;i<=3;i++){
  const at=i*200,clip={id,at,end:at+140},actual=new Date(start+(at+5)*1000).toISOString();
  const r=data.rows[i]={id:i,actual,name:'Qualifier #'+i,division:1,round:2,field:'A',red:['1A','2A'],blue:['3B','4B']};
  if(i===2)Object.assign(r,{confidence:'review',proposal:clip,candidates:[id],reason:'Needs source and timing confirmation'});
  else{
   const evidence='Browser OCR: QUAL '+i+', both alliances exact at +'+(9+i)+'s and +'+(15+i)+'s, autonomous clock 0:12 to 0:06.';
   cfg.decisions[i]={sku,actual,...clip,evidence};
   Object.assign(r,{confidence:'verified',clip,reason:evidence});
  }
 }
 const before=structuredClone(data);
 assert.equal(calibrate(data,cfg)[2].at,403);
 assert.deepEqual(calibrate(data,cfg)[2].anchors,[1,3]);
 assert.deepEqual(data,before);
 assert.deepEqual(calibrate(data,cfg,{2:{hold:true}}),{});
 assert.deepEqual(calibrate(data,{decisions:{...cfg.decisions,2:{hold:true}}}),{});
 for(const change of [{previous:{}},{candidates:[id,'another1234']},{division:2},{actual:'2026-11-07T15:00:00Z'},{confidence:'direct'}]){
  const copy=structuredClone(data);Object.assign(copy.rows[2],change);assert.deepEqual(calibrate(copy,cfg),{});
 }
 const changed=structuredClone(data),bad=structuredClone(cfg);
 changed.rows[3].reason=bad.decisions[3].evidence=bad.decisions[3].evidence.replace('+12s','+16s').replace('+18s','+22s');
 assert.deepEqual(calibrate(changed,bad),{});
 delete data.rows[1];
 assert.deepEqual(calibrate(data,cfg),{});
});