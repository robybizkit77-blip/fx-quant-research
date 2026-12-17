import argparse,re,subprocess
from pathlib import Path
from tools.visual28_research_narrative_v1 import JS,integrate_research_narrative
def main():
    p=argparse.ArgumentParser();p.add_argument('--html',type=Path,required=True);a=p.parse_args()
    base=a.html.read_bytes();out=integrate_research_narrative(base)
    for pat in [rb'<style[^>]*>.*?</style>',rb'<script[^>]*id="snapshot"[^>]*>.*?</script>',rb'data:image/[^\s"\']+',rb'const research(?:Reports|Topics)=.*?;\n',rb"const archive='<details>.*?;\n"]:
        assert re.findall(pat,base,re.S)==re.findall(pat,out,re.S),pat
    assert out.count(b'function fxqResearchBriefV1')==1
    test=r"""
const assert=require('node:assert/strict'),day=x=>x,ratesDateAge=(a,b)=>(Date.parse(b)-Date.parse(a))/864e5,crNarrativeRisk=()=> 'RISCHIO_VERIFICATO';
const asof='2026-12-17',rows=['USD','GBP','EUR','JPY','CHF','AUD','NZD','CAD'].map((c,i)=>({c,v:1-i/4})),w={first:'2026-12-09',last:'2026-12-16',rows},p={read:'EVIDENZA',watch:'VERIFICA'};
let q=fxqResearchBriefV1(asof,{weekly:w},p,{ok:true,last:['2026-12-16']},{});
assert.match(q.body,/USD e GBP/);assert.match(q.body,/NZD e CAD/);assert.match(q.body,/EVIDENZA/);assert.match(q.body,/RISCHIO_VERIFICATO/);assert.match(q.watch,/non sono il briefing di oggi/);
q=fxqResearchBriefV1(asof,{weekly:{...w,last:'2026-12-01'}},null,{ok:false},{});
assert.match(q.body,/arretrati/);assert.doesNotMatch(q.body,/USD e GBP/);assert.match(q.body,/non è verificabile/);
q=fxqResearchBriefV1(asof,{weekly:{...w,last:'2026-12-18'}},null,null,null);assert.match(q.body,/arretrati/);
assert.match(fxqResearchStatusV1([['x','y','2026-11-27']],{edition_date:'2026-11-27'},asof),/archivio di ricerca/);
assert.match(fxqResearchStatusV1([],null,asof),/Nessuna edizione/);
assert.match(fxqResearchPurposeV1('position','COT Commodities',''),/Money Managers/);
assert.match(fxqResearchPurposeV1('macro','Weekly CB Pricing G8',''),/proxy/);
assert.equal(fxqResearchPurposeV1('x','unknown','original'),'original');
console.log('14 RESEARCH NARRATIVE ASSERTIONS PASSED');
"""
    subprocess.run(['node','-e',JS+test],check=True)
    print('CSS, snapshot, inline image references, report catalog and archived briefing preserved')
if __name__=='__main__':main()
