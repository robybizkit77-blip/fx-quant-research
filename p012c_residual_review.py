"""P0.12c: exact ESRI L11 and three OECD contextual proxies; read-only."""
import json,re,math,sys,time,io,zipfile
from pathlib import Path
from collections import Counter
from urllib.parse import urlencode
from live_reconcile import load,history,period,compare,check,digest,BASELINE
from engine_primary_review import fetch,local,comparison,parse_fred
SPECS={40:('BCOBLV02CHM460S','monthly'),41:('CHEBSEMFT02STSAM','monthly'),44:('CSINFT02CHQ460S','quarterly')}
def fred(d,a):
    out=[];blocked=False
    for i,(sid,f) in SPECS.items():
        x=d['macro']['CHF'][i]
        check(('CHF',x['label']) not in a and x.get('proxy') is True and x.get('context_only') is True and x['source_series_id']==sid and x['frequency']==f and x['unit']=='Saldo %, SA' and x['source_url']=='https://fred.stlouisfed.org/data/'+sid,'identity mismatch')
        r=dict(currency='CHF',index=i,id=sid,label=x['label'],proxy=True,context_only=True,automatic_publication=False,release_and_redistribution_verification_required=True)
        if blocked:out.append({**r,'status':'SKIPPED_RATE_LIMIT_OR_DENIAL'});continue
        try:
            u='https://fred.stlouisfed.org/graph/fredgraph.csv?'+urlencode({'id':sid})
            raw,end=fetch(u,'fred.stlouisfed.org');b,flags,meta=parse_fred(raw,sid,f,False)
            old,_=local(x);r.update(comparison(old,b,flags,True));r.update(source_sha256=digest(raw),acquisition_url=end,source_metadata=meta)
        except Exception as e:
            r.update(status='QUARANTINED',error=str(e),http_status=getattr(e,'code',None))
            if getattr(e,'code',None) in (403,429):blocked=True
        out.append(r)
        if not blocked:time.sleep(2)
    return out
def esri(d,a):
    from openpyxl import load_workbook
    i=43;x=d['macro']['JPY'][i];p=x['history_extension_20261201'];u=p['source_url']
    check(('JPY',x['label']) not in a and x['source_series_id']=='ESRI_CI_L11_SMALL_BUSINESS_SALES' and x['unit']=='Punti di diffusione' and x['frequency']=='monthly' and p['source_definition']=='ESRI Leading Indicators, column P L11, Sales Forecast DI of Small Businesses; official workbook.','identity')
    r=dict(currency='JPY',index=i,id=x['source_series_id'],label=x['label'],automatic_publication=False,context_only=True)
    try:
        raw,end=fetch(u,'www.esri.cao.go.jp');sha=digest(raw);check(sha==p['source_sha256'],'archive changed')
        with zipfile.ZipFile(io.BytesIO(raw)) as z:check(sum(v.file_size for v in z.infolist())<=120_000_000,'archive expansion')
        w=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
        try:
            g=list(w['先行系列 Leading Indicators'].values);j=15
            r['native_column']=[str(v[j]) for v in g[:5]]
            check(g[0][j]=='L11' and g[2][j]=='Sales Forecast DI of Small Businesses' and g[1][j]=='中小企業売上げ見通しDI' and g[3][j] is None and g[4][j] is None and g[2][:3]==('Time (Monthly) Code','Calendar year','Month'),'L11 native metadata: '+repr(r['native_column']))
            b={};seen=set()
            for v in g[5:]:
                code=str(v[0]).strip()
                if not re.fullmatch(r'\d{10}',code):continue
                year,mon=int(v[1]),int(v[2]);check(1<=mon<=12 and code==f'{year:04}00{mon:02}{mon:02}','date identity')
                k=period(f'{year:04}-{mon:02}','monthly');check(k not in seen,'duplicate month');seen.add(k)
                if v[j] in (None,'','-','..','***','…'):continue
                n=float(v[j]);check(math.isfinite(n),'invalid observation');b[k]=n
            old=history(x);check(set(old)<=set(b),'incomplete history')
            r.update(compare(x,b));r['numeric_status']=r['status'];r.update(source_sha256=sha,acquisition_url=end,full_local_coverage=True,pinned_vintage_only=True,release_verification_required=True,native_unit_missing=True);r['status']='METADATA_REVIEW' if r['numeric_status']!='REVISION_REVIEW' else r['numeric_status'];r['proposed']=[]
        finally:w.close()
    except Exception as e:r.update(status='QUARANTINED',error=str(e))
    return [r]
def main():
    name=sys.argv[1];check(name in ('fred','esri'),'group');d,a=load();rows={'fred':fred,'esri':esri}[name](d,a)
    check(len(rows)==(3 if name=='fred' else 1) and digest(Path('baseline.html').read_bytes())==BASELINE,'result count/baseline')
    report=dict(summary=dict(Counter(r['status'] for r in rows)),observations_compared=sum(r.get('overlap',0) for r in rows),rows=rows,baseline_sha256=BASELINE,deployment=False)
    Path(name+'-p012c-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
    print(json.dumps([{**{k:r.get(k) for k in ('index','id','status','error','overlap','numeric_concordance','native_column')},'conflicts':len(r.get('conflicts',[]))} for r in rows],ensure_ascii=False))
if __name__=='__main__':main()
