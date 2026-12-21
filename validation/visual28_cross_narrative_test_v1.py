import re, subprocess,tempfile
from pathlib import Path
from tools.visual28_cross_narrative_v1 import JS,integrate_cross_narrative
def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--html',type=Path);p.add_argument('--unit-only',action='store_true');a=p.parse_args()
    if not a.unit_only and a.html is None:p.error('--html or --unit-only is required')
    out=None
    if not a.unit_only:
        base=a.html.read_bytes();out=integrate_cross_narrative(base)
        for pat in [rb'<style[^>]*>.*?</style>',rb'<script[^>]*id="snapshot"[^>]*>.*?</script>',rb'data:image/[^\s"\']+']:
            assert re.findall(pat,base,re.S)==re.findall(pat,out,re.S)
        assert out.count(b'function fxqCrossOverviewV1')==1
        try:integrate_cross_narrative(out)
        except ValueError:pass
        else:raise AssertionError('duplicate insertion accepted')
    test=r"""
const assert=require('node:assert/strict'),signed=(x,n)=>(x>=0?'+':'')+x.toFixed(n),day=x=>x,ratesDateAge=(a,b)=>(Date.parse(b)-Date.parse(a))/86400000;
const dates=Array.from({length:11},(_,i)=>'2026-12-'+('0'+(i+5)).slice(-2)),mk=(s,d)=>({date:dates.at(-1),max_source_age_days:5,history:dates.map((x,i)=>[x,s+d*i])});
const D={cross:{SP500:mk(100,-1),VIX:mk(20,.5),HY_OAS:mk(3,.1)},rates:{USD:{}}};
const crossFreshness=()=>({}),crossLaterEvidence=()=>({text:'',stress:false});
assert.equal(fxqCrossRegimeV1(-1,2,3),'stress');assert.equal(fxqCrossRegimeV1(1,-2,-3),'relief');assert.equal(fxqCrossRegimeV1(1,2,-3),'mixed');assert.equal(fxqCrossRegimeV1(null,2,3),'missing');
let q=fxqCrossOverviewV1('2026-12-16');
assert.match(q.title,/Pressione/);assert.match(q.body,/ultima seduta comune mostra maggiore pressione/);assert.match(q.body,/Non prova/);assert.doesNotMatch(q.title,/rimbalzo/);assert.match(q.pace,/precedenti/);assert.match(q.pace,/date o benchmark non allineati/);
assert.match(fxqCrossOverviewV1('2027-01-02').title,/sospeso/);
D.cross.SP500=mk(100,1);D.cross.VIX=mk(20,-.5);D.cross.HY_OAS=mk(3,-.1);assert.match(fxqCrossOverviewV1('2026-12-16').title,/Riduzione/);
D.cross.VIX.history.push(D.cross.VIX.history.at(-1));assert.equal(fxqCrossWindowV1(['SP500','VIX'],'2026-12-16'),null);
console.log('13 CROSS-ASSET NARRATIVE ASSERTIONS PASSED');
"""
    subprocess.run(['node','-e',JS.split('const fxqPriorCaEquityV1=')[0]+test],check=True)
    if a.unit_only:return
    with tempfile.TemporaryDirectory() as d:
        for i,x in enumerate(re.findall(rb'<script(?:\s[^>]*)?>(.*?)</script>',out,re.S)):
            if not x.strip() or x.lstrip().startswith(b'{'):continue
            f=Path(d)/f'{i}.js';f.write_bytes(x);subprocess.run(['node','--check',str(f)],check=True)
    print('CSS, snapshot, inline image references and script syntax preserved')
if __name__=='__main__':main()
