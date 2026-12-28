import fs from 'node:fs';
import path from 'node:path';
import {execFileSync} from 'node:child_process';
import {completed} from './core.mjs';

export function selectBacklog(calendar,state,index,config,readEvent,now,attempts={}){
 const priority=new Map((config.priority||[]).map((sku,i)=>[sku,i]));
 const known=new Set([...Object.keys(index.events),...Object.keys(config.candidates||{}),...(config.priority||[]),...Object.values(config.sources).map(s=>s.sku)]);
 const rank=e=>{
  const row=state.events[e.sku];
  if(row?.total){
   if(!row.review||!readEvent(e.sku)?.discovery?.startsWith('No YouTube key'))return 99;
   return 0;
  }
  if(row?.checked&&now-Date.parse(row.checked)<7*86400000)return 99;
  return known.has(e.sku)?1:2;
 };
 return calendar.filter(e=>!/^cancel+ed/i.test(e.name||'')&&
  (!e.end||!e.divisions?.length||completed(e,now))&&
  (!attempts[e.sku]||now-attempts[e.sku]>=86400000))
 .map(e=>({...e,rank:rank(e)})).filter(e=>e.rank<99)
 .sort((a,b)=>a.rank-b.rank||(priority.get(a.sku)??Infinity)-(priority.get(b.sku)??Infinity)||a.date.localeCompare(b.date)||a.sku.localeCompare(b.sku))
 .slice(0,6).map(e=>e.sku);
}
export function reserve(previous,kind,selection,now){
 const day=new Intl.DateTimeFormat('en-CA',{timeZone:'America/Los_Angeles'}).format(now);
 const ledger=previous?.day===day?structuredClone(previous):{day,daily:0,backlog:0,attempts:previous?.attempts||{}};
 if(!selection.length||ledger[kind]>=(kind==='daily'?24:60))return null;
 ledger[kind]+=12;
 if(kind==='backlog'){
  for(const [sku,time] of Object.entries(ledger.attempts))if(now-time>=86400000)delete ledger.attempts[sku];
  for(const sku of selection)ledger.attempts[sku]=now;
 }
 return ledger;
}
export function book(dir,previous,kind,selection){
 const ledger=reserve(previous,kind,selection,Date.now());
 if(!ledger){console.log('No pending events or no remaining batch allowance');return false}
 const git=(...args)=>execFileSync('git',args,{cwd:dir,stdio:'inherit'});
 fs.writeFileSync(path.join(dir,'quota.json'),JSON.stringify(ledger)+'\n');
 git('add','quota.json');
 git('-c','user.name=RoboCoach','-c','user.email=github-actions[bot]@users.noreply.github.com','commit','-m','Reserve '+kind+' YouTube batch');
 git('push','origin','HEAD:refs/heads/replay-data');
 console.log('Reserved searches',ledger.day,ledger.daily,ledger.backlog);
 return true;
}
