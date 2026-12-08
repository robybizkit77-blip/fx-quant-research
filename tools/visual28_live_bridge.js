/* Visual 28 pilot: refresh two ECB series from the existing public engine.
   No publishing, no credentials, no writes, no synthetic market observations. */
(function(root){
  "use strict";
  const repo="robybizkit77-blip/global-macro-fx-quant";
  const source="https://github.com/"+repo+"/blob/main/live_data/sections/MACRO_SERIES.json";
  const contracts=[
    {id:"EA_EUROSYSTEM_TOTAL_ASSETS_history_value",code:"ILM.W.U2.C.T000000.Z5.Z01",freq:"W",siteFreq:"weekly",label:"Eurosistema — totale attivi"},
    {id:"EA_EXCESS_LIQUIDITY_history_value",code:"ILM.D.U2.C.EXLIQ.U2.EUR",freq:"D",siteFreq:"daily",label:"Liquidità in eccesso",view:"liquidity"}
  ];
  const need=(x,m)=>{if(!x)throw Error(m)};
  const hash=x=>typeof x==="string"&&/^[a-f0-9]{64}$/.test(x);
  function period(t,f){
    need(typeof t==="string","period type");
    if(f==="W"){
      need(/^\d{4}-W\d{2}$/.test(t),"ISO week");
      const y=+t.slice(0,4),w=+t.slice(-2),j=new Date(Date.UTC(y,0,4)),m=new Date(j);
      m.setUTCDate(j.getUTCDate()-((j.getUTCDay()+6)%7)+7*(w-1));
      const th=new Date(m);th.setUTCDate(m.getUTCDate()+3);
      need(w>=1&&w<=53&&th.getUTCFullYear()===y,"ISO week range");return t;
    }
    const p=t.endsWith("T00:00:00Z")?t.slice(0,10):t;
    need(/^\d{4}-\d{2}-\d{2}$/.test(p)&&new Date(p+"T00:00:00Z").toISOString().slice(0,10)===p,"daily date");return p;
  }
  function end(t,f){
    if(f==="D")return t;
    const j=new Date(Date.UTC(+t.slice(0,4),0,4));
    j.setUTCDate(j.getUTCDate()-((j.getUTCDay()+6)%7)+7*(+t.slice(-2)-1)+6);
    return j.toISOString().slice(0,10);
  }
  function history(x,f,today){
    need(x&&Array.isArray(x.dates)&&Array.isArray(x.values)&&x.dates.length&&x.dates.length===x.values.length,"history length");
    const keys=x.dates.map(t=>period(t,f));
    need(keys.every((k,i)=>!i||k>keys[i-1])&&keys.every(k=>end(k,f)<=today),"history order or future");
    need(x.values.every(Number.isFinite)&&x.last_date===x.dates.at(-1)&&x.last_value===x.values.at(-1),"history values/summary");
    if("observation_count" in x)need(x.observation_count===keys.length,"count");
    return new Map(keys.map((k,i)=>[k,x.values[i]]));
  }
  function overlap(a,b,min){
    const ak=[...a.keys()],bk=[...b.keys()],lo=ak[0]>bk[0]?ak[0]:bk[0],hi=ak.at(-1)<bk.at(-1)?ak.at(-1):bk.at(-1);
    const aa=[...a].filter(([k])=>k>=lo&&k<=hi),bb=[...b].filter(([k])=>k>=lo&&k<=hi);
    need(aa.length>=min&&aa.length===bb.length&&aa.every(([k,v],i)=>bb[i][0]===k&&bb[i][1]===v),"historical overlap conflict");
    return aa.length;
  }
  function append(x,tail,receipt){
    const out={...x,dates:x.dates.concat(tail.map(z=>z[0])),values:x.values.concat(tail.map(z=>z[1]))};
    out.last_date=out.dates.at(-1);out.last_value=out.values.at(-1);
    if("observation_count" in x)out.observation_count=out.dates.length;
    if(receipt)out.staging_update_receipt=receipt;
    return out;
  }
  function apply(D,feed,today,commit){
    need(/^[a-f0-9]{40}$/.test(commit),"commit identity");
    need(Object.values(D.macro).reduce((a,v)=>a+v.length,0)===1240,"site series inventory");
    const changes=[],rows=[];
    for(const c of contracts){
      try{
        const hits=D.macro.EUR.map((x,i)=>[x,i]).filter(([x])=>x.engine_series_id===c.id);
        const remote=feed.EUR.filter(x=>x.id===c.id);
        need(hits.length===1&&remote.length===1,"unique series identity");
        const [x,i]=hits[0],y=remote[0],p=y.current_vintage_provenance;
        need(x.label===c.label&&x.unit==="EUR millions"&&x.frequency===c.siteFreq&&x.source_url===source&&y.unit===x.unit&&y.frequency===c.freq,"series definition");
        const u=new URL(p.source_url);
        need(p.status==="ECB_CURRENT_REVISED_HISTORY_NOT_PIT"&&p.source_series_id===c.code&&p.no_synthetic_dates===true&&p.source_series_first_release_PIT_certified===false&&hash(p.source_csv_sha256)&&u.origin==="https://data-api.ecb.europa.eu"&&!u.username&&!u.password&&u.pathname==="/service/data/"+c.code.replace("ILM.","ILM/")&&u.searchParams.get("format")==="csvdata","ECB source contract");
        const seen=period(p.runner_first_seen_utc.slice(0,10),"D");
        const a=history(x,c.freq,today),b=history(y,c.freq,today);
        need(seen<=today&&end([...b.keys()].at(-1),c.freq)<=seen,"source chronology");
        const n=overlap(a,b,20),last=[...a.keys()].at(-1),tail=[...b].filter(([k])=>k>last);
        let view=null;
        if(c.view){
          view=D.liq.EUR[c.view];
          need(["label","unit","source_url","source_series_id"].every(k=>(view[k]??null)===(x[k]??null)),"shared identity");
          const v=history(view,c.freq,today);
          need([...v.keys()].at(-1)===last&&[...v].every(([k,z])=>a.get(k)===z),"shared history conflict");
        }
        if(!tail.length){rows.push({id:c.id,status:"UNCHANGED",overlap:n,added:0});continue;}
        need(x.staging_update_receipt?.source_csv_sha256!==p.source_csv_sha256,"new source receipt required");
        const next=append(x,tail,{status:"BROWSER_LIVE_PILOT",upstream_commit:commit,source_csv_sha256:p.source_csv_sha256,first_release_PIT_certified:false,overlap_exact:n});
        changes.push({i,next,view:c.view,viewNext:view?append(view,tail):null});
        rows.push({id:c.id,status:"APPENDED",overlap:n,added:tail.length,last:next.last_date});
      }catch(e){rows.push({id:c.id,status:"PRESERVED",reason:String(e.message||e)});}
    }
    for(const r of changes){D.macro.EUR[r.i]=r.next;if(r.view)D.liq.EUR[r.view]=r.viewNext;}
    return rows;
  }
  async function get(url){
    const r=await fetch(url,{cache:"no-store",credentials:"omit",signal:AbortSignal.timeout(12000)});
    need(r.ok,"HTTP "+r.status);return r;
  }
  async function refresh(D){
    const head=await (await get("https://api.github.com/repos/"+repo+"/commits/main")).json();
    const commit=head.sha;need(/^[a-f0-9]{40}$/.test(commit),"upstream commit");
    const base="https://raw.githubusercontent.com/"+repo+"/"+commit+"/live_data/";
    const m=await (await get(base+"manifest.v2.json")).json();
    need(m.schema==="GMFQ_LIVE_DATA_MANIFEST_V2"&&m.status==="PASS"&&Array.isArray(m.failures)&&!m.failures.length,"manifest");
    const hits=m.sections.filter(x=>x.key==="MACRO_SERIES");
    need(hits.length===1&&hits[0].file==="MACRO_SERIES.json"&&hits[0].direct_update_allowed===true&&hits[0].mode==="DIRECT_SINGLE_PART"&&hash(hits[0].sha256)&&Number.isInteger(hits[0].bytes)&&hits[0].bytes>0&&hits[0].bytes<=5000000,"manifest entry");
    const buf=await (await get(base+"sections/MACRO_SERIES.json")).arrayBuffer();
    need(buf.byteLength===hits[0].bytes,"payload length");
    const digest=[...new Uint8Array(await crypto.subtle.digest("SHA-256",buf))].map(x=>x.toString(16).padStart(2,"0")).join("");
    need(digest===hits[0].sha256,"payload checksum");
    const feed=JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(buf));
    return {commit,rows:apply(D,feed,new Date().toISOString().slice(0,10),commit)};
  }
  const api={apply,refresh};
  if(typeof module!=="undefined"&&module.exports)module.exports=api;
  else root.Visual28LivePilot=api;
})(typeof globalThis!=="undefined"?globalThis:this);
