"""P0.11i: exact pinned archive replay. No production changes."""
import csv,io,json,re,math,sys,datetime as dt,zipfile
from collections import Counter,defaultdict
from pathlib import Path
from live_reconcile import load,history,period,compare,check,digest,BASELINE,TODAY
from additional_archives_review import rows_for,fetch,csv_rows,numeric
def household(raw,r,x):
    reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    check(reader.fieldnames==['PERIOD','CLASSIFICATION','VALUE','STATUS','UNIT_MEAS'],'UST CSV schema mismatch')
    cl,unit=r['id'].removeprefix('ust:').split('/')
    check((unit,x['unit']) in [('MCHF','miliardi CHF'),('AC','% YoY'),('SHARE','%')],'unit mismatch')
    b={};flags={};seen=set()
    for v in reader:
        if (v['CLASSIFICATION'],v['UNIT_MEAS'])!=(cl,unit):continue
        check(re.fullmatch(r'\d{4}',v['PERIOD']) and int(v['PERIOD'])<=TODAY.year,'invalid year')
        k=v['PERIOD']+'-12';check(k not in seen,'duplicate year');seen.add(k)
        if v['VALUE']=='' and v['STATUS']=='O':continue
        check(v['STATUS']=='A' and v['VALUE']!='','unapproved observation status')
        b[k]=numeric(v['VALUE'])/(1000 if unit=='MCHF' else 1);flags[k]='A'
    check(bool(b),'empty history');return b,flags
CPI={36:(604,'1819_118'),37:(605,'1819_119'),38:(593,'110_101'),39:(598,'110_102')}
def cpi(raw,r,x):
    from openpyxl import load_workbook
    with zipfile.ZipFile(io.BytesIO(raw)) as z:check(sum(i.file_size for i in z.infolist())<=150_000_000,'workbook expansion limit')
    w=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
    try:
        s=w['VAR_m-12'];check(s.max_row<=1000 and s.max_column<=1000,'sheet dimension limit')
        head=list(s.iter_rows(min_row=1,max_row=4,values_only=True))
        check(head[0][5]=='Veränderungsrate gegenüber Vorjahresmonat (%)' and head[3][0]=='Code' and x['unit']=='% YoY','CPI header mismatch')
        ri,sid=CPI[r['index']];row=next(s.iter_rows(min_row=ri,max_row=ri,values_only=True))
        check(str(row[0])==sid,'CPI row identity mismatch')
        b={};seen=set()
        for t,v in zip(head[3][14:],row[14:]):
            if t is None and v is None:continue
            check(isinstance(t,(dt.date,dt.datetime)),'invalid CPI date')
            k=t.strftime('%Y-%m');check(k not in seen,'duplicate CPI month');seen.add(k)
            if v in (None,'','-','...','..'):continue
            check(t.date()<=TODAY if isinstance(t,dt.datetime) else t<=TODAY,'future CPI value')
            b[k]=numeric(v)
        return b,None
    finally:w.close()
def customs(raw,r,x):
    rows=csv_rows(raw)
    check(rows[1][0].strip()=='WORLD  Monthly Data  (a thousand yen)' and rows[2]==['Years/Months','Exp-Total','Imp-Total'],'customs table identity mismatch')
    b={1:{},2:{}};seen=set()
    for row in rows[3:]:
        if not row or not any(v.strip() for v in row):continue
        if not re.fullmatch(r'\d{4}/\d{2}',row[0].strip()):
            check(not any(re.fullmatch(r'\s*[-+]?\d+(?:\.\d+)?\s*',v) for v in row[1:]),'unexpected numeric row');continue
        k=row[0].strip().replace('/','-');check(k not in seen,'duplicate month');seen.add(k)
        check(len(row)==3,'customs row width')
        if all(v.strip() in ('','-','0') for v in row[1:]) and k in x['current_vintage_provenance']['excluded_placeholder_periods']:continue
        period(k,'monthly')
        for c in (1,2):
            check(row[c].strip() not in ('','-'),'incomplete customs data')
            b[c][k]=numeric(row[c])
    if r['index']==61:
        check(x['unit']=='Mld JPY, NSA','balance unit mismatch')
        return {k:round((b[1][k]-b[2][k])/1e6,6) for k in b[1]},None
    check(x['unit']=='% YoY, NSA','growth unit mismatch')
    col=1 if r['index']==59 else 2
    from seco_esri_value_replay import growth
    return growth(b[col],12,6),None
def bop(raw,r,x):
    rows=csv_rows(raw);idx=r['index'];p=x['current_vintage_provenance']
    col={62:4,63:4,64:10,65:5}[idx]
    check(p['source_columns_zero_based']==[col],'stored column mismatch')
    check('100' in rows[12][0] and 'million Yen' in rows[12][0],'BOP unit mismatch')
    check(x['unit']==('Mld JPY, NSA' if idx==63 else 'Mld JPY, SA'),'local unit mismatch')
    expected={62:(24,'Current account'),63:(24,'Current account (a+b+c)'),64:(26,'Primary income'),65:(26,'Goods & services')}[idx]
    check(rows[expected[0]][col]==expected[1],'BOP column identity mismatch')
    check(('Not seasonally adjusted' if idx==63 else 'Seasonally-adjusted') in rows[9][0],'adjustment mismatch')
    months={m:i for i,m in enumerate('Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(),1)}
    year=None;seen=set();b={};preliminary=[]
    for row in rows[31:]:
        if not row or not any(v.strip() for v in row):continue
        if len(row)<=col:raise ValueError('short BOP row')
        token=row[3].strip();m=re.fullmatch(r'(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\.?\s*(?:\(\s*(P)\s*\))?',token)
        if not m:
            check(not any(re.fullmatch(r'\s*[-+]?\d[\d,]*(?:\.\d+)?\s*',v) for v in row[4:]),'unrecognized numeric BOP row: '+repr(row[:4]))
            continue
        if row[2].strip():
            check(re.fullmatch(r'\d{4}',row[2].strip()),'invalid year');year=int(row[2])
        check(year is not None,'missing year')
        k=period(f'{year}-{months[m[1]]:02}','monthly');check(k not in seen,'duplicate month');seen.add(k)
        cell=row[col].strip()
        if cell in ('','-','...','..'):continue
        # The stored archive is pinned. Retain the prior preliminary-period record;
        # no new release flags inferred from text formatting.
        n=float(cell.replace(',',''));check(math.isfinite(n),'invalid BOP value');b[k]=n/10
        if m[2]:preliminary.append(k)
    return b,{'observed_preliminary_month_markers':preliminary,'stored_preliminary_periods':p.get('preliminary_periods',[])}
def wages(raw,r,x):
    rows=csv_rows(raw);h=rows[0];col=r['id'].removeprefix('MHLW_TL_T_0_')
    check(h[:6]==['種別','年','月','産業分類','規模','就業形態'] and h.count(col)==1 and x['unit']=='% YoY','wage table identity mismatch')
    ci=h.index(col);b={};seen=set()
    # Published annual change, not reconstructed from index levels.
    types=sorted({v[0] for v in rows[1:] if len(v)>5 and v[3].strip()=='TL' and v[4].strip()=='T' and v[5].strip()=='0'})
    allowed=[v for v in types if v in ('伸び率、日数差、ポイント差',)]
    check(len(allowed)==1,'published growth type ambiguous: '+repr(types))
    for v in rows[1:]:
        if len(v)<=ci or (v[0],v[3].strip(),v[4].strip(),v[5].strip())!=(allowed[0],'TL','T','0'):continue
        if not re.fullmatch(r'\d{1,2}',v[2].strip()):continue
        k=period(f'{int(v[1]):04}-{int(v[2]):02}','monthly');check(k not in seen,'duplicate month');seen.add(k)
        if v[ci].strip() in ('','-','***','…'):continue
        b[k]=numeric(v[ci])
    return b,None
def annual_compare(x,b,flags):
    a=dict(zip(x['dates'],x['values']))
    check(len(a)==len(x['dates'])==len(x['values']) and list(a)==sorted(a) and all(re.fullmatch(r'\d{4}-12',k) for k in a) and x['last_date']==x['dates'][-1] and x['last_value']==x['values'][-1],'annual local identity mismatch')
    check(set(a)<=set(b),'incomplete source coverage')
    conflicts=[dict(date=k,local=a[k],source=b[k]) for k in a if abs(a[k]-b[k])>1e-8]
    flag_changes=[k for k in a if x['current_vintage_provenance']['flags_by_period'].get(k)!=flags.get(k)]
    extra=sorted(k for k in b if k>max(a));backfill=sorted(k for k in b if k<=max(a) and k not in a)
    status='REVISION_REVIEW' if conflicts else 'FLAG_REVIEW' if flag_changes else 'BACKFILL_REVIEW' if backfill else 'APPEND_REVIEW' if extra else 'NO_NEW_DATA'
    return dict(status=status,overlap=len(a),conflicts=conflicts,flag_changes=flag_changes,backfill_count=len(backfill),proposed=[dict(date=k,value=b[k]) for k in extra] if status=='APPEND_REVIEW' else [],automatic_publication=False)
def main():
    name=sys.argv[1];check(name in ('fso_households','fso_cpi','jpy_trade_bop','jpy_wages'),'unsupported source')
    d,a=load();rs=rows_for(d,a,name);groups=defaultdict(list);out=[]
    for r in rs:groups[r['url']].append(r)
    denied=False
    for u,g in groups.items():
        if denied:
            out.extend({**r,'status':'SKIPPED_RATE_LIMIT_OR_DENIAL'} for r in g);continue
        try:
            raw=fetch(u);sha=digest(raw);check(all(r['prior_sha256']==sha for r in g),'archive changed: fresh vintage required')
        except Exception as e:
            out.extend({**r,'status':'QUARANTINED','error':str(e)} for r in g)
            if getattr(e,'code',None) in (403,429):denied=True
            continue
        for r in g:
            x=d['macro'][r['currency']][r['index']];row={**r,'source_sha256':sha}
            try:
                if name=='jpy_trade_bop' and r['index']>=62:
                    b,flags=bop(raw,r,x);a=history(x);check(set(a)<=set(b),'incomplete source coverage')
                    row.update(compare(x,b));row['source_flags_diagnostic']=flags;row['pinned_vintage_only']=True
                    row['automatic_publication']=False
                else:
                    b,flags={'fso_households':household,'fso_cpi':cpi,'jpy_trade_bop':customs,'jpy_wages':wages}[name](raw,r,x)
                    if name=='fso_households':row.update(annual_compare(x,b,flags))
                    else:
                        a=history(x);check(set(a)<=set(b),'incomplete source coverage');row.update(compare(x,b))
                    row['pinned_vintage_only']=True
                    row['automatic_publication']=False
            except Exception as e:row.update(status='QUARANTINED',error=str(e) or type(e).__name__)
            out.append(row)
    check(len(out)==len(rs) and digest(Path('baseline.html').read_bytes())==BASELINE,'result count or baseline mismatch')
    report=dict(summary=dict(Counter(r['status'] for r in out)),observations_compared=sum(r.get('overlap',0) for r in out),baseline_sha256=BASELINE,rows=out,deployment=False)
    Path(f'{name}-value-replay.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
    print(json.dumps([{'id':r['id'],'status':r['status'],'error':r.get('error')} for r in out],ensure_ascii=False),flush=True)
if __name__=='__main__':main()
