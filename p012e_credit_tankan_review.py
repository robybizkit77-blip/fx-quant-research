"""P0.12e: BoJ target-quarter forecasts and ECB credit; read-only."""
import csv,io,json,re,math,sys,datetime as dt
from pathlib import Path
from collections import Counter
from urllib.parse import urlencode
from decimal import Decimal, ROUND_HALF_UP
from bs4 import BeautifulSoup
from live_reconcile import load,check,digest,BASELINE,TODAY
from engine_primary_review import fetch,local,comparison,add,date_key
BOJ='https://www.stat-search.boj.or.jp/ssi/mtshtml/co_q_1_en.html'
def tankan(d,a):
    specs={20:('TK99F1000601GCQ11000','Manufacturing'),22:('TK99F2000601GCQ11000','Nonmanufacturing')}
    raw,url=fetch(BOJ,'www.stat-search.boj.or.jp')
    soup=BeautifulSoup(raw,'html.parser')
    # Preserve the table's column identities; no numeric-fit selection.
    tables=[]
    for t in soup.find_all('table'):
        g=[[' '.join(c.stripped_strings) for c in tr.find_all(['td','th'],recursive=False)] for tr in t.find_all('tr')]
        if any(any('TK99F1000601GCQ11000' in v for v in r) for r in g):tables.append(g)
    g=min(tables,key=len) if tables else []
    check(g,'Tankan table missing')
    rows=[r for r in g if r and r[0]=='Series code']
    check(len(rows)==1,'series code header missing')
    names=[r for r in g if r and 'Name of time-series' in r[0]]
    units=[r for r in g if r and r[0]=='Unit']
    updates=[r for r in g if r and r[0]=='Last update']
    check(len(names)==len(units)==len(updates)==1,'native metadata missing')
    out=[]
    for i,(sid,sector) in specs.items():
        x=d['macro']['JPY'][i];p=x['official_api_csv_provenance_v403']
        check(('JPY',x['label']) not in a and p['source_series_id']==sid and p['source_unit']=='% points' and p['period_convention']=='target quarter; forecast from preceding survey','baseline identity')
        r=dict(currency='JPY',index=i,id=sid,label=x['label'],automatic_publication=False,source_url=url,source_sha256=digest(raw))
        try:
            cols=[j for j,v in enumerate(rows[0]) if v.strip() in ('CO\''+sid,'CO\''+sid+'[Input]')]
            check(len(cols)==1,'exact code not found')
            j=cols[0];title='D.I./Business Conditions/Large Enterprises/'+sector+'/Forecast'
            check(names[0][j]==title and units[0][j]=='% points','native definition')
            b={};seen=set()
            for v in g:
                m=re.fullmatch(r'(\d{4})/(03|06|09|12)',v[0]) if v else None
                if not m:continue
                k=m[1]+'-Q'+str(int(m[2])//3)
                check(k not in seen and len(v)>j,'duplicate or short row');seen.add(k)
                if v[j] in ('ND','NA','','-','..'):continue
                n=float(v[j]);check(math.isfinite(n) and -100<=n<=100,'DI bound');b[k]=n
            old={t[:4]+'-Q'+str(int(t[5:7])//3):v for t,v in zip(x['dates'],x['values'])}
            check(len(old)==len(x['dates']) and set(old)<=set(b),'incomplete history')
            # Forecasts after last model reference period remain separate.
            forward={k:v for k,v in b.items() if k>max(old)}
            historical={k:v for k,v in b.items() if k<=max(old)}
            r.update(comparison(old,historical,{},True))
            r.update(native_definition=title,native_unit='% points',native_update=updates[0][j],target_period_not_release_date=True,forward_forecasts=forward,forward_forecast_automatic_model_use=False,release_verification_required=True)
        except Exception as e:r.update(status='QUARANTINED',error=str(e))
        out.append(r)
    return out
SPECS={8:('BLS.Q.U2.ALL.O.E.Z.B3.ZZ.D.WFNET','quarterly'),28:('BSI.M.U2.Y.U.A22T.A.I.U2.2250.Z01.A','monthly')}
def ecb(d,a,i):
    x=d['macro']['EUR'][i];sid,f=SPECS[i]
    check(('EUR',x['label']) not in a and x['frequency']==f,'baseline identity')
    r=dict(currency='EUR',index=i,id=sid,label=x['label'],automatic_publication=False,release_and_redistribution_verification_required=True)
    try:
        old,_=local(x)
        ds,key=sid.split('.',1);u='https://data-api.ecb.europa.eu/service/data/'+ds+'/'+key+'?'+urlencode({'format':'csvdata','startPeriod':min(old)})
        raw,end=fetch(u,'data-api.ecb.europa.eu');rd=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
        check(rd.fieldnames and len(set(rd.fieldnames))==len(rd.fieldnames) and {'KEY','TIME_PERIOD','OBS_VALUE','OBS_STATUS'}<=set(rd.fieldnames),'ECB schema')
        conf='CONF_STATUS' if 'CONF_STATUS' in rd.fieldnames else 'OBS_CONF';check(conf in rd.fieldnames,'confidentiality field absent')
        b={};flags={};seen=set();titles=set();units=set()
        for v in rd:
            check(v['KEY']==sid,'key mismatch');k=date_key(v['TIME_PERIOD'],f,False)
            add(b,seen,k,v['OBS_VALUE'])
            if v['OBS_STATUS']!='A' or v[conf]!='F':flags[k]=[v['OBS_STATUS'],v[conf]]
            if v.get('TITLE'):titles.add(v['TITLE'])
            if v.get('UNIT'):units.add(v['UNIT'])
        r.update(comparison(old,b,flags,False));r.update(source_url=end,source_sha256=digest(raw),native_titles=sorted(titles),native_units=sorted(units),source_identity_review_required=True)
        if i==28:
            rounded={k:float(Decimal(str(v)).quantize(Decimal('0.1'),rounding=ROUND_HALF_UP)) for k,v in b.items()}
            r['one_decimal_comparison']=comparison(old,rounded,flags,False);r['mixed_release_vintage_baseline']=True
    except Exception as e:r.update(status='QUARANTINED',error=str(e),http_status=getattr(e,'code',None))
    return [r]
def main():
    name=sys.argv[1];d,a=load()
    try:rows=tankan(d,a) if name=='tankan' else ecb(d,a,8 if name=='bls' else 28)
    except Exception as e:rows=[dict(currency='JPY',index=i,status='QUARANTINED',error=str(e),automatic_publication=False) for i in (20,22)]
    check(digest(Path('baseline.html').read_bytes())==BASELINE,'baseline changed')
    report=dict(summary=dict(Counter(r['status'] for r in rows)),observations_compared=sum(r.get('overlap',0) for r in rows),rows=rows,baseline_sha256=BASELINE,deployment=False)
    Path(name+'-p012e-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
    print(json.dumps([{**{k:r.get(k) for k in ('index','id','status','error','overlap','numeric_concordance','native_titles','native_units','native_definition','native_update','forward_forecasts')},'conflicts':len(r.get('conflicts',[])),'rounded_conflicts':len(r.get('one_decimal_comparison',{}).get('conflicts',[]))} for r in rows],ensure_ascii=False))
if __name__=='__main__':main()
