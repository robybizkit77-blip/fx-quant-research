"""P0.10z: three independent official-source checks. No writes to baseline."""
import sys, csv, io, json, math, re, time, zipfile, datetime as dt
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlencode,urlparse
from urllib.request import urlopen
from urllib.error import HTTPError
from live_reconcile import load,history,period,compare,check,digest,BASELINE,TODAY
BOJ={47:('CO','TK99F0000204HCQ00000'),48:('CO','TK99F0000205HCQ00000'),49:('CO','TK99F0000206HCQ00000'),69:('MD11','DLCLAEDBLTPN'),71:('IR04','DLLR2CIDBST3'),77:('IR04','DLLR2CIDBNL2'),78:('IR04','DLLR2CIDBNL3'),79:('IR04','DLLR2CIDBST2'),80:('MD11','DLCLAEDBLTCO'),81:('MD11','DLCLAEDB3TCO'),82:('MD11','DLCLAEDB2SCO'),83:('MD13','FAAP@01'),84:('MD13','FAAPOBAL1'),85:('MD13','FAAPOBAL1@'),86:('MD13','FAAPOBAL11'),87:('MD13','FAAPOBAL12'),88:('MD13','FAAPRBLDA'),89:('MD13','FAAPMBLDA'),90:('MD13','FAAPOBSB'),91:('MD13','FAAPOBFB')}
RBNZ={18:('CRDS.MALP3.ay','c/c5/hc5.xlsx',None),19:('LVRNC.MAB4.AAA','c/c30/hc30.xlsx',None),21:('MCA.MDB.M1','c/c50/hc50.xlsx',None),22:('CRDS.MALP1.ay','c/c5/hc5.xlsx',None),23:('CRDS.MALP2.ay','c/c5/hc5.xlsx',None),26:('CCS.Q1_AV','c/c60/hc60.xlsx',1),27:('CCS.Q15_AV','c/c60/hc60.xlsx',1),28:('CCS.Q67_AV','c/c60/hc60.xlsx',1),29:('EXRT.DS41.NZB17','b/b1/hb1-daily.xlsx',None),30:('SOE.Q.E215.na','m/m14/hm14.xlsx',2),51:('SOE.Q.E210.na','m/m14/hm14.xlsx',2)}
ECFIN_PAGE='https://economy-finance.ec.europa.eu/economic-forecast-and-surveys/business-and-consumer-surveys/download-business-and-consumer-survey-data/time-series_en'
ECFIN_URL='https://ec.europa.eu/economy_finance/db_indicators/surveys/documents/series/nace2_ecfin_2611/all_surveys_total_sa_nace2.zip'
def fetch(url,hosts,limit=40_000_000):
    with urlopen(url,timeout=45) as r:
        p=urlparse(r.geturl());check(p.scheme=='https' and p.hostname in hosts,'unexpected redirect')
        raw=r.read(limit+1);check(len(raw)<=limit,'download limit');return raw,r.geturl()
def boj(d,aliases):
    groups=defaultdict(list)
    for i,(db,code) in BOJ.items():
        x=d['macro']['JPY'][i];p=x['current_vintage_provenance'];a=x['external_sync_route']
        sid=code if db=='CO' else db+"'"+code
        check(('JPY',x['label']) not in aliases and p['source_series_id']==a['source_series_id']==sid,'BoJ mapping mismatch')
        check(p['source_url']==a['source_url'] and re.fullmatch('[a-f0-9]{64}',p['sha256']),'BoJ provenance mismatch')
        groups[db].append((i,code,x,p))
    out=[];blocked=False
    for db,group in sorted(groups.items()):
        if blocked:
            out.extend(dict(index=i,code=c,label=x['label'],status='SKIPPED_RATE_LIMIT_OR_DENIAL') for i,c,x,p in group);continue
        try:
            raw,url=fetch('https://www.stat-search.boj.or.jp/api/v1/getDataCode?'+urlencode({'db':db,'code':','.join(c for i,c,x,p in group),'format':'json','lang':'en'}),{'www.stat-search.boj.or.jp'})
            q=json.loads(raw);check(q.get('STATUS')==200 and q.get('NEXTPOSITION') is None,'API error or incomplete pagination')
            records=q['RESULTSET'];items={v['SERIES_CODE']:v for v in records};check(len(items)==len(records)==len(group) and set(items)=={c for i,c,x,p in group},'API identity mismatch')
        except Exception as e:
            out.extend(dict(index=i,code=c,label=x['label'],status='QUARANTINED',error=str(e),http_status=getattr(e,'code',None)) for i,c,x,p in group)
            if isinstance(e,HTTPError) and e.code in (403,429):blocked=True
            continue
        for i,c,x,p in group:
            row=dict(index=i,code=c,label=x['label'],source_sha256=digest(raw),url=url)
            try:
                v=items[c];row['metadata']={k:t for k,t in v.items() if k!='VALUES'}
                check(v['UNIT']==p['source_unit'] and v['NAME_OF_TIME_SERIES']==p['definition'],'series metadata mismatch')
                check(v['FREQUENCY']==x['frequency'].upper(),'frequency mismatch')
                upd=dt.datetime.strptime(str(v['LAST_UPDATE']),'%Y%m%d').date();check(upd<=TODAY,'future release')
                vals=v['VALUES'];dates=vals['SURVEY_DATES'];numbers=vals['VALUES'];check(len(dates)==len(numbers)>0,'length mismatch')
                b={};seen=set()
                for t,n in zip(dates,numbers):
                    t=str(t);check(re.fullmatch(r'\d{6}',t),'invalid period');m=int(t[4:])
                    if x['frequency']=='quarterly':check(1<=m<=4,'invalid quarter');m*=3
                    k=period(f'{t[:4]}-{m:02}',x['frequency']);check(k not in seen,'duplicate period');seen.add(k)
                    if n is None:continue
                    check(type(n) in (float,int) and math.isfinite(n),'invalid value')
                    b[k]=n/10 if p.get('transform')=='100 million yen / 10' else n
                a=history(x);check(b and min(b)<=min(a) and max(b)>=max(a),'incomplete source coverage')
                row.update(compare(x,b));row['release_date_verification_required']=True
            except Exception as e:row.update(status='QUARANTINED',error=str(e) or type(e).__name__)
            out.append(row)
        time.sleep(2)
    return out,{}
def nz_period(v,f):
    if isinstance(v,dt.datetime):v=v.date()
    if isinstance(v,str):v=dt.date.fromisoformat(v)
    check(isinstance(v,dt.date) and v<=TODAY,'invalid or future date')
    if f=='daily':return v.isoformat()
    check(f!='quarterly' or v.month in (3,6,9,12),'quarter end required')
    return v.replace(day=1).isoformat()
def nz_parse(raw,code,f):
    from openpyxl import load_workbook
    with zipfile.ZipFile(io.BytesIO(raw)) as z:check(sum(i.file_size for i in z.infolist())<=120_000_000,'decompression limit')
    w=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
    try:
        check('Data' in w.sheetnames,'Data sheet missing');s=w['Data'];check(s.max_row<=100000 and s.max_column<=1000,'sheet dimension limit')
        head=list(s.iter_rows(min_row=1,max_row=min(30,s.max_row),values_only=True))
        hits=[(i,j) for i,r in enumerate(head,1) for j,v in enumerate(r) if v==code]
        check(len(hits)==1,'series code missing or ambiguous');hr,col=hits[0];check(col>0,'date column collision')
        meta=[str(r[col]) for r in head[:hr-1] if len(r)>col and r[col] is not None]
        b={};prev=None;started=False
        for r in s.iter_rows(min_row=hr+1,values_only=True):
            v=r[col];date=r[0]
            if date is None and v is None:continue
            try:k=nz_period(date,f)
            except (TypeError,ValueError):
                check(not started and not isinstance(date,(dt.date,dt.datetime)),'invalid date in observation block');continue
            started=True;check(prev is None or k>prev,'duplicate/unsorted periods');prev=k
            if v in (None,'','..','-'):continue
            check(type(v) in (float,int) and math.isfinite(v),'non-numeric observation');b[k]=v
        check(bool(b),'empty observations');return b,meta
    finally:w.close()
def rbnz(d,aliases):
    groups=defaultdict(list)
    for i,(code,path,precision) in RBNZ.items():
        x=d['macro']['NZD'][i];a=x['external_sync_route']
        check(('NZD',x['label']) not in aliases and x['source_series_id']==a['source_series_id']==code and x['source_url']==a['source_url'],'RBNZ identity mismatch')
        groups[path].append((i,code,x,precision))
    out=[];blocked=False
    for path,g in sorted(groups.items()):
        if blocked:
            out.extend(dict(index=i,code=c,label=x['label'],status='SKIPPED_RATE_LIMIT_OR_DENIAL') for i,c,x,p in g);continue
        try:raw,url=fetch('https://rbnz.govt.nz/-/media/project/sites/rbnz/files/statistics/series/'+path,{'rbnz.govt.nz','www.rbnz.govt.nz'})
        except Exception as e:
            out.extend(dict(index=i,code=c,label=x['label'],status='QUARANTINED',error=str(e),http_status=getattr(e,'code',None)) for i,c,x,p in g)
            if isinstance(e,HTTPError) and e.code in (403,429):blocked=True
            continue
        for i,c,x,p in g:
            row=dict(index=i,code=c,label=x['label'],source_sha256=digest(raw),url=url)
            try:
                f=x['frequency'];b,meta=nz_parse(raw,c,f);row['source_header']=meta
                b={k:round(v,p) if p is not None else v for k,v in b.items()}
                keys=[nz_period(k,f) for k in x['dates']]
                check(keys==sorted(set(keys)) and len(keys)==len(x['values']) and x['last_date']==x['dates'][-1] and x['last_value']==x['values'][-1],'local metadata mismatch')
                a=dict(zip(keys,x['values']));common=sorted(a.keys()&b.keys());check(len(common)>=5,'insufficient overlap')
                check(min(b)<=min(a) and max(b)>=max(a),'incomplete source coverage')
                conflicts=[dict(date=k,local=a[k],source=b[k]) for k in common if abs(a[k]-b[k])>1e-8]
                missing=sorted(a.keys()-b.keys());extra=sorted(k for k in b if k>max(a));backfill=sorted(k for k in b if min(a)<=k<=max(a) and k not in a)
                status='REVISION_REVIEW' if conflicts else 'MISSING_HISTORY_REVIEW' if missing else 'BACKFILL_REVIEW' if backfill else 'APPEND_REVIEW' if extra else 'NO_NEW_DATA'
                row.update(status=status,overlap=len(common),conflicts=conflicts,missing=missing,backfill_count=len(backfill),proposed=[dict(date=k,value=b[k]) for k in extra] if status=='APPEND_REVIEW' else [],metadata_revalidation_required=True,automatic_publication=False)
            except Exception as e:row.update(status='QUARANTINED',error=str(e) or type(e).__name__)
            out.append(row)
        time.sleep(2)
    return out,{}
def ecfin(d,aliases):
    rows=[]
    for i,x in enumerate(d['macro']['EUR']):
        p=x.get('current_vintage_provenance');a=x.get('external_sync_route')
        if not isinstance(p,dict) or not isinstance(a,dict):continue
        k=p.get('dimension_key')
        if not isinstance(k,str) or not re.fullmatch(r'(CONS|INDU|BUIL|RETA|SERV)\.EA\.TOT\.\d+\.(BS|QPS)\.(M|Q)',k):continue
        if x.get('source_url')!=ECFIN_PAGE or ('EUR',x['label']) in aliases:continue
        check(k==a.get('dimension_key')==x['source_series_id'] and p.get('status')=='OFFICIAL_ARCHIVE_IMPORTED','ECFIN identity mismatch')
        rows.append(dict(index=i,key=k,label=x['label'],status='ARCHIVE_SCHEMA_REVIEW'))
    check(len(rows)==35 and len({r['key'] for r in rows})==35,'ECFIN candidate count')
    report={}
    try:
        raw,url=fetch(ECFIN_URL,{'ec.europa.eu'})
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            infos=z.infolist();check(len(infos)<=500 and sum(i.file_size for i in infos)<=150_000_000 and len({i.filename for i in infos})==len(infos),'unsafe archive')
            members=[]
            for i in infos:
                entry=dict(name=i.filename,size=i.file_size)
                if i.filename.lower().endswith(('.csv','.txt','.tsv')) and i.file_size:
                    with z.open(i) as f:entry['preview']=f.read(2400).decode('utf-8-sig',errors='replace')[:2400]
                members.append(entry)
            report=dict(source_sha256=digest(raw),url=url,members=members,schema_certified=False)
    except Exception as e:
        report=dict(error=str(e),http_status=getattr(e,'code',None))
        for r in rows:r.update(status='QUARANTINED',error=str(e))
    return rows,report
def main():
    name=sys.argv[1];check(name in ('boj','rbnz','ecfin'),'unknown provider');d,a=load()
    rows,details={'boj':boj,'rbnz':rbnz,'ecfin':ecfin}[name](d,a)
    check(len(rows)=={'boj':20,'rbnz':11,'ecfin':35}[name] and digest(Path('baseline.html').read_bytes())==BASELINE,'baseline or result count mismatch')
    report=dict(provider=name,summary=dict(Counter(r['status'] for r in rows)),observations_compared=sum(r.get('overlap',0) for r in rows),baseline_sha256=BASELINE,rows=rows,details=details,deployment=False)
    Path(f'{name}-live-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k not in ('rows','details')},indent=2))
if __name__=='__main__':main()
