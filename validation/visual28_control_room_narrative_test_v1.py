"""Regression checks: pass a production-equivalent HTML (before the narrative patch)."""
import argparse
import re
import subprocess
from pathlib import Path
from tools.visual28_control_room_narrative_v1 import HELPER, integrate_control_room

CASES = r'''
const assert=require('node:assert/strict');
const names={CAD:'Canada',AUD:'Australia'},D={fx:{pairs:{CADJPY:{}}}};
const fxCurrentPairEvidence=()=>({a:'CAD',b:'JPY',pair:'CADJPY',fav:'CAD',gap:30,side:1,price:-.52,change:-15.3,w:{first:['2026-12-07'],last:['2026-12-14']}});
const day=x=>x,ratesDateAge=()=>2;
const risk=(first,last,later=false)=>crNarrativeRisk({ok:true,first,last},{stress:later});
assert.match(risk([0,100,10,3],[0,95,12,4],true),/deterioramento concorde/);
assert.doesNotMatch(risk([0,100,10,3],[0,95,12,4],true),/recupero/);
assert.match(risk([0,100,10,3],[0,105,8,2],true),/più favorevoli/);
assert.match(risk([0,100,10,3],[0,105,12,2]),/resta misto/);
assert.match(crNarrativeRisk({ok:false},{stress:true}),/Sospendo/);
assert.match(crNarrativePair({},'2026-12-16').read,/CAD\/JPY.*contrario/);
assert.match(crNarrativePair({},'2026-12-16').watch,/stabilizzazione/);
assert.match(crNarrativeMacro([{c:'CAD'}],[{c:'AUD'}],{CAD:{areas:[{area:'Credito',score:40}]},AUD:{areas:[{area:'Attività',score:-40}]}}),/Canada: credito.*Australia: attività/);
assert.match(crNarrativePolicy({AUD:{c:'AUD',bank:{want:'Pressione a mantenere restrizione',can:'Ulteriore stretta: margine limitato'}}},[],[]),/AUD.*non una previsione/);
console.log('9/9 narrative checks');
'''

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--html',type=Path,required=True);a=p.parse_args()
    before=a.html.read_bytes();after=integrate_control_room(before)
    for pat in [rb'<style\b[^>]*>.*?</style>',rb'<script id="snapshot" type="application/json">.*?</script>',rb'data:image/[^\x22\x27\s)]+']:
        left,right=re.findall(pat,before,re.S),re.findall(pat,after,re.S)
        assert left and left==right, 'Immutable data/style/image mismatch'
    scripts=re.findall(rb'<script\b[^>]*>(.*?)</script>',after,re.S)
    for code in scripts[1:]:subprocess.run(['node','--check'],input=code,check=True)
    subprocess.run(['node'],input=(HELPER+CASES).encode(),check=True)
    print('CSS, snapshot, original image references and script syntax verified')
if __name__=='__main__':main()
