"""P0.11p: official survey and leading-indicator archive probes, no publishing."""
import json,re,io,zipfile,csv,sys
from collections import Counter,defaultdict
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urlparse
from live_reconcile import load,check,digest,BASELINE,history,period,compare
import math
from seco_esri_value_replay import growth
GROUPS={'nyfed':('USD',[53,54,55]),'boj_survey':('JPY',[46,74,75,76]),'esri_leading':('JPY',[38,39,42])}
HOSTS={'nyfed':'www.newyorkfed.org','boj_survey':'www.boj.or.jp','esri_leading':'www.esri.cao.go.jp'}

def cell(v):
    if v in (None,'','-','***','..','…'):return None
    n=float(v);check(math.isfinite(n),'nonfinite observation');return n
def put(b,seen,k,v):
    check(k not in seen,'duplicate observation');seen.add(k)
    if v is not None:b[k]=v
def replay(raw,u,name,r,x):
    i=r['index'];b={};seen=set()
    if name=='boj_survey':
        for enc in ('utf-8-sig','cp932'):
            try:t=raw.decode(enc);break
            except UnicodeDecodeError:pass
        else:raise ValueError('unsupported encoding')
        rows=list(csv.reader(io.StringIO(t)))
        cols={46:(21,22),74:(28,),75:(49,),76:(30,31)}[i]
        titles={46:(21,'Outlook for Price Levels One Year from Now'),74:(27,'Outlook for Price Levels One Year from Now (Specific Figures)'),75:(48,'Outlook for Price Levels over the Next Five Years (Specific Figures)'),76:(30,'Outlook for Price Levels over the Next Five Years')}[i]
        check(rows[1][titles[0]]==titles[1] and rows[4][1]=='Survey Date','survey definition mismatch')
        check(tuple(rows[5][c] for c in cols)==(('Will go up significantly','Will go up slightly') if len(cols)==2 else ('Median (Note 2)',)),'survey column mismatch')
        for v in rows[6:]:
            if not v or not any(z.strip() for z in v):continue
            m=re.fullmatch(r'(\d{4})年(3|6|9|12)月',v[0].strip())
            if not m:
                check(not re.match(r'\d{4}年',v[0].strip()),'unexpected survey date');continue
            k=period(f'{m[1]}-{int(m[2]):02}','quarterly')
            vals=[cell(v[c]) for c in cols]
            put(b,seen,k,round(sum(vals),1) if all(z is not None for z in vals) else None)
    else:
        from openpyxl import load_workbook
        w=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
        try:
            if name=='nyfed':
                rows=list(w['Inflation expectations'].values);h=x['current_vintage_provenance']['column'];check(rows[3].count(h)==1,'NY Fed exact column');c=rows[3].index(h)
                for v in rows[4:]:
                    if v[0] is None:continue
                    t=str(v[0]);check(re.fullmatch(r'\d{6}',t),'NY Fed period')
                    k=period(t[:4]+'-'+t[4:],'monthly');n=cell(v[c]);put(b,seen,k,round(n,1) if n is not None else None)
            elif i in (38,39):
                rows=list(w['季調・月次'].values);c=3 if i==38 else 9
                check(rows[2][3]=='Machinery Orders by Sectors, Sales and Remainders(Seasonally adjusted, Monthly)' and rows[2][15]=='(mil.Yen)' and rows[2][22]=='(mil.Yen)','orders table identity')
                check(rows[6][3]=='Total' and rows[7][9]=='(Exc. Volatile' and rows[8][9]=='orders*)','orders column identity')
                for v in rows[9:]:
                    if not isinstance(v[1],(int,float)) or not isinstance(v[2],(int,float)):continue
                    y,m=int(v[1]),int(v[2]);check(y==v[1] and m==v[2] and 1<=m<=12,'invalid month')
                    k=period(f'{y:04}-{m:02}','monthly');put(b,seen,k,cell(v[c]))
                b=growth(b,1,1)
            else:
                sheets=[s for s in w if s.title.strip()=='季節調整値(seasonally adjusted)'];check(len(sheets)==1,'confidence worksheet identity')
                rows=list(sheets[0].values);check(rows[2][0]=='Table 2    Consumer Confidence Index (Households of two or more persons, seasonally adjusted series)' and rows[5][4]=='Consumer Confidence Index','confidence definition')
                for v in rows[6:]:
                    t=str(v[0]);m=re.fullmatch(r'(\d{4})00(0[1-9]|1[0-2])(0[1-9]|1[0-2])',t)
                    if not m:
                        check(not re.fullmatch(r'\d{10}',t),'unknown confidence date convention');continue
                    check(m[2]==m[3],'nonmonthly confidence period')
                    k=period(m[1]+'-'+m[2],'monthly');put(b,seen,k,cell(v[4]))
        finally:w.close()
    a=history(x);check(set(a)<=set(b),'incomplete source history')
    result=compare(x,b);result['full_local_coverage']=True;result['release_and_license_review_required']=True
    if result['status']=='REVISION_REVIEW':
        result['revision_candidate']={'source_history':[[k,b[k]] for k in sorted(b)],'prior_history_sha256':digest(json.dumps(sorted(a.items()),separators=(',',':')).encode()),'approved':False}
    return result

def main():
    name=sys.argv[1];check(name in GROUPS,'unknown source');c,indices=GROUPS[name]
    d,a=load();groups=defaultdict(list);out=[];archives=[]
    for i in indices:
        x=d['macro'][c][i];p=x['current_vintage_provenance'];r=x['external_sync_route'];sid=x['source_series_id'];u=x['source_url']
        check((c,x['label']) not in a and not x.get('proxy') and r['source_series_id']==sid and r['source_url']==u,'identity mismatch')
        check(urlparse(u).scheme=='https' and urlparse(u).hostname==HOSTS[name],'source route mismatch')
        sha=p.get('file_sha256') or p.get('sha256') or p.get('source_file_sha256')
        check(re.fullmatch('[a-f0-9]{64}',sha or ''),'missing prior digest')
        if name=='nyfed':
            check(x['frequency']=='monthly' and x['unit']=='% a/a' and p['worksheet']=='Inflation expectations','SCE metadata mismatch')
            check(p['column']=='Median '+{53:'one',54:'three',55:'five'}[i]+'-year ahead expected inflation rate','SCE column mismatch')
        elif name=='boj_survey':
            check(x['frequency']=='quarterly' and p['source_file']=='survey04.csv' and u.endswith('/survey04.csv'),'survey metadata mismatch')
        else:
            check(x['frequency']=='monthly' and (u.endswith('/2609chouki-1.xlsx') or u.endswith('/shouhi2.xlsx')),'ESRI route mismatch')
        groups[u].append(dict(currency=c,index=i,id=sid,label=x['label'],local_count=len(x['dates']),prior_sha256=sha,automatic_publication=False,stored_column=p.get('column'),stored_definition=p.get('definition') or p.get('method')))
    blocked=False
    for u,g in groups.items():
        if blocked:
            out.extend({**r,'status':'SKIPPED_RATE_LIMIT_OR_DENIAL'} for r in g);continue
        try:
            with urlopen(u,timeout=40) as f:
                end=urlparse(f.geturl());check(end.scheme=='https' and end.hostname==HOSTS[name],'unexpected redirect')
                raw=f.read(40_000_001);check(0<len(raw)<=40_000_000,'archive size')
            sha=digest(raw)
            if u.endswith('.xlsx'):
                from openpyxl import load_workbook
                with zipfile.ZipFile(io.BytesIO(raw)) as z:check(sum(i.file_size for i in z.infolist())<=180_000_000,'archive expansion limit')
                w=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
                try:
                    sheets=[dict(name=s.title,shape=[s.max_row,s.max_column],preview=[[str(v)[:220] if v is not None else None for v in row[:55]] for row in s.iter_rows(min_row=1,max_row=15,values_only=True)]) for s in w if name!='nyfed' or s.title=='Inflation expectations']
                    check(sheets,'expected sheet absent')
                finally:w.close()
                schema=dict(format='xlsx',sheets=sheets)
            else:
                for enc in ('utf-8-sig','cp932'):
                    try:t=raw.decode(enc);break
                    except UnicodeDecodeError:pass
                else:raise ValueError('unsupported encoding')
                check(not t.lstrip().lower().startswith(('<html','<!doctype')),'HTML instead of CSV')
                rows=list(csv.reader(io.StringIO(t)));schema=dict(format='csv',encoding=enc,row_count=len(rows),preview=[r[:65] for r in rows[:25]])
            archives.append(dict(url=u,sha256=sha,schema=schema))
            for r in g:
                row={**r,'source_sha256':sha,'archive_hash_matches':sha==r['prior_sha256']}
                try:row.update(replay(raw,u,name,r,d['macro'][c][r['index']]))
                except Exception as e:row.update(status='QUARANTINED',error=str(e) or type(e).__name__)
                out.append(row)
        except Exception as e:
            out.extend({**r,'status':'QUARANTINED','error':str(e),'http_status':getattr(e,'code',None)} for r in g)
            if getattr(e,'code',None) in (403,429):blocked=True
    check(len(out)==len(indices) and digest(Path('baseline.html').read_bytes())==BASELINE,'result count or baseline changed')
    report=dict(summary=dict(Counter(r['status'] for r in out)),observations_compared=sum(r.get('overlap',0) for r in out),local_observations_in_scope=sum(r['local_count'] for r in out),baseline_sha256=BASELINE,rows=out,archives=archives,deployment=False)
    Path(name+'-survey-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k not in ('rows','archives')},indent=2))
    print(json.dumps([{'id':r['id'],'status':r['status'],'error':r.get('error')} for r in out]))
if __name__=='__main__':main()
