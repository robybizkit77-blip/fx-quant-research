"""P0.11c: RBA metadata review + ECB MIR exact-series validation. Never publish."""
import csv, io, json, math, re, sys, time
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import urlopen
from urllib.error import HTTPError
from live_reconcile import load,history,period,compare,check,digest,BASELINE,TODAY
from australia_live_reconcile import mapping,rba_unpack,fetch,frequency,norm,key

RBA_BASE='https://www.rba.gov.au/statistics/tables/csv/'
ECB_ID='MIR.M.U2.B.A2C.AM.R.A.2250.EUR.N'
ECB_URL='https://data-api.ecb.europa.eu/service/data/MIR/M.U2.B.A2C.AM.R.A.2250.EUR.N?startPeriod=2019-01&format=csvdata'
def rba_candidates(d,aliases):
    old={r['index'] for r in mapping(d,aliases) if r['provider']=='RBA'}
    rs=[]
    for i,x in enumerate(d['macro']['AUD']):
        if i in old or ('AUD',x['label']) in aliases or x.get('proxy'):continue
        u=x.get('source_url') or '';a=u.removeprefix(RBA_BASE)
        if u!=RBA_BASE+a or not re.fullmatch(r'[a-z]\d+(?:-\d+)?-data\.csv',a):continue
        p=x.get('current_vintage_provenance') or {};r=x.get('external_sync_route') or {}
        if not isinstance(p,dict) or not isinstance(r,dict) or p.get('derived'):continue
        ids=p.get('source_series_ids') or [p.get('source_series_id') or r.get('source_series_id')]
        if isinstance(ids,str):ids=[ids]
        if len(ids)!=1 or not isinstance(ids[0],str) or not re.fullmatch('[A-Z0-9]+',ids[0]):continue
        sid=ids[0];title=p.get('source_series_title') or p.get('source_title') or p.get('definition')
        sha=p.get('sha256');files=p.get('source_files') or []
        if not sha and len(files)==1 and files[0].get('file')==a:sha=files[0].get('sha256')
        if not title or not sha or not re.fullmatch('[a-f0-9]{64}',sha):continue
        if x['frequency'] not in ('monthly','quarterly','weekly','daily'):continue
        if x.get('source_series_id') and x['source_series_id']!=sid:continue
        if r.get('source_url') and r['source_url']!=u:continue
        rs.append(dict(index=i,label=x['label'],id=sid,url=u,title=title,frequency=x['frequency'],local_unit=x['unit'],stored_unit=p.get('source_unit'),stored_type=p.get('source_series_type'),prior_archive_sha256=sha))
    check(len(rs)==39 and len({(r['url'],r['id']) for r in rs})==39,'candidate population changed')
    return rs

def canonical_title(v):return norm(v).casefold()
TITLE_SUFFIXES={
    'DMAM1S':' – For series breaks see Series Breaks',
    'DMAM3S':' – For series breaks see Series Breaks',
    'DMAMMB':' – For series breaks see Series Breaks',
    **{i:': monthly, per cent; See notes for more details' for i in ('FNFYA3M','FNFYA5M','FNFYBBB3M','FNFYBBB5M')}
}
# Explicit old/new title pairs observed in official archive, keyed by immutable code.
# These aliases permit diagnostic comparison only; units and definitions remain review-only.
TITLE_PAIRS={
 'GCPIAGYP':('Consumer price index; All groups; Year-ended change (in per cent)','Year-ended inflation'),
 'GCPIOCPMTMYP':('Consumer price index; Trimmed mean excluding interest charges and tax changes of 1999–2000; Year-ended change (in per cent)','Year-ended trimmed mean inflation – excluding interest charges and tax changes'),
 'GCPITIYP':('Consumer price index; Tradables excluding tax changes of 1999–2000; Year-ended change (in per cent)','Year-ended tradables inflation – excluding tax changes'),
 'GCPINTIYP':('Consumer price index; Non-tradables excluding interest charges and tax changes of 1999–2000; Year-ended change (in per cent)','Year-ended non-tradables inflation – excluding interest charges and tax changes'),
 'GCPIOCPMWMYP':('Consumer price index; Weighted median excluding interest charges and tax changes of 1999–2000; Year-ended change (in per cent)','Year-ended weighted median inflation – excluding interest charges and tax changes'),
 'GCPIAGSAQP':('Consumer price index; All groups; Quarterly change (in per cent)','Quarterly inflation'),
 'GCPIOCPMTMQP':('Consumer price index; Trimmed mean excluding interest charges and tax changes of 1999–2000; Quarterly change (in per cent)','Quarterly trimmed mean inflation – excluding interest charges and tax changes'),
 'GICWMICS':('Westpac-Melbourne Institute consumer sentiment index','Consumer sentiment'),
 'GISPSNBA':('Private non-residential building approvals; Current price','Private non-residential building approvals'),
 'GNFULCYP':('Non-farm nominal unit labour costs; Year-ended change (in per cent)','Year-ended non-farm unit labour costs growth'),
 'GNFAEYP':('Non-farm average earnings per hour; Year-ended change (in per cent)','Year-ended non-farm average earnings per hour growth'),
 'GNFPROSQP':('Non-farm labour productivity per hour; Year-ended change (in per cent)','Year-ended non-farm labour productivity per hour growth'),
 'GNFPROSQI':('Non-farm labour productivity per hour; Index','Non-farm labour productivity per hour'),
 'GRCPAIAD':('Index of commodity prices; All items; A
    if canonical_title(old)==canonical_title(new):return True
    suffix=TITLE_SUFFIXES.get(r['id'])
    return bool(suffix and canonical_title(old)==canonical_title(new+suffix))
def normalized_history(x):
    # Explicit, unambiguous DD/MM/YYYY local dates only; preserve baseline bytes.
    f=x['frequency'];ds=x['dates']
    if all(re.fullmatch(r'\d{2}/\d{2}/\d{4}',t) for t in ds):
        check(f in ('monthly','quarterly'),'legacy format not approved for frequency')
        import datetime as dt
        normalized=[dt.datetime.strptime(t,'%d/%m/%Y').strftime('%Y-%m') for t in ds]
        check(x['last_date']==ds[-1],'local last date mismatch')
        z={**x,'dates':normalized,'last_date':normalized[-1]}
        history(z)
        return z
    history(x);return x
def rba_review(x,r,p):
    check(frequency(p['frequency'])==r['frequency'],'frequency mismatch')
    check(title_matches(r,p),'source title mismatch')
    if r['stored_unit']:check(canonical_title(p['unit'])==canonical_title(r['stored_unit']),'source unit mismatch')
    if r['stored_type']:check(canonical_title(p['type'])==canonical_title(r['stored_type']),'source type mismatch')
    # No guessed unit conversions or rounding. Raw comparison is diagnostic only.
    original=x;x=normalized_history(x);a=history(x);b={};seen=set();flags={}
    for t,v in p['rows']:
        if v is None or str(v).strip() in ('','..','-','NA','N/A'):continue
        k=key(t,r['frequency']);check(k not in seen,'duplicate observation');seen.add(k)
        try:n=float(v)
        except (ValueError,TypeError):flags[k]=str(v);continue
        check(math.isfinite(n),'nonfinite observation');b[k]=n
    check(b and set(a)<=set(b),'incomplete local coverage')
    out=compare(x,b);out['raw_value_comparison_status']=out['status'];out['local_date_normalization']=x is not original;out['title_note_suffix_removed']=canonical_title(r['title'])!=canonical_title(p['title'])
    out.update(status='METADATA_REVIEW',proposed=[],source_flags=flags,
        source_unit=p['unit'],source_type=p['type'],source_title=p['title'],
        unit_transform_verification_required=True,release_verification_required=True,
        commercial_redistribution_verification_required=True,automatic_publication=False)
    return out

def rba(d,aliases):
    rs=rba_candidates(d,aliases);groups=defaultdict(list);out=[];blocked=False
    for r in rs:groups[r['url']].append(r)
    print('RBA additional candidates:',len(rs),'archives:',len(groups),flush=True)
    for u,g in sorted(groups.items()):
        if blocked:
            out.extend({**r,'status':'SKIPPED_RATE_LIMIT_OR_DENIAL'} for r in g);continue
        try:raw,url=fetch(u);parsed=rba_unpack(raw,{r['id'] for r in g})
        except Exception as e:
            out.extend({**r,'status':'QUARANTINED','error':str(e),'http_status':getattr(e,'code',None)} for r in g)
            if isinstance(e,HTTPError) and e.code in (403,429):blocked=True
            continue
        for r in g:
            row={**r,'source_sha256':digest(raw),'acquisition_url':url}
            try:
                check(r['id'] in parsed,'exact series absent');p=parsed[r['id']]
                row['source_metadata']={k:p[k] for k in ('title','unit','type','frequency')}
                row.update(rba_review(d['macro']['AUD'][r['index']],r,p))
            except Exception as e:row.update(status='QUARANTINED',error=str(e) or type(e).__name__)
            out.append(row)
        time.sleep(2)
    return out

def ecb_parse(raw):
    reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    dims=['FREQ','REF_AREA','BS_REP_SECTOR','BS_ITEM','MATURITY_NOT_IRRELEVANT','DATA_TYPE','AMOUNT_CAT','BS_COUNT_SECTOR','CURRENCY_TRANS','BS_SUFFIX']
    expected=ECB_ID.split('.')[1:]
    check(reader.fieldnames and len(set(reader.fieldnames))==len(reader.fieldnames) and all(k in reader.fieldnames for k in ('KEY','TIME_PERIOD','OBS_VALUE','OBS_STATUS','OBS_CONF')),'CSV schema mismatch')
    b={};flags={};units=set()
    for r in reader:
        check(None not in r and r['KEY']==ECB_ID,'ECB series mismatch')
        # Dimension column names may vary; the complete KEY is mandatory.
        for k,v in zip(dims,expected):
            if k in r:check(r[k]==v,'dimension mismatch: '+k)
        k=period(r['TIME_PERIOD'],'monthly');check(k not in b and k not in flags,'duplicate period')
        if r.get('UNIT'):units.add(r['UNIT'])
        if r['OBS_STATUS']!='A' or r['OBS_CONF']!='F' or not r['OBS_VALUE']:
            flags[k]=[r['OBS_STATUS'],r['OBS_CONF']];continue
        v=float(r['OBS_VALUE']);check(math.isfinite(v),'nonfinite observation');b[k]=v
    check(bool(b),'empty ECB data')
    return b,flags,sorted(units)
def ecb(d,aliases):
    x=d['macro']['EUR'][33];r=x['external_sync_route']
    check(('EUR',x['label']) not in aliases and r['source_series_id']==ECB_ID and x['source_url']==r['source_url']==ECB_URL and x['frequency']=='monthly' and x['unit']=='Percent per annum','ECB baseline mismatch')
    row=dict(index=33,label=x['label'],id=ECB_ID,automatic_publication=False)
    try:
        with urlopen(ECB_URL,timeout=40) as f:
            p=urlparse(f.geturl());check(p.scheme=='https' and p.hostname=='data-api.ecb.europa.eu','unexpected redirect')
            raw=f.read(4_000_001);check(len(raw)<=4_000_000,'download limit')
        b,flags,units=ecb_parse(raw);a=history(x);check(set(a)<=set(b),'incomplete local coverage')
        row.update(compare(x,b),source_sha256=digest(raw),source_url=ECB_URL,source_units=units,source_flags=flags)
        if flags:
            row['value_comparison_status']=row['status'];row.update(status='FLAG_REVIEW',proposed=[])
        row['unit_and_release_verification_required']=True
    except Exception as e:row.update(status='QUARANTINED',error=str(e) or type(e).__name__,http_status=getattr(e,'code',None))
    return [row]

def selftest():
    raw=('KEY,TIME_PERIOD,OBS_VALUE,OBS_STATUS,OBS_CONF\n'+ECB_ID+',2020-01,3.2,A,F\n').encode()
    b,f,u=ecb_parse(raw);check(b=={'2020-01':3.2} and not f,'valid MIR observation')
    b,f,u=ecb_parse(raw+(ECB_ID+',2020-02,4.2,P,F\n').encode());check(len(b)==1 and '2020-02' in f,'provisional observation quarantined')
    try:ecb_parse(raw.replace(ECB_ID.encode(),b'MIR.WRONG'))
    except ValueError:pass
    else:raise ValueError('wrong identity admitted')
    try:ecb_parse(raw+(ECB_ID+',2020-01,3.2,A,F\n').encode())
    except ValueError:pass
    else:raise ValueError('duplicate admitted')
    print('ECB parser selftests 4/4 PASS',flush=True)
    t={'id':'DMAM1S','title':'M1: Seasonally adjusted – For series breaks see Series Breaks'}
    check(title_matches(t,{'title':'M1: Seasonally adjusted'}),'explicit note suffix')
    check(not title_matches(t,{'title':'M3: Seasonally adjusted'}),'different aggregate rejected')
    check(not title_matches({**t,'id':'UNAPPROVED'}, {'title':'M1: Seasonally adjusted'}),'unapproved suffix rejected')
    x={'frequency':'monthly','dates':['31/01/2020','29/02/2020'],'values':[1,2],'last_date':'29/02/2020','last_value':2}
    z=normalized_history(x);check(z['dates']==['2020-01','2020-02'] and x['dates'][0]=='31/01/2020','legacy date normalization is nonmutating')
    try:normalized_history({**x,'dates':['01/01/2020','31/01/2020'],'last_date':'31/01/2020'})
    except ValueError:pass
    else:raise ValueError('duplicate monthly date admitted')
    for sid,(old,new) in TITLE_PAIRS.items():
        check(title_matches({'id':sid,'title':old},{'title':new}),'exact title pair')
        check(not title_matches({'id':sid,'title':old},{'title':new+' DIFFERENT'}),'wrong title pair rejected')
    print('RBA mapping selftests: 5 prior checks + 30 exact-pair checks PASS',flush=True)
def main():
    selftest();name=sys.argv[1];check(name in ('rba','ecb'),'unknown provider');d,a=load()
    rows={'rba':rba,'ecb':ecb}[name](d,a)
    check(len(rows)=={'rba':39,'ecb':1}[name] and digest(Path('baseline.html').read_bytes())==BASELINE,'result count or baseline mismatch')
    report=dict(provider=name,summary=dict(Counter(r['status'] for r in rows)),observations_compared=sum(r.get('overlap',0) for r in rows),baseline_sha256=BASELINE,rows=rows,deployment=False)
    Path(f'{name}-expanded-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
if __name__=='__main__':main()
,'Commodity prices – A
    if canonical_title(old)==canonical_title(new):return True
    suffix=TITLE_SUFFIXES.get(r['id'])
    return bool(suffix and canonical_title(old)==canonical_title(new+suffix))
def normalized_history(x):
    # Explicit, unambiguous DD/MM/YYYY local dates only; preserve baseline bytes.
    f=x['frequency'];ds=x['dates']
    if all(re.fullmatch(r'\d{2}/\d{2}/\d{4}',t) for t in ds):
        check(f in ('monthly','quarterly'),'legacy format not approved for frequency')
        import datetime as dt
        normalized=[dt.datetime.strptime(t,'%d/%m/%Y').strftime('%Y-%m') for t in ds]
        check(x['last_date']==ds[-1],'local last date mismatch')
        z={**x,'dates':normalized,'last_date':normalized[-1]}
        history(z)
        return z
    history(x);return x
def rba_review(x,r,p):
    check(frequency(p['frequency'])==r['frequency'],'frequency mismatch')
    check(title_matches(r,p),'source title mismatch')
    if r['stored_unit']:check(canonical_title(p['unit'])==canonical_title(r['stored_unit']),'source unit mismatch')
    if r['stored_type']:check(canonical_title(p['type'])==canonical_title(r['stored_type']),'source type mismatch')
    # No guessed unit conversions or rounding. Raw comparison is diagnostic only.
    original=x;x=normalized_history(x);a=history(x);b={};seen=set();flags={}
    for t,v in p['rows']:
        if v is None or str(v).strip() in ('','..','-','NA','N/A'):continue
        k=key(t,r['frequency']);check(k not in seen,'duplicate observation');seen.add(k)
        try:n=float(v)
        except (ValueError,TypeError):flags[k]=str(v);continue
        check(math.isfinite(n),'nonfinite observation');b[k]=n
    check(b and set(a)<=set(b),'incomplete local coverage')
    out=compare(x,b);out['raw_value_comparison_status']=out['status'];out['local_date_normalization']=x is not original;out['title_note_suffix_removed']=canonical_title(r['title'])!=canonical_title(p['title'])
    out.update(status='METADATA_REVIEW',proposed=[],source_flags=flags,
        source_unit=p['unit'],source_type=p['type'],source_title=p['title'],
        unit_transform_verification_required=True,release_verification_required=True,
        commercial_redistribution_verification_required=True,automatic_publication=False)
    return out

def rba(d,aliases):
    rs=rba_candidates(d,aliases);groups=defaultdict(list);out=[];blocked=False
    for r in rs:groups[r['url']].append(r)
    print('RBA additional candidates:',len(rs),'archives:',len(groups),flush=True)
    for u,g in sorted(groups.items()):
        if blocked:
            out.extend({**r,'status':'SKIPPED_RATE_LIMIT_OR_DENIAL'} for r in g);continue
        try:raw,url=fetch(u);parsed=rba_unpack(raw,{r['id'] for r in g})
        except Exception as e:
            out.extend({**r,'status':'QUARANTINED','error':str(e),'http_status':getattr(e,'code',None)} for r in g)
            if isinstance(e,HTTPError) and e.code in (403,429):blocked=True
            continue
        for r in g:
            row={**r,'source_sha256':digest(raw),'acquisition_url':url}
            try:
                check(r['id'] in parsed,'exact series absent');p=parsed[r['id']]
                row['source_metadata']={k:p[k] for k in ('title','unit','type','frequency')}
                row.update(rba_review(d['macro']['AUD'][r['index']],r,p))
            except Exception as e:row.update(status='QUARANTINED',error=str(e) or type(e).__name__)
            out.append(row)
        time.sleep(2)
    return out

def ecb_parse(raw):
    reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    dims=['FREQ','REF_AREA','BS_REP_SECTOR','BS_ITEM','MATURITY_NOT_IRRELEVANT','DATA_TYPE','AMOUNT_CAT','BS_COUNT_SECTOR','CURRENCY_TRANS','BS_SUFFIX']
    expected=ECB_ID.split('.')[1:]
    check(reader.fieldnames and len(set(reader.fieldnames))==len(reader.fieldnames) and all(k in reader.fieldnames for k in ('KEY','TIME_PERIOD','OBS_VALUE','OBS_STATUS','OBS_CONF')),'CSV schema mismatch')
    b={};flags={};units=set()
    for r in reader:
        check(None not in r and r['KEY']==ECB_ID,'ECB series mismatch')
        # Dimension column names may vary; the complete KEY is mandatory.
        for k,v in zip(dims,expected):
            if k in r:check(r[k]==v,'dimension mismatch: '+k)
        k=period(r['TIME_PERIOD'],'monthly');check(k not in b and k not in flags,'duplicate period')
        if r.get('UNIT'):units.add(r['UNIT'])
        if r['OBS_STATUS']!='A' or r['OBS_CONF']!='F' or not r['OBS_VALUE']:
            flags[k]=[r['OBS_STATUS'],r['OBS_CONF']];continue
        v=float(r['OBS_VALUE']);check(math.isfinite(v),'nonfinite observation');b[k]=v
    check(bool(b),'empty ECB data')
    return b,flags,sorted(units)
def ecb(d,aliases):
    x=d['macro']['EUR'][33];r=x['external_sync_route']
    check(('EUR',x['label']) not in aliases and r['source_series_id']==ECB_ID and x['source_url']==r['source_url']==ECB_URL and x['frequency']=='monthly' and x['unit']=='Percent per annum','ECB baseline mismatch')
    row=dict(index=33,label=x['label'],id=ECB_ID,automatic_publication=False)
    try:
        with urlopen(ECB_URL,timeout=40) as f:
            p=urlparse(f.geturl());check(p.scheme=='https' and p.hostname=='data-api.ecb.europa.eu','unexpected redirect')
            raw=f.read(4_000_001);check(len(raw)<=4_000_000,'download limit')
        b,flags,units=ecb_parse(raw);a=history(x);check(set(a)<=set(b),'incomplete local coverage')
        row.update(compare(x,b),source_sha256=digest(raw),source_url=ECB_URL,source_units=units,source_flags=flags)
        if flags:
            row['value_comparison_status']=row['status'];row.update(status='FLAG_REVIEW',proposed=[])
        row['unit_and_release_verification_required']=True
    except Exception as e:row.update(status='QUARANTINED',error=str(e) or type(e).__name__,http_status=getattr(e,'code',None))
    return [row]

def selftest():
    raw=('KEY,TIME_PERIOD,OBS_VALUE,OBS_STATUS,OBS_CONF\n'+ECB_ID+',2020-01,3.2,A,F\n').encode()
    b,f,u=ecb_parse(raw);check(b=={'2020-01':3.2} and not f,'valid MIR observation')
    b,f,u=ecb_parse(raw+(ECB_ID+',2020-02,4.2,P,F\n').encode());check(len(b)==1 and '2020-02' in f,'provisional observation quarantined')
    try:ecb_parse(raw.replace(ECB_ID.encode(),b'MIR.WRONG'))
    except ValueError:pass
    else:raise ValueError('wrong identity admitted')
    try:ecb_parse(raw+(ECB_ID+',2020-01,3.2,A,F\n').encode())
    except ValueError:pass
    else:raise ValueError('duplicate admitted')
    print('ECB parser selftests 4/4 PASS',flush=True)
    t={'id':'DMAM1S','title':'M1: Seasonally adjusted – For series breaks see Series Breaks'}
    check(title_matches(t,{'title':'M1: Seasonally adjusted'}),'explicit note suffix')
    check(not title_matches(t,{'title':'M3: Seasonally adjusted'}),'different aggregate rejected')
    check(not title_matches({**t,'id':'UNAPPROVED'}, {'title':'M1: Seasonally adjusted'}),'unapproved suffix rejected')
    x={'frequency':'monthly','dates':['31/01/2020','29/02/2020'],'values':[1,2],'last_date':'29/02/2020','last_value':2}
    z=normalized_history(x);check(z['dates']==['2020-01','2020-02'] and x['dates'][0]=='31/01/2020','legacy date normalization is nonmutating')
    try:normalized_history({**x,'dates':['01/01/2020','31/01/2020'],'last_date':'31/01/2020'})
    except ValueError:pass
    else:raise ValueError('duplicate monthly date admitted')
    print('RBA mapping selftests 5/5 PASS',flush=True)
def main():
    selftest();name=sys.argv[1];check(name in ('rba','ecb'),'unknown provider');d,a=load()
    rows={'rba':rba,'ecb':ecb}[name](d,a)
    check(len(rows)=={'rba':39,'ecb':1}[name] and digest(Path('baseline.html').read_bytes())==BASELINE,'result count or baseline mismatch')
    report=dict(provider=name,summary=dict(Counter(r['status'] for r in rows)),observations_compared=sum(r.get('overlap',0) for r in rows),baseline_sha256=BASELINE,rows=rows,deployment=False)
    Path(f'{name}-expanded-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
if __name__=='__main__':main()
),
 'GRCPAISDR':('Index of commodity prices; All items; SDR','Commodity prices – SDR')
}
def title_matches(r,p):
    old=r['title'];new=p['title']
    pair=TITLE_PAIRS.get(r['id'])
    if pair and tuple(map(canonical_title,pair))==(canonical_title(old),canonical_title(new)):return True
    if canonical_title(old)==canonical_title(new):return True
    suffix=TITLE_SUFFIXES.get(r['id'])
    return bool(suffix and canonical_title(old)==canonical_title(new+suffix))
def normalized_history(x):
    # Explicit, unambiguous DD/MM/YYYY local dates only; preserve baseline bytes.
    f=x['frequency'];ds=x['dates']
    if all(re.fullmatch(r'\d{2}/\d{2}/\d{4}',t) for t in ds):
        check(f in ('monthly','quarterly'),'legacy format not approved for frequency')
        import datetime as dt
        normalized=[dt.datetime.strptime(t,'%d/%m/%Y').strftime('%Y-%m') for t in ds]
        check(x['last_date']==ds[-1],'local last date mismatch')
        z={**x,'dates':normalized,'last_date':normalized[-1]}
        history(z)
        return z
    history(x);return x
def rba_review(x,r,p):
    check(frequency(p['frequency'])==r['frequency'],'frequency mismatch')
    check(title_matches(r,p),'source title mismatch')
    if r['stored_unit']:check(canonical_title(p['unit'])==canonical_title(r['stored_unit']),'source unit mismatch')
    if r['stored_type']:check(canonical_title(p['type'])==canonical_title(r['stored_type']),'source type mismatch')
    # No guessed unit conversions or rounding. Raw comparison is diagnostic only.
    original=x;x=normalized_history(x);a=history(x);b={};seen=set();flags={}
    for t,v in p['rows']:
        if v is None or str(v).strip() in ('','..','-','NA','N/A'):continue
        k=key(t,r['frequency']);check(k not in seen,'duplicate observation');seen.add(k)
        try:n=float(v)
        except (ValueError,TypeError):flags[k]=str(v);continue
        check(math.isfinite(n),'nonfinite observation');b[k]=n
    check(b and set(a)<=set(b),'incomplete local coverage')
    out=compare(x,b);out['raw_value_comparison_status']=out['status'];out['local_date_normalization']=x is not original;out['title_note_suffix_removed']=canonical_title(r['title'])!=canonical_title(p['title'])
    out.update(status='METADATA_REVIEW',proposed=[],source_flags=flags,
        source_unit=p['unit'],source_type=p['type'],source_title=p['title'],
        unit_transform_verification_required=True,release_verification_required=True,
        commercial_redistribution_verification_required=True,automatic_publication=False)
    return out

def rba(d,aliases):
    rs=rba_candidates(d,aliases);groups=defaultdict(list);out=[];blocked=False
    for r in rs:groups[r['url']].append(r)
    print('RBA additional candidates:',len(rs),'archives:',len(groups),flush=True)
    for u,g in sorted(groups.items()):
        if blocked:
            out.extend({**r,'status':'SKIPPED_RATE_LIMIT_OR_DENIAL'} for r in g);continue
        try:raw,url=fetch(u);parsed=rba_unpack(raw,{r['id'] for r in g})
        except Exception as e:
            out.extend({**r,'status':'QUARANTINED','error':str(e),'http_status':getattr(e,'code',None)} for r in g)
            if isinstance(e,HTTPError) and e.code in (403,429):blocked=True
            continue
        for r in g:
            row={**r,'source_sha256':digest(raw),'acquisition_url':url}
            try:
                check(r['id'] in parsed,'exact series absent');p=parsed[r['id']]
                row['source_metadata']={k:p[k] for k in ('title','unit','type','frequency')}
                row.update(rba_review(d['macro']['AUD'][r['index']],r,p))
            except Exception as e:row.update(status='QUARANTINED',error=str(e) or type(e).__name__)
            out.append(row)
        time.sleep(2)
    return out

def ecb_parse(raw):
    reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    dims=['FREQ','REF_AREA','BS_REP_SECTOR','BS_ITEM','MATURITY_NOT_IRRELEVANT','DATA_TYPE','AMOUNT_CAT','BS_COUNT_SECTOR','CURRENCY_TRANS','BS_SUFFIX']
    expected=ECB_ID.split('.')[1:]
    check(reader.fieldnames and len(set(reader.fieldnames))==len(reader.fieldnames) and all(k in reader.fieldnames for k in ('KEY','TIME_PERIOD','OBS_VALUE','OBS_STATUS','OBS_CONF')),'CSV schema mismatch')
    b={};flags={};units=set()
    for r in reader:
        check(None not in r and r['KEY']==ECB_ID,'ECB series mismatch')
        # Dimension column names may vary; the complete KEY is mandatory.
        for k,v in zip(dims,expected):
            if k in r:check(r[k]==v,'dimension mismatch: '+k)
        k=period(r['TIME_PERIOD'],'monthly');check(k not in b and k not in flags,'duplicate period')
        if r.get('UNIT'):units.add(r['UNIT'])
        if r['OBS_STATUS']!='A' or r['OBS_CONF']!='F' or not r['OBS_VALUE']:
            flags[k]=[r['OBS_STATUS'],r['OBS_CONF']];continue
        v=float(r['OBS_VALUE']);check(math.isfinite(v),'nonfinite observation');b[k]=v
    check(bool(b),'empty ECB data')
    return b,flags,sorted(units)
def ecb(d,aliases):
    x=d['macro']['EUR'][33];r=x['external_sync_route']
    check(('EUR',x['label']) not in aliases and r['source_series_id']==ECB_ID and x['source_url']==r['source_url']==ECB_URL and x['frequency']=='monthly' and x['unit']=='Percent per annum','ECB baseline mismatch')
    row=dict(index=33,label=x['label'],id=ECB_ID,automatic_publication=False)
    try:
        with urlopen(ECB_URL,timeout=40) as f:
            p=urlparse(f.geturl());check(p.scheme=='https' and p.hostname=='data-api.ecb.europa.eu','unexpected redirect')
            raw=f.read(4_000_001);check(len(raw)<=4_000_000,'download limit')
        b,flags,units=ecb_parse(raw);a=history(x);check(set(a)<=set(b),'incomplete local coverage')
        row.update(compare(x,b),source_sha256=digest(raw),source_url=ECB_URL,source_units=units,source_flags=flags)
        if flags:
            row['value_comparison_status']=row['status'];row.update(status='FLAG_REVIEW',proposed=[])
        row['unit_and_release_verification_required']=True
    except Exception as e:row.update(status='QUARANTINED',error=str(e) or type(e).__name__,http_status=getattr(e,'code',None))
    return [row]

def selftest():
    raw=('KEY,TIME_PERIOD,OBS_VALUE,OBS_STATUS,OBS_CONF\n'+ECB_ID+',2020-01,3.2,A,F\n').encode()
    b,f,u=ecb_parse(raw);check(b=={'2020-01':3.2} and not f,'valid MIR observation')
    b,f,u=ecb_parse(raw+(ECB_ID+',2020-02,4.2,P,F\n').encode());check(len(b)==1 and '2020-02' in f,'provisional observation quarantined')
    try:ecb_parse(raw.replace(ECB_ID.encode(),b'MIR.WRONG'))
    except ValueError:pass
    else:raise ValueError('wrong identity admitted')
    try:ecb_parse(raw+(ECB_ID+',2020-01,3.2,A,F\n').encode())
    except ValueError:pass
    else:raise ValueError('duplicate admitted')
    print('ECB parser selftests 4/4 PASS',flush=True)
    t={'id':'DMAM1S','title':'M1: Seasonally adjusted – For series breaks see Series Breaks'}
    check(title_matches(t,{'title':'M1: Seasonally adjusted'}),'explicit note suffix')
    check(not title_matches(t,{'title':'M3: Seasonally adjusted'}),'different aggregate rejected')
    check(not title_matches({**t,'id':'UNAPPROVED'}, {'title':'M1: Seasonally adjusted'}),'unapproved suffix rejected')
    x={'frequency':'monthly','dates':['31/01/2020','29/02/2020'],'values':[1,2],'last_date':'29/02/2020','last_value':2}
    z=normalized_history(x);check(z['dates']==['2020-01','2020-02'] and x['dates'][0]=='31/01/2020','legacy date normalization is nonmutating')
    try:normalized_history({**x,'dates':['01/01/2020','31/01/2020'],'last_date':'31/01/2020'})
    except ValueError:pass
    else:raise ValueError('duplicate monthly date admitted')
    print('RBA mapping selftests 5/5 PASS',flush=True)
def main():
    selftest();name=sys.argv[1];check(name in ('rba','ecb'),'unknown provider');d,a=load()
    rows={'rba':rba,'ecb':ecb}[name](d,a)
    check(len(rows)=={'rba':39,'ecb':1}[name] and digest(Path('baseline.html').read_bytes())==BASELINE,'result count or baseline mismatch')
    report=dict(provider=name,summary=dict(Counter(r['status'] for r in rows)),observations_compared=sum(r.get('overlap',0) for r in rows),baseline_sha256=BASELINE,rows=rows,deployment=False)
    Path(f'{name}-expanded-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
if __name__=='__main__':main()
