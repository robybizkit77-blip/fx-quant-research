"""P0.11x: exact workbook replay against protected baseline; review only."""
import datetime as dt,io,json,math,re,sys,time,zipfile
from pathlib import Path
from collections import Counter
from live_reconcile import load,check,digest,BASELINE,TODAY
from engine_primary_review import fetch,local,comparison
from openpyxl import load_workbook
FSO={0:'37030901',1:'36970302',2:'36970583'}
JP={0:'ESTAT_METI_IIP_1000000000_SA_2020',1:'ESTAT_METI_RETAIL_SA_2020',5:'ESTAT_LFS_1A1_EMPLOYED_BOTH_SEXES_SA'}
def number(b,k,v):
    check(re.fullmatch(r'\d{4}-(0[1-9]|1[0-2])',k) is not None,'bad month')
    if v in (None,'','-','..','...','…','***','X'):return
    check(dt.date.fromisoformat(k+'-01')<=TODAY and k not in b,'future or duplicate month')
    n=float(v);check(math.isfinite(n),'nonfinite observation');b[k]=n
def month(v):
    if isinstance(v,(dt.datetime,dt.date)):return v.strftime('%Y-%m')
    s=str(v).strip()
    if re.fullmatch(r'\d{2}\.\d{4}',s):return s[3:]+'-'+s[:2]
    if re.fullmatch(r'\d{6}',s):return s[:4]+'-'+s[4:]
    return None
def axis(b,dates,values):
    check(len(dates)==len(values),'axis width')
    for t,v in zip(dates,values):
        k=month(t)
        if k:number(b,k,v)
        else:
            # Annual and quarterly aggregates are explicitly not part of this monthly series.
            label=str(t).strip()
            check(v in (None,'','-','..','...','…','***','X') or re.fullmatch(r'\d{4}(?:Q[1-4]|CY|FY)',label) is not None,'unknown dated cell: '+repr((t,v)))
def replay(w,c,i,x):
    b={}
    if c=='JPY' and i==0:
        g=list(w['生産'].values)
        check(g[0][0]=='項目：総合季節調整済指数【月次】付加価値額生産（2020＝100.0）' and g[2][:3]==('品目番号','品目名称','付加生産ウエイト'),'IIP definition')
        hits=[r for r in g[3:] if str(r[0])=='1000000000' and r[1]=='鉱工業']
        check(len(hits)==1 and x['unit']=='Index 2020=100','IIP identity')
        # A leading p denotes a provisional month, never a final observation.
        preliminary={}
        dates=list(g[2][3:])
        for j,t in enumerate(dates):
            m=re.fullmatch(r'p\s+(\d{6})',str(t).strip(),re.I)
            if m:
                dates[j]=m[1];preliminary[month(m[1])]='P'
        axis(b,dates,hits[0][3:])
        return b,preliminary
    elif c=='JPY' and i==1:
        g=list(w['季調済指数(Seasonaly adjusted)（月次M）'].values)
        check(g[2][1]=='(2) Seasonal adjustment indices' and g[3][0]=='月(Monthly)' and g[5][20]=='C.Y.2020=100' and g[6][20]=='小売業計' and g[7][20]=='Retail' and x['unit']=='Index 2020=100','retail definition')
        for r in g[8:]:
            m=re.fullmatch(r'(\d{4})00(\d{2})(\d{2})',str(r[0]))
            if m:
                check(m[2]==m[3],'monthly axis');number(b,m[1]+'-'+m[2],r[20])
    elif c=='JPY':
        g=list(w['季節調整値'].values)
        check(g[3][5]=='(ten thousand persons)' and 'Seasonally adjusted series' in g[4][4] and g[6][7]=='Employed person' and g[8][7]=='Both sexes' and x['unit']=='10k persons','LFS definition')
        year=None;last=None;pending=[]
        for r in g[10:]:
            y=str(r[0]).strip();m=re.fullmatch(r'(\d{1,2})月',str(r[1]).strip())
            if not m:continue
            m=int(m[1]);check(1<=m<=12,'invalid LFS month')
            if re.fullmatch(r'\d{4}',y):
                declared=int(y)
                if year is not None:
                    check(declared==year+(1 if last==12 and m==1 else 0),'inconsistent explicit year')
                year=declared
                for pm,pv in pending:
                    check(pm<m,'unresolved first-year month');number(b,f'{year:04}-{pm:02}',pv)
                pending=[]
            elif year is not None and last==12 and m==1:year+=1
            if last is not None:check(m==last%12+1,'nonconsecutive LFS month')
            last=m
            if year is None:pending.append((m,r[7]));continue
            number(b,f'{year:04}-{m:02}',r[7])
        check(not pending,'missing explicit year')
    elif i==0:
        g=list(w['Indices'].values)
        check(g[0][0]=='Monthly indices industry (seasonally adjusted)' and g[1][0]=='Annual average 2021 = 100' and x['unit']=='Index 2021=100','industry definition')
        hits=[r for r in g[3:] if r[:3]==('B-E','5-39','Production total (economic activities)')]
        check(len(hits)==1,'industry identity');axis(b,g[2][3:],hits[0][3:])
    elif i==1:
        g=list(w['Indices'].values)
        check(g[0][0]=='Indices and variation rates of turnover in retail sector (seasonally adjusted)' and x['unit']=='Index 2021=100','retail definition')
        headers=[j for j,r in enumerate(g) if isinstance(r[0],str) and re.fullmatch(r'Indices of real turnover in retail sector \(2021=100\)(?:\s*\d\))?',r[0].strip(),re.I)]
        check(len(headers)==1,'real turnover header: '+repr([r[0] for r in g if isinstance(r[0],str) and 'real' in r[0].lower()])[:500])
        j=headers[0];hits=[r for r in g[j+1:j+8] if r[1]=='47: Total retail sector']
        check(len(hits)==1,'real total identity');axis(b,g[j][2:],hits[0][2:])
    else:
        g=list(w['VAR_m-12'].values)
        check(g[0][5]=='Veränderungsrate gegenüber Vorjahresmonat (%)' and g[3][0]=='Code' and x['unit']=='Percent YoY','CPI definition')
        hits=[r for r in g[4:] if isinstance(r[6],str) and re.fullmatch(r'Kerninflation\s*1',r[6].strip(),re.I)]
        check(len(hits)==1,'core 1 identity: '+repr([(r[0],r[6],r[12]) for r in g[4:] if isinstance(r[6],str) and 'kerninflation' in r[6].lower()])[:500])
        axis(b,g[3][14:],hits[0][14:])
    return b,{}
def main():
    name=sys.argv[1];check(name in ('fso','estat'),'group');d,a=load();c='CHF' if name=='fso' else 'JPY'
    p=json.loads(Path('p011v_engine_residual_routes.json').read_text());check(p['engine_blob_sha']=='48d40ec9fe56c3a9a9b034d8a9d378d942eb967a','engine vintage')
    out=[];blocked=False
    for i in (FSO if c=='CHF' else JP):
        x=d['macro'][c][i];m=[r for r in p['rows'] if r['currency']==c and r['engine_id']==x['engine_series_id']]
        check(len(m)==1 and (c,x['label']) not in a,'identity')
        m=m[0];row=dict(currency=c,index=i,id=m['primary_id'],label=x['label'],automatic_publication=False,release_verification_required=True)
        if blocked:out.append({**row,'status':'SKIPPED_RATE_LIMIT_OR_DENIAL'});continue
        try:
            if c=='CHF':u='https://dam-api.bfs.admin.ch/hub/api/dam/assets/'+FSO[i]+'/master';host='dam-api.bfs.admin.ch'
            else:u=m['source_url'];host='www.e-stat.go.jp';check(m['primary_id']==JP[i],'exact ID')
            raw,end=fetch(u,host);row.update(source_sha256=digest(raw),acquisition_url=end)
            with zipfile.ZipFile(io.BytesIO(raw)) as z:check(sum(v.file_size for v in z.infolist())<=180_000_000,'archive expansion')
            w=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
            try:b,flags=replay(w,c,i,x)
            finally:w.close()
            old,_=local(x);row.update(comparison(old,b,flags,True));row['source_flags']=flags
            if flags and row.get('proposed'):
                row['proposals_pending_flag_review']=row.pop('proposed');row['proposed']=[];row['status']='FLAG_REVIEW'
            row['full_local_coverage']=set(old)<=set(b)
        except Exception as e:
            row.update(status='QUARANTINED',error=str(e),http_status=getattr(e,'code',None))
            if getattr(e,'code',None) in (403,429):blocked=True
        out.append(row)
        if not blocked:time.sleep(2)
    check(len(out)==3 and digest(Path('baseline.html').read_bytes())==BASELINE,'baseline changed')
    report=dict(summary=dict(Counter(r['status'] for r in out)),observations_compared=sum(r.get('overlap',0) for r in out),rows=out,baseline_sha256=BASELINE,deployment=False)
    Path(name+'-p011x-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
    print(json.dumps([{k:r.get(k) for k in ('index','id','status','error','overlap','numeric_concordance','full_local_coverage')} for r in out],ensure_ascii=False))
if __name__=='__main__':main()
