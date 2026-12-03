"""P0.12a: residual ABS, Stats NZ, ECB source identity review. No production writes."""
import csv,io,json,re,math,sys,datetime as dt,zipfile
from pathlib import Path
from urllib.parse import urlparse,urljoin,urlencode
from collections import Counter
from bs4 import BeautifulSoup
from live_reconcile import load,check,digest,BASELINE,TODAY
from engine_primary_review import fetch,local,comparison,date_key,add
ABS_CPI='https://www.abs.gov.au/statistics/economy/price-indexes-and-inflation/consumer-price-index-australia/oct-2026'
NZ={
17:('BLDM.SFTZ1100A1S','https://www.stats.govt.nz/information-releases/building-consents-issued-september-2026/','building consents issued: september 2026'),
39:('LCIQ.SD53Z9','https://www.stats.govt.nz/information-releases/labour-market-statistics-september-2026-quarter/','labour market statistics: september 2026 quarter')}
def abs_cpi(d,a):
    raw,end=fetch(ABS_CPI,'www.abs.gov.au');s=BeautifulSoup(raw,'html.parser')
    # Exact columns, and explicit frequency-break evidence in the release.
    check('From April 2025 these movements are calculated by comparing each month to the same month in the previous year' in ' '.join(s.stripped_strings),'frequency boundary not documented')
    hits=[]
    for t in s.find_all('table'):
        g=[[' '.join(c.stripped_strings) for c in r.find_all(['td','th'],recursive=False)] for r in t.find_all('tr')]
        if g and g[0][-2:]==['Goods (%)','Services (%)']:hits.append(g)
    check(len(hits)==1,'missing or ambiguous goods/services table')
    b={34:{},35:{}};seen=set()
    for r in hits[0][1:]:
        if len(r)!=3 or not re.fullmatch(r'[A-Za-z]{3}-\d{2}',r[0]):continue
        k=dt.datetime.strptime(r[0],'%b-%y').strftime('%Y-%m')
        if k<'2025-04':continue
        check(k not in seen and k<=TODAY.strftime('%Y-%m'),'duplicate/future month');seen.add(k)
        for i,col in ((34,2),(35,1)):
            n=float(r[col]);check(math.isfinite(n),'invalid rate');b[i][k]=n
    out=[]
    for i in (34,35):
        x=d['macro']['AUD'][i];check(('AUD',x['label']) not in a and x['unit']=='% YoY' and x['frequency']=='monthly' and x['source_url']==ABS_CPI,'local identity')
        old,_=local(x);row=dict(currency='AUD',index=i,id=x['source_series_id'],label=x['label'],source_url=end,source_sha256=digest(raw),frequency_break='2025-04',automatic_publication=False)
        row.update(comparison(old,b[i],{},True));out.append(row)
    return out
def statsnz(d,a,i):
    sid,u,title=NZ[i];x=d['macro']['NZD'][i]
    check(('NZD',x['label']) not in a and x['source_series_id']==sid,'local identity')
    row=dict(currency='NZD',index=i,id=sid,label=x['label'],automatic_publication=False)
    try:
        raw,end=fetch(u,'www.stats.govt.nz');s=BeautifulSoup(raw,'html.parser')
        links=set()
        for v in s.find_all('a',href=True):
            uri=urljoin(end,v['href']);p=urlparse(uri)
            if p.scheme=='https' and p.hostname=='www.stats.govt.nz' and p.path.lower().endswith('.zip') and '/assets/uploads/' in p.path.lower() and 'september-2026' in p.path.lower():
                if title.split(':')[0].replace(' ','-') in p.path.lower():links.add(uri)
        row['archive_candidates']=sorted(links);check(len(links)==1,'missing or ambiguous official download')
        u=next(iter(links));raw,end=fetch(u,'www.stats.govt.nz');row.update(source_url=end,source_sha256=digest(raw))
        records=[];members=[]
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            check(sum(t.file_size for t in z.infolist())<=300_000_000 and len(set(z.namelist()))==len(z.namelist()),'archive expansion')
            for n in z.namelist():
                if not n.lower().endswith('.csv'):continue
                with z.open(n) as f:
                    rd=csv.DictReader(io.TextIOWrapper(f,encoding='utf-8-sig'))
                    if not rd.fieldnames or 'Series_reference' not in rd.fieldnames:continue
                    rec=[r for r in rd if r['Series_reference']==sid]
                    if rec:records.extend(rec);members.append(n)
        check(len(members)==1 and records,'exact series absent or duplicated')
        cols=['UNITS','Magnitude','Subject','Group']+['Series_title_'+str(j) for j in range(1,6)]
        row['native_metadata']={k:sorted({r.get(k,'') for r in records}) for k in cols}
        b={};flags={};seen=set()
        for v in records:
            t=re.fullmatch(r'(\d{4})\.(\d{2})',v['Period']);check(t,'period format')
            if x['frequency']=='quarterly':check(int(t[2]) in (3,6,9,12),'quarter boundary')
            k=date_key(t[1]+'-'+t[2],x['frequency'],False)
            check(k not in seen,'duplicate period');seen.add(k)
            if v.get('Suppressed') or v['Data_value'] in ('','..','-'):continue
            add(b,set(),k,v['Data_value'])
            if v.get('STATUS') not in ('','F'):flags[k]=v['STATUS']
        old,_=local(x);row.update(comparison(old,b,flags,False));row['unit_and_definition_review_required']=True
    except Exception as e:row.update(status='QUARANTINED',error=str(e),http_status=getattr(e,'code',None))
    return [row]
def ecb(d,a):
    out=[]
    for i,sids in [
        (7,['INW.Q.'+g+'.N.INWR.000000.4F0.GY.IX' for g in ('U2','I9','I10')]),
        (19,['YC.B.U2.EUR.4F.'+g+'.SV_C_YM.SR_30Y' for g in ('G_N_C','G_N_A')]),
        (20,['YC.B.U2.EUR.4F.'+g+'.SV_C_YM.SR_5Y' for g in ('G_N_C','G_N_A')])]:
        x=d['macro']['EUR'][i];check(('EUR',x['label']) not in a and x.get('engine_series_id'),'engine route')
        old,_=local(x);row=dict(currency='EUR',index=i,label=x['label'],automatic_publication=False,alternatives=[],source_identity_not_established=True)
        for sid in sids:
            r=dict(id=sid)
            try:
                ds,key=sid.split('.',1);u='https://data-api.ecb.europa.eu/service/data/'+ds+'/'+key+'?'+urlencode({'format':'csvdata','startPeriod':min(old)})
                raw,end=fetch(u,'data-api.ecb.europa.eu');rd=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
                check(rd.fieldnames and len(set(rd.fieldnames))==len(rd.fieldnames) and {'KEY','TIME_PERIOD','OBS_VALUE','OBS_STATUS'}<=set(rd.fieldnames),'ECB schema')
                conf='CONF_STATUS' if 'CONF_STATUS' in rd.fieldnames else 'OBS_CONF';check(conf in rd.fieldnames,'missing confidentiality field')
                b={};flags={};seen=set();titles=set();units=set()
                for v in rd:
                    check(v['KEY']==sid,'key mismatch');k=date_key(v['TIME_PERIOD'],x['frequency'],False)
                    add(b,seen,k,v['OBS_VALUE'])
                    if v['OBS_STATUS']!='A' or v[conf]!='F':flags[k]=[v['OBS_STATUS'],v[conf]]
                    if v.get('TITLE'):titles.add(v['TITLE'])
                    if v.get('UNIT'):units.add(v['UNIT'])
                r.update(comparison(old,b,flags,False));r.update(source_url=end,source_sha256=digest(raw),titles=sorted(titles),units=sorted(units))
            except Exception as e:
                r.update(status='QUARANTINED',error=str(e),http_status=getattr(e,'code',None))
            row['alternatives'].append(r)
            if r.get('http_status') in (403,429):break
        row['status']='SOURCE_IDENTITY_REVIEW'
        out.append(row)
        if row['alternatives'][-1].get('http_status') in (403,429):break
    return out
def main():
    name=sys.argv[1];d,a=load()
    if name=='abs':
        try:rows=abs_cpi(d,a)
        except Exception as e:rows=[dict(currency='AUD',index=i,status='QUARANTINED',error=str(e),automatic_publication=False) for i in (34,35)]
    elif name=='nz_building':rows=statsnz(d,a,17)
    elif name=='nz_wages':rows=statsnz(d,a,39)
    else:check(name=='ecb','group');rows=ecb(d,a)
    check(digest(Path('baseline.html').read_bytes())==BASELINE,'baseline changed')
    report=dict(summary=dict(Counter(r['status'] for r in rows)),observations_compared=sum(r.get('overlap',0) for r in rows),rows=rows,baseline_sha256=BASELINE,deployment=False)
    Path(name+'-p012a-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
    print(json.dumps([{**{k:r.get(k) for k in ('index','id','status','error','overlap','numeric_concordance','native_metadata','archive_candidates')},'alternatives':[{k:t.get(k) for k in ('id','status','error','overlap','numeric_concordance','titles','units')} for t in r.get('alternatives',[])]} for r in rows],ensure_ascii=False))
if __name__=='__main__':main()
