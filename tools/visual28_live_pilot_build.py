#!/usr/bin/env python3
"""Build a private Visual 28 browser-refresh pilot, preserving the approved HTML.
No publication, no Actions, no changes to snapshot bytes.
"""
import argparse,hashlib,re
from pathlib import Path
APPROVED="de7f2ce1e59a710e298b71af8308c012900b89e3cfea0cf0a559d2a64d0e307a"
TAG=b'</body></html>'
SNAP=re.compile(rb'<script id="snapshot" type="application/json">(.*?)</script>',re.S)
BOOT=r"""
(function(){
  const status=document.createElement("p");
  status.setAttribute("role","status");
  status.className="note";
  status.textContent="Aggiornamento automatico in prova: due serie BCE · verifica in corso.";
  document.body.appendChild(status);
  Visual28LivePilot.refresh(D).then(result=>{
    const added=result.rows.reduce((n,x)=>n+(x.added||0),0);
    const blocked=result.rows.filter(x=>x.status==="PRESERVED");
    if(added)render();
    status.textContent="Aggiornamento in prova · BCE 2 serie: "+added+" nuove osservazioni; "+blocked.length+" bloccate. Altre sezioni: dati archiviati, non sincronizzati.";
    status.title="Feed GitHub: "+result.commit;
  }).catch(()=>{
    status.textContent="Aggiornamento in prova non disponibile. Dati archiviati preservati.";
  });
})();
"""
def build(raw,js):
    if hashlib.sha256(raw).hexdigest()!=APPROVED:raise ValueError("unapproved input")
    if raw.count(TAG)!=1 or not raw.endswith(TAG):raise ValueError("unexpected HTML closing marker")
    if b"</script" in js.lower():raise ValueError("unsafe JS")
    result=raw[:-len(TAG)]+b"<script>\n"+js+b"\n"+BOOT.encode()+b"\n</script>"+TAG
    if SNAP.search(raw).group(1)!=SNAP.search(result).group(1):raise ValueError("snapshot changed")
    return result
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--site",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    if a.output.exists() or any((x/".git").exists() for x in a.output.resolve().parents):raise ValueError("new private output required")
    js=Path(__file__).with_name("visual28_live_bridge.js").read_bytes()
    out=build(a.site.read_bytes(),js)
    with a.output.open("xb") as f:f.write(out)
    print(hashlib.sha256(out).hexdigest())
if __name__=="__main__":main()
