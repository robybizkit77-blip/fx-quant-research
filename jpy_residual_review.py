"""P0.11s: five additional Japanese official histories, exact identifiers, no publication."""
import json,re,sys,time
from pathlib import Path
from collections import Counter
from urllib.parse import urlencode
from live_reconcile import load,history,compare,check,digest,BASELINE
from additional_archives_review import fetch as archive_fetch
from additional_value_replay import wages
from engine_primary_review import fetch,parse_boj
from seco_esri_value_replay import growth
WAGE={28:'現金給与総額',29:'実質賃金指数（現金給与総額）'}
BOJ={56:('PR01','PRCG20_2200000000%',False),57:('PR01','PRCG20_2600000000%',False),70:('MD11','DLCLAEDBLTPN',True)}
def main():
    name=sys.argv[1];check(name in ('wages','boj'),'unknown provider')
    d,a=load();out=[];blocked=False
    if name=='wages':
        rows=[]
        for i,col in WAGE.items():
            x=d['macro']['JPY'][i];r=x['external_sync_route'];p=r['stored_history_validation']
            check(('JPY',x['label']) not in a and x['unit']=='% YoY' and x['frequency']=='monthly','identity mismatch')
            check(r['source_series_id']=='TL/T/0/'+col and p['table_reference']==col and p['source_file_sha256']=='6b3c6cf3dc54df118b56e67766a3511dbad0cfdc9d3735559d4f6af84ae5e5cd','provenance mismatch')
            u=x['source_url'];check(u==r['source_url']=='https://www.e-stat.go.jp/stat-search/file-download?fileKind=1&statInfId=000032189777','route mismatch')
            rows.append(dict(currency='JPY',index=i,id='MHLW_TL_T_0_'+col,label=x['label'],automatic_publication=False))
        try:
            raw=archive_fetch(u);sha=digest(raw);check(sha==p['source_file_sha256'],'changed archive')
        except Exception as e:out.extend({**r,'status':'QUARANTINED','error':str(e)} for r in rows)
        else:
            for r in rows:
                try:
                    x=d['macro']['JPY'][r['index']];b,_=wages(raw,r,x);check(set(history(x))<=set(b),'incomplete source history')
                    r.update(compare(x,b));r.update(source_sha256=sha,full_local_coverage=True,pinned_vintage_only=True)
                except Exception as e:r.update(status='QUARANTINED',error=str(e))
                out.append(r)
    else:
        for i,(db,code,derived) in BOJ.items():
            x=d['macro']['JPY'][i];p=x['current_vintage_provenance'];r=dict(currency='JPY',index=i,id=db+"'"+code,label=x['label'],automatic_publication=False)
            check(('JPY',x['label']) not in a and x['unit']=='% YoY' and x['frequency']=='monthly' and p['source_series_id']==r['id'],'BoJ identity mismatch')
            if blocked:out.append({**r,'status':'SKIPPED_RATE_LIMIT_OR_DENIAL'});continue
            try:
                u='https://www.stat-search.boj.or.jp/api/v1/getDataCode?'+urlencode({'db':db,'code':code,'format':'json','lang':'en'})
                raw,end=fetch(u,'www.stat-search.boj.or.jp');b,flags,meta=parse_boj(raw,code,'monthly',False)
                r.update(source_sha256=digest(raw),source_metadata=meta,acquisition_url=end)
                if derived:
                    check(meta['UNIT']==p['source_unit'] and meta['NAME_OF_TIME_SERIES']==p['definition'] and p['transform']=='100*(stock_t/stock_t-12-1)','loan definition mismatch')
                    # Preserve full precision; compare independently of historical rounding.
                    # Exact stored six-decimal representation, validated against all 293 conflicts.
                    b=growth(b,12,6)
                else:
                    # Exact code is established; native description/unit must still be reviewed.
                    expected={56:('[Producer Price Index] All commodities (Year-on-year change)','Corporate Goods Price Index (2020 Base)/ Producer Price Index'),57:('[Import Price Index / yen basis] All commodities (Year-on-year change)','Corporate Goods Price Index (2020 Base)/ Import Price Index (yen basis)')}[i]
                    check(meta['UNIT']=='%' and (meta['NAME_OF_TIME_SERIES'],meta['CATEGORY'])==expected,'native definition/unit mismatch')
                check(set(history(x))<=set(b),'incomplete source history')
                r.update(compare(x,b));r['numeric_status']=r['status'];r['full_local_coverage']=True
                r['release_verification_required']=True
            except Exception as e:
                r.update(status='QUARANTINED',error=str(e),http_status=getattr(e,'code',None))
                if getattr(e,'code',None) in (403,429):blocked=True
            out.append(r)
            if not blocked:time.sleep(2)
    check(len(out)==(2 if name=='wages' else 3) and digest(Path('baseline.html').read_bytes())==BASELINE,'result count or baseline changed')
    report=dict(summary=dict(Counter(r['status'] for r in out)),observations_compared=sum(r.get('overlap',0) for r in out),rows=out,baseline_sha256=BASELINE,deployment=False)
    Path(name+'-jpy-residual.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2));print(json.dumps([{k:r.get(k) for k in ('id','status','error','numeric_status')} for r in out],ensure_ascii=False))
if __name__=='__main__':main()
