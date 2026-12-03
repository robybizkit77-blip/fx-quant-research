"""Replay pinned SECO/ESRI vintages. Changed archives require fresh review."""
import csv,io,json,math,re,sys,datetime as dt
from collections import Counter,defaultdict
from pathlib import Path
from live_reconcile import load,history,period,compare,check,digest,BASELINE
from seco_esri_archive_review import mapping,acquire
def number(v):
    n=float(str(v).strip().replace(',',''));check(math.isfinite(n),'nonfinite observation');return n
def shift(k,n):
    y,m=map(int,k.split('-'));v=y*12+m-1+n
    return f'{v//12:04}-{v%12+1:02}'
def growth(b,n,precision=None):
    out={}
    for k,v in sorted(b.items()):
        prior=shift(k,-n)
        if prior not in b:continue
        check(b[prior]!=0,'zero denominator')
        val=100*(v/b[prior]-1);out[k]=round(val,precision) if precision is not None else val
    return out
def seco_parse(raw):
    reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    check(reader.fieldnames==['structure','type','seas_adj','date','value'],'SECO schema mismatch')
    b=defaultdict(dict)
    for r in reader:
        if r['type']!='real' or r['seas_adj'] not in ('csa','cssa'):continue
        check(None not in r and re.fullmatch(r'\d{4}-(01|04|07|10)-01',r['date']),'invalid SECO quarter')
        k=period(r['date'],'quarterly');sid='/'.join(r[x] for x in ('structure','type','seas_adj'))
        check(k not in b[sid],'duplicate period');b[sid][k]=number(r['value'])
    return b
def seco_series(r,data):
    sid=r['id'].split(':')[0];b=data[sid];t=r['transformation']
    if t=='index':
        check(r['unit']=='Index 2005 Q1=100' and '2005-01' in b and b['2005-01']!=0,'index base mismatch')
        return {k:100*v/b['2005-01'] for k,v in b.items()}
    if t=='qoq' or t in ('QoQ calcolato dai livelli reali csa','QoQ calcolato dai livelli reali csa, non corretto per eventi sportivi'):
        check(r['unit'] in ('% QoQ SA','% QoQ, SA'),'QoQ unit mismatch');return growth(b,3)
    if t=='YoY calcolato dai livelli reali csa':
        check(r['unit']=='% YoY SA','YoY unit mismatch');return growth(b,12)
    raise ValueError('unsupported transformation')
HEADERS={1:'GDP(Expenditure Approach)',2:'PrivateConsumption',5:'PrivateResidentialInvestment',6:'Private Non-Resi.Investment',12:'Exports',13:'Imports',22:'DomesticDemand',26:'Gross Fixed CapitalFormation'}
DERIVED={27:(1,'qoq'),31:(1,'quarter_level'),33:(2,'yoy'),34:(27,'qoq6')}
def esri_csv(raw,url):
    rows=list(csv.reader(io.StringIO(raw.decode('cp932'))))
    file=url.rsplit('/',1)[1]
    expected={'gaku-jk2631.csv':'Real, Seasonally Adjusted Series','ritu-jk2631.csv':'Real, Seasonally Adjusted Series (Quarter-to-Quarter Percent Change)','ritu-jg2631.csv':'Real, Original Series (Year-over-Year Percent Change)'}[file]
    check(rows[1][0]==expected,'ESRI table title mismatch')
    columns={1:HEADERS[1],2:HEADERS[2],27:'Gross Fixed CapitalFormation'} if file.startswith('gaku') else {c:n for c,n in HEADERS.items() if c!=26}
    for col,name in columns.items():check((rows[6][col] if col in (12,13) else rows[5][col])==name,'ESRI header mismatch at '+str(col))
    check(('(Billions of Chained (2020) Yen)' if file.startswith('gaku') else '(%)') in rows[1],'ESRI unit mismatch')
    data={c:{} for c in columns};year=None;prev=None;started=False
    for row in rows[7:]:
        if not row or not any(v.strip() for v in row):continue
        m=re.fullmatch(r'\s*(?:(\d{4})/\s*)?(1|4|7|10)\s*-\s*(3|6|9|12)\.\s*',row[0])
        if not m:
            # Unknown nonempty lines never interpreted as observations.
            check(not any(re.match(r'^\s*[-+]?\d',v) for v in row[1:]),'unexpected numeric row')
            continue
        if m[1]:year=int(m[1])
        mo=int(m[2]);check(year is not None and int(m[3])==mo+2,'quarter marker mismatch')
        k=period(f'{year}-{mo:02}','quarterly');check(prev is None or shift(prev,3)==k,'noncontinuous quarterly dates');prev=k
        for col in columns:
            check(len(row)>col,'short data row');v=row[col].strip()
            if v in ('','***','-'):continue
            data[col][k]=number(v)
    return data
def esri_ci(raw):
    import zipfile
    from openpyxl import load_workbook
    with zipfile.ZipFile(io.BytesIO(raw)) as z:check(sum(i.file_size for i in z.infolist())<=120_000_000,'workbook expansion limit')
    w=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
    try:
        s=w['指数 Indexes'];rows=list(s.iter_rows(values_only=True))
        check(rows[1][3:5]==('Composite Indexes','Composite Indexes') and rows[3][3:5]==('Leading Index','Coincident Index') and rows[5][3:5]==('2020=100','2020=100'),'CI header/base mismatch')
        data={3:{},4:{}};seen=set()
        for row in rows[6:]:
            if row[1] is None and row[2] is None:continue
            y,m=str(row[1]),str(row[2]);check(y.isdigit() and m.isdigit() and 1<=int(m)<=12,'CI period mismatch')
            k=period(f'{int(y)}-{int(m):02}','monthly');check(k not in seen,'duplicate CI period');seen.add(k)
            for c in (3,4):
                if row[c] in (None,'','-','***'):continue
                data[c][k]=number(row[c])
        return data
    finally:w.close()
def esri_series(r,data):
    i=r['index']
    if i in DERIVED:
        c,mode=DERIVED[i];b=data[c]
        if mode=='quarter_level':return {k:v*1000/4 for k,v in b.items()}
        return growth(b,12 if mode=='yoy' else 3,6 if mode=='qoq6' else None)
    if i in (40,58):
        check(r['unit']=='Indice (2020=100)','CI unit mismatch');return data[3 if i==40 else 4]
    check(r['column'] in HEADERS,'missing exact ESRI column');return data[r['column']]
def main():
    name=sys.argv[1];check(name in ('seco','esri'),'invalid source')
    d,a=load();rs=mapping(d,a,name);groups=defaultdict(list);out=[]
    for r in rs:groups[r['url']].append(r)
    denied=False
    for u,g in groups.items():
        if denied:
            out.extend({**r,'status':'SKIPPED_RATE_LIMIT_OR_DENIAL'} for r in g);continue
        try:
            raw,end=acquire(u);sha=digest(raw);check(all(r['prior_sha256']==sha for r in g),'archive changed: fresh vintage review required')
            data=seco_parse(raw) if name=='seco' else esri_ci(raw) if u.endswith('.xlsx') else esri_csv(raw,u)
        except Exception as e:
            out.extend({**r,'status':'QUARANTINED','error':str(e)} for r in g)
            if getattr(e,'code',None) in (403,429):denied=True
            continue
        for r in g:
            row={**r,'source_sha256':sha}
            try:
                x=d['macro'][r['currency']][r['index']];b=seco_series(r,data) if name=='seco' else esri_series(r,data)
                a=history(x);check(set(a)<=set(b),'incomplete source coverage')
                row.update(compare(x,b));row['max_abs_difference']=max(abs(a[k]-b[k]) for k in a)
                row['pinned_vintage_only']=True
                row['automatic_publication']=False
            except Exception as e:row.update(status='QUARANTINED',error=str(e) or type(e).__name__)
            out.append(row)
    check(len(out)==len(rs) and digest(Path('baseline.html').read_bytes())==BASELINE,'baseline changed')
    report=dict(summary=dict(Counter(r['status'] for r in out)),observations_compared=sum(r.get('overlap',0) for r in out),baseline_sha256=BASELINE,rows=out,deployment=False)
    Path(f'{name}-value-replay.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
if __name__=='__main__':main()
