"""Check rendered-source invariants and guardrails for qualitative bank comments."""
import re, subprocess, tempfile
from pathlib import Path
from tools.visual28_bank_narrative_v1 import JS, integrate_bank_narrative

def main():
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--html', type=Path, required=True, help='candidate before bank editorial integration')
    args=parser.parse_args()
    base=args.html.read_bytes()
    out=integrate_bank_narrative(base)
    for pattern in [rb'<style[^>]*>.*?</style>',rb'<script[^>]*id="snapshot"[^>]*>.*?</script>',rb'data:image/[^\s"\']+']:
        assert re.findall(pattern,base,re.S)==re.findall(pattern,out,re.S)
    assert out.count(b'function fxqBankNarrativeV1')==1
    try: integrate_bank_narrative(out)
    except ValueError: pass
    else: raise AssertionError('duplicate insertion accepted')
    test=r"""
const assert=require('node:assert/strict');
const num=(v,n)=>v.toFixed(n), day=d=>d, ratesDateAge=(a,b)=>(Date.parse(b)-Date.parse(a))/86400000;
const fxqCountryArea=a=>({row:a.row}),fxqCountryEvidence=r=>r.label+' evidence.';
const b={target:{ok:true,label:'CPI',value:4.9,prev:4.8,period:'2026-10',status:'Sopra il target'},speed:1,accel:-1,want:'Pressione a mantenere restrizione',can:'Ulteriore stretta: margine limitato',context:[],scores:{Attività:-1,Credito:-1},asOf:'2026-12-16'};
const m={areas:[{area:'Attività',score:-1,row:{label:'PIL',speedRank:-1}},{area:'Credito',score:-1,row:{label:'Prestiti',speedRank:-2}}]};
const p={last_date:'2026-12-09',next_meeting:'2027-01-20'};
const a={kind:'FUTURES',weekly_comparison_verified:true,nodes:{'6m':{as_of:'2026-12-15',weekly_change_bp:-2}},narrative:'Dati archiviati. Nessuna probabilità.'};
let r=fxqBankNarrativeV1('AUD',b,m,p,a);
assert.match(r.want,/4.90%/);assert.match(r.want,/4.80%/);assert.match(r.want,/meno slancio/);
assert.match(r.can,/debolezza della domanda/);assert.match(r.watch,/Prestiti/);assert.match(r.price,/calo del riferimento/);
r=fxqBankNarrativeV1('AUD',b,m,{...p,next_meeting:'2026-12-16'},a);
assert.match(r.price,/Non disponiamo/);assert.doesNotMatch(r.price,/calo del riferimento/);
r=fxqBankNarrativeV1('AUD',{...b,target:{ok:false},speed:null,accel:null,want:'Non determinabile',can:'Non determinabile',scores:{Credito:null}}, {areas:[]},p,{...a,kind:'PROXY FUTURES'});
assert.match(r.want,/Non attribuisco/);assert.match(r.can,/copertura sufficiente/);assert.doesNotMatch(r.price,/calo del riferimento/);
console.log('11 BANK NARRATIVE ASSERTIONS PASSED');
"""
    subprocess.run(['node','-e',JS+test],check=True)
    with tempfile.TemporaryDirectory() as d:
        for i,script in enumerate(re.findall(rb'<script(?:\s[^>]*)?>(.*?)</script>',out,re.S)):
            if not script.strip() or script.lstrip().startswith(b'{'): continue
            p=Path(d)/f'{i}.js';p.write_bytes(script)
            subprocess.run(['node','--check',str(p)],check=True)
    print('CSS, snapshot, inline image references and script syntax preserved')
if __name__=='__main__':main()
