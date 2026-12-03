"""P0.12a: identify national SA dwelling approvals by native workbook metadata."""
import io,json,re,zipfile,math
from pathlib import Path
from openpyxl import load_workbook
from live_reconcile import load,check,digest,BASELINE
from engine_primary_review import fetch,local,comparison
from australia_live_reconcile import abs_unpack,norm
URL='https://www.abs.gov.au/statistics/industry/building-and-construction/building-approvals-australia/oct-2026/8731006.xlsx'
def main():
    d,a=load();x=d['macro']['AUD'][24];check(('AUD',x['label']) not in a and x['unit']=='Number of units, SA' and x['frequency']=='monthly','local identity')
    r=dict(currency='AUD',index=24,label=x['label'],automatic_publication=False,source_url=URL)
    try:
        raw,end=fetch(URL,'www.abs.gov.au');r['source_sha256']=digest(raw)
        with zipfile.ZipFile(io.BytesIO(raw)) as z:check(sum(v.file_size for v in z.infolist())<=100_000_000,'archive expansion')
        w=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
        meta=[]
        try:
            for s in w:
                if not re.fullmatch(r'Data\d+',s.title,re.I):continue
                g=list(s.iter_rows(min_row=1,max_row=10,values_only=True))
                h={norm(v[0]).lower():j for j,v in enumerate(g)}
                check({'series id','unit','series type','frequency'}<=set(h),'header')
                for i,sid in enumerate(g[h['series id']]):
                    if not re.fullmatch(r'A\d+[A-Z]',str(sid)):continue
                    meta.append(dict(id=sid,title=norm(g[0][i]),unit=norm(g[h['unit']][i]),type=norm(g[h['series type']][i]),frequency=norm(g[h['frequency']][i])))
        finally:w.close()
        r['native_metadata']=meta
        candidates=[m for m in meta if m['type']=='Seasonally Adjusted' and m['unit']=='Number' and m['frequency']=='Monthly' and re.search(r'total dwellings|total dwelling units',m['title'],re.I) and not re.search(r'private|public|houses|other|new residential',m['title'],re.I)]
        r['candidates']=candidates;check(len(candidates)==1,'native definition not unique')
        m=candidates[0];sid=m['id'];r['id']=sid
        p=abs_unpack(raw,{sid})[sid]
        b={};flags={}
        for k,v in p['rows']:
            if v is None or str(v).strip() in ('','..','-'):continue
            check(k not in b,'duplicate observation');n=float(v);check(math.isfinite(n) and n>=0,'invalid count');b[k]=n
        old,_=local(x);r.update(comparison(old,b,flags,True));r['native_definition']=m
    except Exception as e:r.update(status='QUARANTINED',error=str(e),http_status=getattr(e,'code',None))
    check(digest(Path('baseline.html').read_bytes())==BASELINE,'baseline changed')
    report=dict(summary={r['status']:1},observations_compared=r.get('overlap',0),rows=[r],baseline_sha256=BASELINE,deployment=False)
    Path('abs-building-p012a-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
    print(json.dumps({k:v for k,v in r.items() if k not in ('native_metadata','conflicts','missing')},ensure_ascii=False))
if __name__=='__main__':main()
