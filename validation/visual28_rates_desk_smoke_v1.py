"""Verify JS syntax of every executable script and exercise the existing rates panel.
Isolated Node rendering with stub helpers, not a full browser/navigation test.
"""
import argparse,json,re,subprocess,tempfile
from pathlib import Path
from validation.visual28_continuity_v1 import need
def check(raw):
    scripts=re.findall(rb'<script\b([^>]*)>(.*?)</script\s*>',raw,re.I|re.S)
    code=[body for attrs,body in scripts if b'application/json' not in attrs and b'src=' not in attrs]
    hits=[x for x in code if b'const fxqArchivedCurveDeskV1=' in x]
    need(len(hits)==1,"rates desk script identity")
    parts=re.findall(rb'const fxqArchivedCurveDeskV1=(\{[^\n]*\});\nfunction rdGov\(c\)\{(.*?)\n\}(?=\r?\nsection=function\(id\))',hits[0],re.S)
    need(len(parts)==1,"rates panel marker")
    payload,body=parts[0];data=json.loads(payload)
    need(set(data)=={"USD","EUR","GBP","JPY","CHF","CAD","AUD","NZD"},"G8 inventory")
    for x in data.values():
        if x is not None:need(x["status"]=="OK" and x["from"]<x["to"],"curve data")
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/"check.js"
        for script in code:
            path.write_bytes(script)
            subprocess.run(["node","--check",str(path)],check=True,capture_output=True)
        harness=b"""
const assert=require('node:assert/strict');
const deskCall=(...a)=>a.join(' ');
const panel=(...a)=>a.join(' ');
const table=(...a)=>JSON.stringify(a);
const day=x=>x;
const rdDir=x=>x>0?'In rialzo':x<0?'In calo':'Stabile';
const deltaText=x=>x+' pb';
const ratesDateAge=()=>12;
const fxqArchivedCurveDeskV1="""+payload+b""";
function rdGov(c){"""+body+b"""
}
for(const [c,q] of Object.entries(fxqArchivedCurveDeskV1)){
 const result=rdGov(c);
 if(q){assert(result.includes(q.from)&&result.includes(q.to)&&result.includes('Storico')&&result.includes('non quotazione live'))}
 else assert(result.includes('Curva non validata'));
}
assert(rdGov('UNKNOWN').includes('Curva non validata'));
console.log('G8_RATES_RENDER_SMOKE=PASS');
"""
        path.write_bytes(harness)
        subprocess.run(["node",str(path)],check=True)
    print(json.dumps({"executable_scripts_checked":len(code),"countries_rendered":len(data),"valid_curves":sum(x is not None for x in data.values()),"full_browser_test":False}))
def main():
    p=argparse.ArgumentParser();p.add_argument("--html",type=Path,required=True);a=p.parse_args();check(a.html.read_bytes())
if __name__=="__main__":main()
