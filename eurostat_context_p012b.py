"""P0.12b: five Eurostat residual context histories against exact EA21 keys.
Existing secondary and mixed-vintage definitions remain explicitly distinct."""
import json,re,time
from pathlib import Path
from collections import Counter
from urllib.parse import urlencode
from live_reconcile import load,check,digest,BASELINE
from engine_primary_review import fetch,local,comparison,parse_eurostat
SPECS={
29:(131,'prc_hpi_q',{'freq':'Q','purchase':'TOTAL','unit':'RCH_A','geo':'EA21'}),
37:(72,'namq_10_gdp',{'freq':'Q','unit':'CLV_PCH_PRE','s_adj':'SCA','na_item':'P31_S14_S15','geo':'EA21'}),
38:(113,'lfsi_emp_q',{'freq':'Q','indic_em':'ACT','s_adj':'SA','sex':'T','age':'Y15-64','unit':'PC_POP','geo':'EA21'}),
45:(107,'nasq_10_ki',{'freq':'Q','unit':'PC','s_adj':'SCA','na_item':'SRG_S14_S15','sector':'S14_S15','geo':'EA21'}),
46:(101,'nasq_10_ki',{'freq':'Q','unit':'PC','s_adj':'SCA','na_item':'B6G_R_HAB_GR','sector':'S14_S15','geo':'EA21'})}
def main():
    d,a=load();out=[];blocked=False
    for i,(j,ds,filters) in SPECS.items():
        x=d['macro']['EUR'][i];ref=d['macro']['EUR'][j]
        check(('EUR',x['label']) not in a and x['frequency']==ref['frequency']=='quarterly','baseline identity')
        key=','.join(filters.values());check(ref['source_series_id']==ds+' '+key and ref['external_sync_route']['dimension_key']==key,'reference key mismatch')
        r=dict(currency='EUR',index=i,label=x['label'],id=ds+'/'+key,reference_index=j,automatic_publication=False,geography='EA21 fixed composition',original_vintage_and_geography_review_required=True)
        if blocked:out.append({**r,'status':'SKIPPED_RATE_LIMIT_OR_DENIAL'});continue
        try:
            old,_=local(x);ref_old,_=local(ref)
            r['baseline_reference_comparison']=comparison(old,ref_old,{},False)
            u='https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/'+ds+'?'+urlencode({'lang':'EN',**filters,'sinceTimePeriod':min(old)})
            raw,end=fetch(u,'ec.europa.eu')
            b,flags,meta=parse_eurostat(raw,u,'quarterly',False)
            r.update(comparison(old,b,flags,False));r.update(source_sha256=digest(raw),source_url=end,source_metadata=meta)
            r['rounded_one_decimal_comparison']=comparison({k:round(v,1) for k,v in old.items()},{k:round(v,1) for k,v in b.items()},flags,False)
            r['proposed']=[];r['source_replacement_approved']=False
        except Exception as e:
            r.update(status='QUARANTINED',error=str(e),http_status=getattr(e,'code',None))
            if getattr(e,'code',None) in (403,429):blocked=True
        out.append(r)
        if not blocked:time.sleep(2)
    check(len(out)==5 and digest(Path('baseline.html').read_bytes())==BASELINE,'result count/baseline')
    report=dict(summary=dict(Counter(r['status'] for r in out)),observations_compared=sum(r.get('overlap',0) for r in out),rows=out,baseline_sha256=BASELINE,deployment=False)
    Path('eurostat-p012b-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
    print(json.dumps([{**{k:r.get(k) for k in ('index','id','status','error','overlap','numeric_concordance')},'conflicts':len(r.get('conflicts',[])),'rounded_conflicts':len(r.get('rounded_one_decimal_comparison',{}).get('conflicts',[]))} for r in out],ensure_ascii=False))
if __name__=='__main__':main()
