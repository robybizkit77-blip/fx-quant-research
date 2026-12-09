#!/usr/bin/env python3
"""Build a guarded Visual 28 browser-refresh candidate from the versioned registry.
No publication, no Actions, no data substitution. Approved baseline only."""
import argparse, hashlib, json, re
from pathlib import Path
APPROVED="de7f2ce1e59a710e298b71af8308c012900b89e3cfea0cf0a559d2a64d0e307a"
SNAP=re.compile(rb'<script id="snapshot" type="application/json">(.*?)</script>',re.S)
BOOT=r"""
(function(){
  const status=document.createElement('div');
  status.setAttribute('role','status');
  status.style.cssText='position:fixed;right:12px;top:12px;z-index:10000;max-width:85vw;padding:9px 13px;border:1px solid #64748b;border-radius:8px;background:#111827;color:#e5e7eb;font:12px system-ui,sans-serif';
  status.textContent='GitHub · verifica collegamento in corso';
  document.body.appendChild(status);
  Visual28LivePilot.refresh(D,verifiedSharedSeries).then(result=>{
    const added=result.rows.reduce((n,x)=>n+(x.added||0),0),blocked=result.rows.filter(x=>x.status==='PRESERVED'),total=result.rows.length;
    if(added)render();
    status.style.borderColor=blocked.length?'#eab308':'#16a34a';
    status.style.color=blocked.length?'#fde68a':'#86efac';
    status.textContent='GitHub collegato · '+(total-blocked.length)+'/'+total+' serie · +'+added+' osservazioni';
    status.title='Feed '+result.commit+' · '+blocked.length+' bloccate. Dati non collegati e giudizi archiviati. Aggiornamento in memoria, non pubblicato.';
  }).catch(e=>{
    status.style.borderColor='#eab308';
    status.textContent='Collegamento non riuscito · dati archiviati preservati';
    status.title=String(e.message||e);
  });
})();
"""
def sha(b):return hashlib.sha256(b).hexdigest()
def build(raw,config,core):
    if sha(raw)!=APPROVED:raise ValueError("unapproved baseline")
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
    payload=bridge+b"\n"+BOOT.encode()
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
