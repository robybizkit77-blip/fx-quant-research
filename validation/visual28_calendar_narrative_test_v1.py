import argparse,re,subprocess
from pathlib import Path
from tools.visual28_calendar_narrative_v1 import JS,integrate_calendar_narrative
def main():
    p=argparse.ArgumentParser();p.add_argument('--html',type=Path,required=True);a=p.parse_args()
    base=a.html.read_bytes();out=integrate_calendar_narrative(base)
    for pat in [rb'<style[^>]*>.*?</style>',rb'<script[^>]*id="snapshot"[^>]*>.*?</script>',rb'data:image/[^\s"\']+',rb'const calendar(?:Events|Sources|Coverage)=.*?;\n']:
        assert re.findall(pat,base,re.S)==re.findall(pat,out,re.S)
    assert out.count(b'function fxqCalendarDeskV1')==1
    test=r"""
const assert=require('node:assert/strict'),day=x=>x;
const c={start:'2026-12-07',end:'2027-01-05'};
const row=(date,time,cc,e,cat,cs=null,status='Orario pubblicato')=>[date,time,cc,e,'period','source',true,cs,null,null,cat,'',status];
const a=row('2026-12-17','13:00','GBP','BoE','decisione'),b=row('2026-12-17','Da definire','EUR','BCE','decisione'),d=row('2026-12-23','14:30','CAD','PIL','crescita'),e=row('2026-12-23','14:30','USD','PCE','inflazione');
let q=fxqCalendarDeskV1([a,b],[a,b],'2026-12-17',c);
assert.match(q.title,/Catalizzatori/);assert.match(q.body,/GBP · BoE; EUR · BCE/);assert.match(q.body,/Consenso non verificato/);assert.match(q.body,/orari richiedono riconferma/);assert.match(q.watch,/GBP, EUR/);assert.match(q.watch,/10Y/);
q=fxqCalendarDeskV1([a],[a,b],'2026-12-17',c);assert.match(q.watch,/GBP, EUR/);assert.doesNotMatch(q.body,/EUR · BCE/);
q=fxqCalendarDeskV1([d,e],[d,e],'2026-12-23',c);assert.match(q.watch,/contemporanee/);assert.match(q.body,/deflatore core/);
assert.match(fxqCalendarDeskV1([],[],'2027-01-06',c).title,/scaduto/);
assert.match(fxqCalendarDeskV1([],[],'2026-12-06',c).title,/non ancora iniziata/);
assert.match(fxqCalendarDeskV1([],[],'2026-12-17',c).body,/Non equivale/);
assert.match(fxqCalendarDeskV1([row('2026-12-17','13:00','GBP','BoE','decisione','4%')],[],'2026-12-17',c).body,/consenso riportato/);
assert.match(fxqCalendarDriverV1(row('2026-12-17','13:00','EUR','HICP finale','inflazione')),/stima flash/);
console.log('15 CALENDAR NARRATIVE ASSERTIONS PASSED');
"""
    subprocess.run(['node','-e',JS+test],check=True)
    print('CSS, snapshot, inline image references and calendar archive preserved')
if __name__=='__main__':main()
