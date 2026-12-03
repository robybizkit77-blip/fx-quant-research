"""P0.11e: BoE six exact CSV series and eleven CCS archive rows.
Pinned reference, no writes. CCS layout is inspected, not silently inferred."""
import csv,datetime as dt,io,json,math,re,sys,zipfile
from collections import Counter
from pathlib import Path
from urllib.parse import urlencode,urlparse,parse_qs
from urllib.request import urlopen
from live_reconcile import load,history,period,compare,check,digest,BASELINE,TODAY
CODES={28:'XUMLBK67',222:'CFMZ6JM',223:'CFMZ6K6',224:'CFMZ6K5',225:'CFMBJ82',226:'CFMHSDC'}
LOCATORS={211:(2,18),212:(4,19),213:(2,63),214:(4,85),215:(5,112),216:(5,115),217:(5,118),218:(5,47),219:(5,50),220:(4,67),221:(2,57)}
DB='https://www.bankofengland.co.uk/boeapps/database/'
CCS='https://www.bankofengland.co.uk/-/media/boe/files/credit-conditions-survey/2026/ccs-2026-q3-annex.xlsx'
def fetch(url,limit):
    with urlopen(url,timeout=45) as r:
        p=urlparse(r.geturl());check(p.scheme=='https' and p.hostname=='www.bankofengland.co.uk','unexpected redirect')
        raw=r.read(limit+1);check(len(raw)<=limit,'download limit');return raw,r.geturl()
def parse_csv(raw,codes):
    rows=csv.reader(io.StringIO(raw.decode('utf-8-sig')))
    h=next(rows);check(len(h)==len(set(h)) and h[0].strip().lower()=='date' and set(h[1:])==set(codes),'unexpected CSV header: '+repr(h[:10]))
    result={k:{} for k in codes};flags={k:{} for k in codes};seen=set()
    for r in rows:
        if not r or not any(v.strip() for v in r):continue
        check(len(r)==len(h),'CSV row width')
        t=r[0].strip();d=None
        for fmt in ('%d %b %Y','%d/%m/%Y','%d-%b-%Y','%Y-%m-%d','%d %B %Y'):
            try:d=dt.datetime.strptime(t,fmt).date();break
            except ValueError:pass
        check(d is not None and d<=TODAY,'invalid or future date: '+t)
        k=d.strftime('%Y-%m');check(k not in seen,'duplicate month');seen.add(k)
        for sid,v in zip(h[1:],r[1:]):
            v=v.strip()
            if v in ('','..','n/a','-'):continue
            try:n=float(v)
            except ValueError:flags[sid][k]=v;continue
            check(math.isfinite(n),'nonfinite observation');result[sid][k]=n
    return result,flags
def rates(d,aliases):
    selected=[]
    for i,c in CODES.items():
        x=d['macro']['GBP'][i];r=x['external_sync_route'];p=x.get('current_vintage_provenance')
        check(('GBP',x['label']) not in aliases and x['source_series_id']==c and x['frequency']=='monthly' and not x.get('proxy'),'baseline identity mismatch')
        if i==28:
            check(x['unit']=='Index Jan 2005=100' and parse_qs(urlparse(x['source_url']).query).get('SeriesCodes')==[c] and r['source_url']==x['source_url'],'ERI metadata mismatch')
        else:
            check(x['unit']=='Percent' and p['archive_locator']==c and p['archive_url']==r['source_url']==DB and p['status']=='OFFICIAL_ARCHIVE_OVERLAP_VERIFIED_NOT_PIT','rate provenance mismatch')
        selected.append((i,c,x))
    first=min(min(history(x)) for i,c,x in selected)+'-01'
    start=dt.date.fromisoformat(first).strftime('%d/%b/%Y')
    url=DB+'_iadb-fromshowcolumns.asp?'+urlencode({'csv.x':'yes','Datefrom':start,'Dateto':'now','SeriesCodes':','.join(CODES.values()),'CSVF':'TN','UsingCodes':'Y','VPD':'N','VFD':'N'})
    out=[]
    try:raw,end=fetch(url,5_000_000);b,flags=parse_csv(raw,CODES.values())
    except Exception as e:
        return [dict(index=i,id=c,label=x['label'],status='QUARANTINED',error=str(e),http_status=getattr(e,'code',None)) for i,c,x in selected],{}
    for i,c,x in selected:
        row=dict(index=i,id=c,label=x['label'],source_sha256=digest(raw),source_url=end)
        try:
            a=history(x);check(set(a)<=set(b[c]),'incomplete local coverage')
            row.update(compare(x,b[c]));row['source_flags']={k:v for k,v in flags[c].items() if k>=min(a)}
            if row['source_flags']:row['value_comparison_status']=row['status'];row.update(status='FLAG_REVIEW',proposed=[])
            row.update(unit_and_release_verification_required=True,commercial_redistribution_verification_required=True,automatic_publication=False)
        except Exception as e:row.update(status='QUARANTINED',error=str(e) or type(e).__name__)
        out.append(row)
    return out,{}
def ccs(d,aliases):
    from openpyxl import load_workbook
    selected=[]
    for i,(sh,rr) in LOCATORS.items():
        x=d['macro']['GBP'][i];p=x['current_vintage_provenance'];r=x['external_sync_route']
        check(('GBP',x['label']) not in aliases and x['source_series_id'].startswith('BOE_CCS_') and x['frequency']=='quarterly' and x['unit']=='Saldo netto percentuale' and p['archive_url']==r['source_url']==CCS and p['archive_locator']==f'sheet {sh}, row {rr}, Past three months','CCS provenance mismatch')
        selected.append((i,sh,rr,x))
    try:
        raw,end=fetch(CCS,15_000_000)
        with zipfile.ZipFile(io.BytesIO(raw)) as z:check(sum(i.file_size for i in z.infolist())<=120_000_000,'workbook expansion limit')
        w=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
    except Exception as e:
        return [dict(index=i,id=x['source_series_id'],label=x['label'],status='QUARANTINED',error=str(e),http_status=getattr(e,'code',None)) for i,sh,rr,x in selected],{}
    out=[];details={}
    try:
        for i,sh,rr,x in selected:
            row=dict(index=i,id=x['source_series_id'],label=x['label'],source_sha256=digest(raw),source_url=end,locator=[sh,rr],status='ARCHIVE_SCHEMA_REVIEW')
            try:
                s=w.worksheets[sh-1];check(s.max_column<=1000 and s.max_row<=10000,'sheet dimensions')
                row['sheet']=s.title
                def serial(r):return [str(v)[:200] if v is not None else None for v in r]
                row['header_preview']=[serial(r) for r in s.iter_rows(min_row=1,max_row=15,values_only=True)]
                row['locator_preview']=[serial(r) for r in s.iter_rows(min_row=max(1,rr-3),max_row=rr+2,values_only=True)]
                row['identity_and_date_axis_review_required']=True
            except Exception as e:row.update(status='QUARANTINED',error=str(e))
            out.append(row)
        details={'sheet_names':w.sheetnames,'source_sha256':digest(raw)}
    finally:w.close()
    return out,details
def selftest():
    b,f=parse_csv(b'DATE,ABC123,DEF456\n31 Jan 2020,1.2,2.4\n29 Feb 2020,..,P\n',['ABC123','DEF456'])
    check(b['ABC123']=={'2020-01':1.2} and f['DEF456']=={'2020-02':'P'},'CSV parse and flags')
    for raw in [b'DATE,WRONG\n31 Jan 2020,1\n',b'DATE,ABC123\n31 Jan 2020,1\n01 Jan 2020,2\n',b'DATE,ABC123\n31 Jan 2099,1\n']:
        try:parse_csv(raw,['ABC123'])
        except ValueError:pass
        else:raise ValueError('bad identity/date admitted')
    print('BoE parser selftests: 4/4 PASS',flush=True)
def main():
    selftest();name=sys.argv[1];check(name in ('rates','ccs'),'unknown mode');d,a=load()
    rows,details={'rates':rates,'ccs':ccs}[name](d,a)
    check(len(rows)=={'rates':6,'ccs':11}[name] and digest(Path('baseline.html').read_bytes())==BASELINE,'result count or baseline mismatch')
    report=dict(summary=dict(Counter(r['status'] for r in rows)),observations_compared=sum(r.get('overlap',0) for r in rows),baseline_sha256=BASELINE,rows=rows,details=details,deployment=False)
    Path(f'boe-{name}-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k not in ('rows','details')},indent=2))
if __name__=='__main__':main()
