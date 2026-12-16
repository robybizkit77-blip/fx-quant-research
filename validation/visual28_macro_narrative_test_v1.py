"""Read-only validation of the shared G8 narrative on the exact preceding HTML."""
import argparse
import re
import subprocess
from pathlib import Path
from tools.visual28_macro_narrative_v1 import JS, integrate_macro_narrative

TESTS = r'''
const assert=require('node:assert/strict');
const day=x=>x,ratesDateAge=()=>2;
let mv02Country=()=>({macro:'PIL e lavoro.',bank:'Inflazione.',fx:'FX non valutato.',watch:[{i:1},{i:2},{i:3}]});
const D={fx:{pairs:{USDCAD:{}}},macro:{CAD:[{label:'Disoccupazione'}]}};
const cr02FX=()=>({first:'2026-12-09',last:'2026-12-16',rows:[{c:'CAD',v:.12}]});
const forexMarketWindow=()=>({first:['2026-12-07',1,1.3],last:['2026-12-14',1.1,1.31],stale:false});
const bankMacroEvaluate=()=>({target:{ok:true},speed:20,accel:-1,want:'Pressione a mantenere restrizione',can:'Ulteriore stretta: margine limitato'});
const row={label:'Disoccupazione',included:true,ok:true,date:'2026-10',velocity:-.2,polarity:-1,direction:-1,mode:'d',frequency:'monthly',window:3,speedRank:-60,turn:-1};
const model={score:-20,asOf:'2026-12-16',metrics:{speed:{value:-10},accel:{value:5}},areas:[{area:'Lavoro',score:-25,rows:[row]},{area:'Credito',score:-5,rows:[]}]};
assert.equal(fxqCountryArea({score:null,rows:[row]}).row,null);
assert.equal(fxqCountryArea({score:-1,rows:[{...row,ok:false}]}).row,null);
assert.equal(fxqCountryArea({score:-1,rows:[{...row,pilotRole:'research_pilot_only'}]}).row,null);
assert.match(fxqCountryEvidence(row),/media della misura negli ultimi 3 mesi sale/);
assert.match(fxqCountryEvidence({...row,mode:'y'}),/variazioni annue/);
const result=mv02Country('CAD',model);
assert.match(result.macro,/Lavoro: segnali in peggioramento/);
assert.match(result.macro,/Credito: segnali in peggioramento/);
assert.match(result.macro,/pressione negativa si attenua/);
assert.match(result.macro,/non svolta economica confermata/);
assert.match(result.bank,/WANT.*CAN/);
assert.match(result.fx,/Contro USD.*sfavorevole/);
assert.match(fxqCountryMacro('CAD',{...model,score:null},result),/copertura ciclica complessiva è incompleta/);
assert.equal(result.watch[0].i,0); assert.match(result.watch[0].why,/redditi e consumi/);
assert.doesNotMatch(fxqCountryMacro('CAD',{...model,score:null,areas:[]},{macro:'Copertura parziale.'}),/  /);
console.log('15/15 narrative checks passed');
'''

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--html',type=Path,required=True);a=p.parse_args()
    before=a.html.read_bytes();after=integrate_macro_narrative(before)
    for pat in [rb'<style\b[^>]*>.*?</style>',rb'<script id="snapshot" type="application/json">.*?</script>',rb'data:image/[^\x22\x27\s)]+']:
        left,right=re.findall(pat,before,re.S),re.findall(pat,after,re.S)
        assert left and left==right,'Immutable CSS, snapshot or image mismatch'
    for script in re.findall(rb'<script\b[^>]*>(.*?)</script>',after,re.S)[1:]:subprocess.run(['node','--check'],input=script,check=True)
    # Declarations must exist before the wrapper is assigned.
    prefix=TESTS[:TESTS.index('assert.equal')];checks=TESTS[TESTS.index('assert.equal'):]
    subprocess.run(['node'],input=(prefix+JS+checks).encode(),check=True)
    print('CSS, snapshot, original image references and script syntax verified')
if __name__=='__main__':main()
