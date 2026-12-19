#!/usr/bin/env python3
"""Build a guarded Visual 28 browser-refresh candidate from the versioned registry.
No publication, no Actions, no data substitution. Approved baseline only."""
import argparse, hashlib, json, re
from pathlib import Path
APPROVED="de7f2ce1e59a710e298b71af8308c012900b89e3cfea0cf0a559d2a64d0e307a"
SNAP=re.compile(rb'<script id="snapshot" type="application/json">(.*?)</script>',re.S)
BOOT=r"""
(function(){
 const status=document.createElement('div');status.setAttribute('role','status');status.id='visual28-live-status';
 status.style.cssText='position:fixed;top:8px;right:8px;z-index:2147483647;max-width:min(390px,calc(100vw - 16px));padding:10px 14px;border:1px solid #53677d;border-radius:8px;background:#111b2b;color:#e3eaf3;font:13px/1.45 system-ui,sans-serif;box-shadow:0 2px 12px #0005';
 status.textContent='Verifica collegamento GitHub: serie macro';document.body.appendChild(status);
 Visual28LivePilot.refresh(D,verifiedSharedSeries).then(result=>{
   const added=result.rows.reduce((n,x)=>n+(x.added||0),0),blocked=result.rows.filter(x=>x.status==='PRESERVED'),total=result.rows.length;
   status.style.borderColor=blocked.length?'#e4ad55':'#46bf8a';
   status.textContent='GitHub collegato - '+(total-blocked.length)+'/'+total+' serie - '+added+' nuove osservazioni.';
   const small=document.createElement('div');small.style.cssText='font-size:11px;color:#aab8ca;margin-top:3px';small.textContent='Copertura parziale: '+total+'/1.240. Altri dati e giudizi archiviati. '+new Date().toLocaleTimeString('it-IT');status.appendChild(small);
   status.title='Commit '+result.commit;
   const revisions=result.rows.filter(x=>x.revision);
   if(revisions.length){const b=document.createElement('button');b.textContent='Esporta revisioni da verificare ('+revisions.length+')';b.onclick=()=>{const url=URL.createObjectURL(new Blob([JSON.stringify({commit:result.commit,publication:false,revisions},null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='FX_Quant_revisioni_'+result.commit.slice(0,8)+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};status.appendChild(b);}
   if(blocked.length){const detail=document.createElement('details');const sum=document.createElement('summary');sum.textContent='Serie bloccate: '+blocked.length;detail.appendChild(sum);for(const row of blocked){const p=document.createElement('div');p.textContent=row.id+' - '+row.reason+(row.revision?' ('+row.revision.changed_count+' valori rivisti; storico intatto)':'');detail.appendChild(p)}status.appendChild(detail)}
   if(added){try{render()}catch(e){status.style.borderColor='#e4ad55';small.textContent+=' - Dati acquisiti, ridisegno non riuscito.';console.error(e)}}
 }).catch(e=>{status.style.borderColor='#e4ad55';status.textContent='Collegamento non riuscito - '+String(e.message||e).slice(0,120)+'. Storico preservato.';});
})();
"""
def sha(b):return hashlib.sha256(b).hexdigest()
def build(raw,config,core,*,boot=None,approved=None):
    if sha(raw)!=(APPROVED if approved is None else approved):raise ValueError("unapproved baseline")
    matches=list(SNAP.finditer(raw))
    if len(matches)!=1:raise ValueError("snapshot marker")
    data=json.loads(matches[0].group(1))
    if sum(map(len,data["macro"].values()))!=1240:raise ValueError("inventory")
    if len(config)!=len({(r["c"],r["id"]) for r in config}):raise ValueError("duplicate contract")
    for r in config:
        rows=[x for x in data["macro"][r["c"]] if x.get("engine_series_id")==r["id"]]
        if len(rows)!=1 or any(rows[0].get(k)!=v for k,v in r["site"].items()):raise ValueError("contract identity "+r["id"])
    config_bytes=json.dumps(config,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()
    bridge=b"(function(root){\n'use strict';\nconst repo='robybizkit77-blip/global-macro-fx-quant',contracts="+config_bytes+b";"+core
    payload=bridge+b"\n"+(BOOT if boot is None else boot).encode()
    if b"</script" in payload.lower():raise ValueError("unsafe script")
    end=raw.rfind(b"</body>")
    if end<0:raise ValueError("closing body")
    out=raw[:end]+b"<script>\n"+payload+b"\n</script>\n"+raw[end:]
    if SNAP.search(out).group(1)!=matches[0].group(1):raise ValueError("snapshot changed")
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--site",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    if a.output.exists() or any((x/".git").exists() for x in a.output.resolve().parents):raise ValueError("new output outside Git worktree required")
    root=Path(__file__).parent
    config=json.loads((root/"visual28_live_contracts_v1.json").read_text())
    core=(root/"visual28_live_bridge_core.js").read_bytes()
    out=build(a.site.read_bytes(),config,core)
    with a.output.open("xb") as f:f.write(out)
    print(json.dumps({"contracts":len(config),"sha256":sha(out),"publication":False}))
if __name__=="__main__":main()
