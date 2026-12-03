"""P0.11z: exact residual CPI, ESRI L4 and Eurostat construction proxy; read-only."""
import csv,io,json,re,math,sys,zipfile,datetime as dt
from pathlib import Path
from collections import Counter
from urllib.parse import urlencode
from live_reconcile import load,history,period,compare,check,digest,BASELINE
from engine_primary_review import fetch,local,comparison,parse_eurostat
def cpi(d,a):
    out=[];blocked=False
    for i,code,title in ((44,'0178','All items, less fresh food and energy'),(45,'0220','Services')):
        x=d['macro']['JPY'][i];p=x['history_extension_20261202_v400'];u=p['source_url']
        check(('JPY',x['label']) not in a and p['definition'].startswith(code+',') and x['unit']=='% YoY' and x['frequency']=='monthly','CPI definition')
        r=dict(currency='JPY',index=i,label=x['label'],id=code,source_url=u,automatic_publication=False)
        if blocked:out.append({**r,'status':'SKIPPED_RATE_LIMIT_OR_DENIAL'});continue
        try:
            raw,end=fetch(u,'www.e-stat.go.jp');sha=digest(raw);check(sha==p['sha256'],'archive changed')
            rows=list(csv.reader(io.StringIO(raw.decode('cp932'))))
            check(rows[1][0]=='Group/Item' and rows[2][0]=='類・品目符号(Group/Item code)' and rows[2].count(code)==1,'header mismatch')
            j=rows[2].index(code);check(rows[1][j]==title,'title mismatch: '+repr(rows[1][j]))
            b={};seen=set()
            for v in rows[6:]:
                if not re.fullmatch(r'\d{6}',v[0]):continue
                k=period(v[0][:4]+'-'+v[0][4:],'monthly');check(k not in seen,'duplicate month');seen.add(k)
                if v[j] in ('','-','...','…'):continue
                n=float(v[j]);check(math.isfinite(n),'nonfinite observation');b[k]=n
            old=history(x);check(set(old)<=set(b),'incomplete history');r.update(compare(x,b));r.update(source_sha256=sha,full_local_coverage=True,pinned_vintage_only=True,release_verification_required=True)
        except Exception as e:
            r.update(status='QUARANTINED',error=str(e),http_status=getattr(e,'code',None))
            if getattr(e,'code',None) in (403,429):blocked=True
        out.append(r)
    return out
def esri(d,a):
    from openpyxl import load_workbook
    i=41;x=d['macro']['JPY'][i];p=x['current_vintage_provenance'];u=p['source_url']
    check(('JPY',x['label']) not in a and x['source_series_id']==p['source_series_id']=='ESRI_CI_L4_REAL_MACHINERY_MFG' and x['unit']=='Milioni di JPY' and p['definition']=='Leading Indicators L4, Machinery Orders at Constant Prices (Manufacturing), million yen, column G','ESRI identity')
    r=dict(currency='JPY',index=i,id=x['source_series_id'],label=x['label'],automatic_publication=False)
    try:
        raw,end=fetch(u,'www.esri.cao.go.jp');sha=digest(raw);check(sha==p['sha256'],'archive changed')
        with zipfile.ZipFile(io.BytesIO(raw)) as z:check(sum(v.file_size for v in z.infolist())<=120_000_000,'archive expansion')
        w=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
        try:
            r.update(status='ARCHIVE_HASH_MATCH_SCHEMA_REVIEW',source_sha256=sha,acquisition_url=end,local_count=len(x['dates']),schema=[dict(sheet=s.title,shape=[s.max_row,s.max_column],preview=[[str(v)[:200] if v is not None else None for v in row[:12]] for row in s.iter_rows(min_row=1,max_row=15,values_only=True)]) for s in w])
        finally:w.close()
    except Exception as e:r.update(status='QUARANTINED',error=str(e))
    return [r]
def eurostat(d,a):
    x=d['macro']['EUR'][30];p=x['external_sync_route'];sid='M.PRD.F41.CA.PCH_SM.EA21';check(('EUR',x['label']) not in a and p['extension_audit']['source_key']==sid and x['unit']=='Percent YoY','proxy identity')
    r=dict(currency='EUR',index=30,id='sts_copr_m/'+sid,label=x['label'],proxy=True,automatic_publication=False)
    try:
        old,_=local(x)
        filters={'freq':'M','indic_bt':'PRD','nace_r2':'F41','s_adj':'CA','unit':'PCH_SM','geo':'EA21'}
        u='https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/sts_copr_m?'+urlencode({'lang':'EN',**filters,'sinceTimePeriod':min(old)})
        raw,end=fetch(u,'ec.europa.eu');b,flags,meta=parse_eurostat(raw,u,'monthly',False)
        r.update(comparison(old,b,flags,True));r.update(source_sha256=digest(raw),source_metadata=meta,acquisition_url=end,context_only=True,proxy_definition='Construction of buildings includes nonresidential buildings; not housing-only')
    except Exception as e:r.update(status='QUARANTINED',error=str(e))
    return [r]
def main():
    name=sys.argv[1];check(name in ('cpi','esri','eurostat'),'invalid group')
    d,a=load();rows={'cpi':cpi,'esri':esri,'eurostat':eurostat}[name](d,a)
    check(len(rows)==(2 if name=='cpi' else 1) and digest(Path('baseline.html').read_bytes())==BASELINE,'result count/baseline')
    report=dict(summary=dict(Counter(r['status'] for r in rows)),observations_compared=sum(r.get('overlap',0) for r in rows),rows=rows,baseline_sha256=BASELINE,deployment=False)
    Path(name+'-p011z-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
    print(json.dumps([{k:r.get(k) for k in ('index','id','status','error','overlap','numeric_concordance')} for r in rows],ensure_ascii=False))
if __name__=='__main__':main()
