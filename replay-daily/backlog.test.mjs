import test from 'node:test';
import assert from 'node:assert/strict';
import {selectBacklog,reserve} from './backlog.mjs';
const now=Date.parse('2026-12-23T12:00Z');
test('Pacific rollover, reserved daily headroom and retry cooldown',()=>{
 let ledger;
 for(let i=0;i<5;i++)ledger=reserve(ledger,'backlog',['A'],now);
 assert.equal(ledger.backlog,60);
 assert.equal(reserve(ledger,'backlog',['B'],Date.parse('2026-12-24T07:59Z')),null);
 for(let i=0;i<2;i++)ledger=reserve(ledger,'daily',['D'],now);
 assert.equal(reserve(ledger,'daily',['D'],now),null);
 assert.equal(reserve(ledger,'backlog',['B'],Date.parse('2026-12-24T08:01Z')).backlog,12);
 assert.equal(reserve(null,'backlog',[],now),null);
});
test('missed searches then known feeds then new events, no duplicate work',()=>{
 const calendar=Array.from('ABCDEFGHIJK',sku=>({sku,date:'2026-11-01'}));
 const state={events:{A:{total:1,review:1},B:{total:2,review:2},C:{total:1,review:0}}};
 const choose=attempts=>selectBacklog(calendar,state,{events:{K:{}}},{sources:{}},sku=>({discovery:sku==='B'?'No YouTube key.':'YouTube checked'}),now,attempts);
 assert.deepEqual(choose(),['B','K','D','E','F','G']);
 assert.deepEqual(choose(Object.fromEntries(choose().map(k=>[k,now]))),['H','I','J']);
});
