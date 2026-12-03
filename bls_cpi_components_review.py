"""P0.11x: BLS core goods/services monthly growth from exact SA indexes."""
import json,re,time,math
from pathlib import Path
from collections import Counter
from urllib.parse import urlencode
from live_reconcile import load,check,digest,BASELINE,TODAY
from engine_primary_review import fetch,local,comparison
from seco_esri_value_replay import growth,shift
from urllib.request import Request,urlopen
from urllib.parse import urlparse
from decimal import Decimal,ROUND_HALF_UP
SPECS={51:('CUSR0000SACL1E','BLS_CPI_COMMODITIES_LESS_FOOD_ENERGY_MOM_SA'),52:('CUSR0000SASLE','BLS_CPI_SERVICES_LESS_ENERGY_MOM_SA')}
def main():
    d,a=load();out=[];blocked=False
    for i,(sid,prior) in SPECS.items():
        x=d['macro']['USD'][i]
        check(('USD',x['label']) not in a and x['source_series_id']==prior and x['frequency']=='monthly','identity')
        row=dict(currency='USD',index=i,id=sid,label=x['label'],local_unit=x['unit'],automatic_publication=False,release_and_revision_review_required=True)
        if blocked:out.append({**row,'status':'SKIPPED_RATE_LIMIT_OR_DENIAL'});continue
        try:
            u='https://api.bls.gov/publicAPI/v2/timeseries/data/'
            start=int(min(x['dates'])[:4])-1;check(TODAY.year-start<10,'public API year range')
            payload=json.dumps({'seriesid':[sid],'startyear':str(start),'endyear':str(TODAY.year)}).encode()
            req=Request(u,data=payload,headers={'Content-Type':'application/json','Accept':'application/json'},method='POST')
            with urlopen(req,timeout=40) as f:
                end=f.geturl();p=urlparse(end);check(p.scheme=='https' and p.hostname=='api.bls.gov','unexpected redirect')
                raw=f.read(4_000_001);check(0<len(raw)<=4_000_000,'payload size')
            p=json.loads(raw);check(p['status']=='REQUEST_SUCCEEDED','BLS API error: '+str(p.get('message')))
            series=p['Results']['series'];check(len(series)==1 and series[0]['seriesID']==sid,'BLS identity mismatch')
            b={};flags={};seen=set();missing=[]
            for r in series[0]['data']:
                if r['period']=='M13':continue
                check(re.fullmatch(r'M(0[1-9]|1[0-2])',r['period']) and re.fullmatch(r'\d{4}',r['year']),'period identity')
                k=r['year']+'-'+r['period'][1:];check(k not in seen and k<=TODAY.strftime('%Y-%m'),'duplicate or future month');seen.add(k)
                f=[v for v in r.get('footnotes',[]) if v]
                if f:flags[k]=f
                if r['value'] in ('-','','.','..'):missing.append(k);continue
                n=Decimal(r['value']);check(n.is_finite() and n>0,'nonpositive index');b[k]=n
            old,_=local(x);v={k:float((100*(n/b[shift(k,-1)]-1)).quantize(Decimal('0.1'),rounding=ROUND_HALF_UP)) for k,n in b.items() if shift(k,-1) in b}
            derived_flags={k:{'current':flags.get(k),'prior':flags.get(shift(k,-1))} for k in v if k in flags or shift(k,-1) in flags}
            row.update(comparison(old,v,derived_flags,True));row.update(source_sha256=digest(raw),acquisition_url=end,full_local_coverage=set(old)<=set(v),derived_from_sa_index=True,rounding_decimals=1,missing_source_months=missing,mixed_vintage_baseline=True)
        except Exception as e:
            row.update(status='QUARANTINED',error=str(e),http_status=getattr(e,'code',None))
            if getattr(e,'code',None) in (403,429):blocked=True
        out.append(row)
        if not blocked:time.sleep(2)
    check(len(out)==2 and digest(Path('baseline.html').read_bytes())==BASELINE,'baseline changed')
    report=dict(summary=dict(Counter(r['status'] for r in out)),observations_compared=sum(r.get('overlap',0) for r in out),rows=out,baseline_sha256=BASELINE,deployment=False)
    Path('bls-p011x-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
    print(json.dumps([{k:r.get(k) for k in ('index','id','status','error','overlap','numeric_concordance')} for r in out]))
if __name__=='__main__':main()
