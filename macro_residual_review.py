"""P0.11u: residual FRED/Eurostat series and MLIT pinned archive schema review."""
import json,re,io,zipfile,sys,time,math,datetime as dt
from pathlib import Path
from collections import Counter,defaultdict
from urllib.parse import urlparse,urlencode,parse_qs
from engine_primary_review import fetch,parse_fred,parse_eurostat,local,comparison
from live_reconcile import load,check,digest,BASELINE,TODAY
from seco_esri_value_replay import shift
# FRED publisher metadata independently checked on 2026-12-03. No substitution
# across fixed/changing euro-area composition or adjustment conventions.
FRED={('EUR',3):('CP0000EZCCM086NEST','monthly','yoy_index','Index 2025=100 NSA, changing euro-area composition'),('EUR',35):('CLV10MNACB1GQSCAEA20Q','quarterly','qoq_index','EA20 fixed, millions of chained 2010 EUR SA'),('EUR',36):('CLV10MNACB1GQSCAEA20Q','quarterly','identity','EA20 fixed, millions of chained 2010 EUR SA'),('JPY',3):('CPALTT01JPM659N','monthly','identity','OECD YoY NSA; publisher page ends in June 2021, current route not certified'),('JPY',4):('LRUNTTTTJPM156S','monthly','identity','OECD unemployment age 15+, percent SA'),('JPY',15):('NBJPBIS','monthly','identity','BIS broad nominal effective exchange rate, index 2020=100 NSA'),('CAD',6):('LRUNTTTTCAM156S','monthly','identity','OECD unemployment age 15+, percent SA')}
MLIT={25:('002048197.xlsx','全国','B','33b85a7a0abe91dc2076c60e398876f89c69727b425cdf2687ad08e064f6c11a'),67:('001473668.xlsx','全国Japan季節調整','B','c9e579bcb91ad4ff328f3212923defc0741ee4b820281e11e23b5e99e3e8d7c1'),68:('001473668.xlsx','全国Japan原系列','C','c9e579bcb91ad4ff328f3212923defc0741ee4b820281e11e23b5e99e3e8d7c1')}
def transform(b,mode):
    if mode=='identity':return b
    out={}
    for k,v in b.items():
        if mode=='yoy_index':prev=shift(k,-12)
        else:
            y,q=map(int,k.split('-Q'));prev=f'{y-1}-Q4' if q==1 else f'{y}-Q{q-1}'
        if prev not in b:continue
        check(b[prev]>0 and v>0,'nonpositive level')
        out[k]=round(100*(v/b[prev]-1),1)
    return out
def fred(d,aliases):
    groups=defaultdict(list);out=[]
    for (c,i),(sid,f,mode,definition) in FRED.items():
        x=d['macro'][c][i];u=x['source_url']
        check((c,x['label']) not in aliases and x['frequency']==f and u in ('https://fred.stlouisfed.org/data/'+sid,'https://fred.stlouisfed.org/series/'+sid),'local route mismatch')
        check(not x.get('source_series_id') or x['source_series_id']==sid,'ID mismatch')
        if mode=='qoq_index':check(x['external_sync_route']['series_code']==sid and x['external_sync_route']['transform']=='100*(level_t/level_t_minus_1-1), round to 1 decimal','GDP transform mismatch')
        r=dict(currency=c,index=i,id=sid,label=x['label'],frequency=f,transform=mode,native_definition=definition,local_count=len(x['dates']),automatic_publication=False,release_and_redistribution_verification_required=True)
        if (c,i)==('JPY',3):out.append({**r,'status':'STALE_SOURCE_REVIEW','source_latest_documented':'2021-06'});continue
        groups[sid].append((r,x))
    blocked=False
    for sid,g in groups.items():
        if blocked:
            out.extend({**r,'status':'SKIPPED_RATE_LIMIT_OR_DENIAL'} for r,x in g);continue
        try:
            u='https://fred.stlouisfed.org/graph/fredgraph.csv?'+urlencode({'id':sid})
            try:raw,end=fetch(u,'fred.stlouisfed.org')
            except TimeoutError:
                first=min(x['dates'][0][:7] for r,x in g)
                u+='&'+urlencode({'cosd':shift(first,-12)+'-01'})
                raw,end=fetch(u,'fred.stlouisfed.org')
            b,flags,meta=parse_fred(raw,sid,g[0][0]['frequency'],False)
            sha=digest(raw)
        except Exception as e:
            out.extend({**r,'status':'QUARANTINED','error':str(e),'http_status':getattr(e,'code',None)} for r,x in g)
            if getattr(e,'code',None) in (403,429):blocked=True
            continue
        for r,x in g:
            row={**r,'source_sha256':sha,'acquisition_url':end}
            try:
                a,_=local(x)
                row.update(comparison(a,transform(b,r['transform']),flags,True))
                if r['transform']=='yoy_index':
                    row['numeric_status']=row['status']
                    row.update(status='GEOGRAPHY_AND_TRANSFORM_REVIEW',proposed=[])
            except Exception as e:row.update(status='QUARANTINED',error=str(e))
            out.append(row)
        time.sleep(2)
    return out,[]
def eurostat(d,aliases):
    x=d['macro']['EUR'][5];p=x['current_vintage_provenance'];r=dict(currency='EUR',index=5,label=x['label'],id='une_rt_m EA21 SA TOTAL T PC_ACT',automatic_publication=False)
    check(('EUR',x['label']) not in aliases and x['source_series_id']==r['id'] and x['unit']=='%' and x['frequency']=='monthly','Eurostat identity')
    filters={'freq':'M','s_adj':'SA','age':'TOTAL','unit':'PC_ACT','sex':'T','geo':'EA21'}
    check(p['definition']['filters']==filters and p['definition']['dataset']=='une_rt_m','Eurostat dimension mismatch')
    try:
        a,_=local(x);u='https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/une_rt_m?'+urlencode(dict(lang='EN',**filters,sinceTimePeriod=min(a)))
        raw,end=fetch(u,'ec.europa.eu');b,flags,meta=parse_eurostat(raw,u,'monthly',False)
        r.update(comparison(a,b,flags,True));r.update(source_sha256=digest(raw),source_metadata=meta,acquisition_url=end)
    except Exception as e:r.update(status='QUARANTINED',error=str(e))
    return [r],[]
def mlit(d,aliases):
    from openpyxl import load_workbook
    groups=defaultdict(list);out=[];archives=[]
    for i,(name,sheet,col,sha) in MLIT.items():
        x=d['macro']['JPY'][i];p=x['current_vintage_provenance'];u=x['source_url']
        check(('JPY',x['label']) not in aliases and x['frequency']=='monthly' and p['sheet']==sheet and p['column']==col and p['source_file']==name and p['sha256']==sha and p['source_url']==u=='https://www.mlit.go.jp/totikensangyo/content/'+name,'archive identity')
        groups[u].append(dict(currency='JPY',index=i,id=x['source_series_id'],label=x['label'],sheet=sheet,column=col,prior_sha256=sha,local_count=len(x['dates']),automatic_publication=False))
    blocked=False
    for u,g in groups.items():
        if blocked:
            out.extend({**r,'status':'SKIPPED_RATE_LIMIT_OR_DENIAL'} for r in g);continue
        try:
            raw,end=fetch(u,'www.mlit.go.jp');sha=digest(raw)
            with zipfile.ZipFile(io.BytesIO(raw)) as z:check(sum(i.file_size for i in z.infolist())<=120_000_000,'archive expansion limit')
            w=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
            try:
                previews=[]
                for r in g:
                    s=w[r['sheet']];check(s.max_row*s.max_column<=5_000_000,'sheet dimension limit')
                    previews.append(dict(sheet=s.title,shape=[s.max_row,s.max_column],preview=[[str(v)[:180] if v is not None else None for v in row[:12]] for row in s.iter_rows(min_row=1,max_row=20,values_only=True)]))
                    row={**r,'source_sha256':sha,'acquisition_url':end,'automatic_publication':False}
                    try:
                        check(sha==r['prior_sha256'],'changed archive needs fresh metadata review')
                        rows=list(s.values);i=r['index'];x=d['macro']['JPY'][i]
                        if i==25:
                            check(rows[4][1]=='Gross' and rows[7][1]=='Number of housing transaction Index (average of 2010=100, seasonal adjusted)','transaction definition')
                            check(x['unit']=='Index 2010=100, SA','local unit');start,col,precision=8,1,1
                        else:
                            check(rows[1][11]=='Nation Wide(Japan)' and rows[5][1]=='Residential Property' and rows[8][1]=='Property Price Index (average of 2010=100)','price definition')
                            if i==67:
                                check(rows[8][2]=='change compared to earlier month (%)' and x['unit']=='Index 2010=100, SA','SA index definition');start,col,precision=9,1,4
                            else:
                                check(rows[8][2]=='change compared to year-earlier month (%)' and x['unit']=='% YoY, NSA','NSA annual change definition');start,col,precision=9,2,2
                        b={};seen=set()
                        for v in rows[start:]:
                            t=v[0]
                            if isinstance(t,(dt.date,dt.datetime)):
                                check(t.day==1,'nonmonthly observation');k=t.strftime('%Y-%m')
                            elif re.fullmatch(r'\d{6}',str(t)):
                                k=str(t)[:4]+'-'+str(t)[4:]
                            else:continue
                            check(k not in seen,'duplicate observation');seen.add(k)
                            if v[col] in (None,'','-','..','…'):continue
                            n=float(v[col]);check(math.isfinite(n),'nonfinite observation')
                            check(dt.date.fromisoformat(k+'-01')<=TODAY,'future observation')
                            b[k]=round(n,precision)
                        a,_=local(x);check(set(a)<=set(b),'incomplete source history')
                        row.update(comparison(a,b,{},True));row['pinned_vintage_only']=True;row['release_verification_required']=True
                    except Exception as e:row.update(status='QUARANTINED',error=str(e))
                    out.append(row)
                archives.append(dict(url=u,sheets=previews))
            finally:w.close()
        except Exception as e:
            out.extend({**r,'status':'QUARANTINED','error':str(e)} for r in g if not any(z['index']==r['index'] for z in out))
            if getattr(e,'code',None) in (403,429):blocked=True
    return out,archives
def main():
    name=sys.argv[1];check(name in ('fred','eurostat','mlit'),'unknown provider');d,a=load()
    check(transform({'2020-01':100,'2021-01':105},'yoy_index')=={'2021-01':5.0},'YoY selftest')
    check(transform({'2019-Q4':100,'2020-Q1':101},'qoq_index')=={'2020-Q1':1.0},'QoQ selftest')
    print('Transform tests: 2/2 PASS',flush=True)
    rows,archives={'fred':fred,'eurostat':eurostat,'mlit':mlit}[name](d,a)
    check(len(rows)=={'fred':7,'eurostat':1,'mlit':3}[name] and len({(r['currency'],r['index']) for r in rows})==len(rows) and digest(Path('baseline.html').read_bytes())==BASELINE,'result count or baseline changed')
    report=dict(summary=dict(Counter(r['status'] for r in rows)),observations_compared=sum(r.get('overlap',0) for r in rows),baseline_sha256=BASELINE,rows=rows,archives=archives,deployment=False)
    Path(name+'-p011u-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k not in ('rows','archives')},indent=2))
    print(json.dumps([{k:r.get(k) for k in ('index','currency','id','status','error','overlap','numeric_status')} for r in rows],ensure_ascii=False))
if __name__=='__main__':main()
