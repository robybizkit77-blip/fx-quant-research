import re, subprocess,tempfile
from pathlib import Path
from tools.visual28_cot_narrative_v1 import JS,integrate_cot_narrative
def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--html',type=Path,required=True);a=p.parse_args()
    base=a.html.read_bytes();out=integrate_cot_narrative(base)
    for pat in [rb'<style[^>]*>.*?</style>',rb'<script[^>]*id="snapshot"[^>]*>.*?</script>',rb'data:image/[^\s"\']+',rb'const cotArchive=.*?;\n',rb'const cotPrior=.*?;\n']:
        assert re.findall(pat,base,re.S)==re.findall(pat,out,re.S)
    assert out.count(b'function fxqCotReadV1')==1
    try:integrate_cot_narrative(out)
    except ValueError:pass
    else:raise AssertionError('duplicate insertion accepted')
    test=r"""
const assert=require('node:assert/strict'),signed=(x,n)=>(x>=0?'+':'')+x.toFixed(n),num=(x,n)=>x.toFixed(n),day=x=>x;
const ds=Array.from({length:9},(_,i)=>new Date(Date.UTC(2026,9,13+i*7)).toISOString().slice(0,10)),h={dates:ds,net:[-200,-190,-180,-170,-160,-150,-140,-130,-100],long:Array(9).fill(100),short:Array(9).fill(200)};
const r={m:{net:-100,weekly:30,p:90,z:-.5,band:'long',date:ds.at(-1)},long:-10,short:-40,fx:-1,aligned:[[ds.at(-5),-160,1],[ds.at(-1),-100,.95]]};
let q=fxqCotReadV1('AUD',r,h,'AUDUSD');
assert.match(q.parts[0],/net short/);assert.match(q.parts[0],/Fascia storica alta/);assert.match(q.parts[1],/Si riducono entrambe/);assert.match(q.parts[1],/ricoperture aggregate/);assert.match(q.parts[2],/4\/4/);assert.match(q.parts[2],/più ampia/);assert.match(q.parts[3],/divergono/);assert.match(q.watch,/crescita dei long/);
q=fxqCotReadV1('USD',r,h,'EURUSD',[{date:ds.at(-2),value:100},{date:ds.at(-1),value:101}]);assert.match(q.parts[3],/indice/);assert.match(q.parts[3],/proxy informativo/);
q=fxqCotReadV1('AUD',{...r,short:2},h,'AUDUSD');assert.match(q.title,/non riconciliato/);
q=fxqCotReadV1('AUD',{...r,long:-50,short:-20,m:{...r.m,weekly:-30}},h,'AUDUSD');assert.match(q.parts[1],/liquidazioni aggregate/);
q=fxqCotReadV1('AUD',r,{...h,dates:ds.map((x,i)=>i===7?'2026-11-15':x)},'AUDUSD');assert.match(q.parts[2],/ritmo non valutabile/);
console.log('13 COT NARRATIVE ASSERTIONS PASSED');
"""
    subprocess.run(['node','-e',JS+test],check=True)
    with tempfile.TemporaryDirectory() as d:
        for i,x in enumerate(re.findall(rb'<script(?:\s[^>]*)?>(.*?)</script>',out,re.S)):
            if not x.strip() or x.lstrip().startswith(b'{'):continue
            f=Path(d)/f'{i}.js';f.write_bytes(x);subprocess.run(['node','--check',str(f)],check=True)
    print('CSS, snapshot, inline image references and COT archive preserved')
if __name__=='__main__':main()
