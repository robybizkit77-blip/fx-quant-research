#!/usr/bin/env python3
"""Read-only upstream; build candidate only. No deployment, no source changes."""
import argparse, copy, datetime as dt, hashlib, json, math, os, re, tempfile
from pathlib import Path
from urllib.request import Request, urlopen

REPO='robybizkit77-blip/global-macro-fx-quant'
TAG='<script id="snapshot" type="application/json">'
CURRENCIES=('USD','EUR','GBP','JPY','CHF','CAD','AUD','NZD')
BASIS={'USD':'U.S. Department of the Treasury · Daily Par Yield Curve','EUR':'European Central Bank · AAA Svensson spot curve','GBP':'Bank of England · UK nominal government zero-coupon spot curve','JPY':'Japan Ministry of Finance · JGB Interest Rate'}

def sha(x): return hashlib.sha256(x).hexdigest()
def date(s): return dt.date.fromisoformat(s)
def require(condition,reason):
    if not condition: raise ValueError(reason)
def load_snapshot(h):
    require(h.count(TAG)==1,'snapshot tag not unique')
    a,b=h.split(TAG,1); raw,c=b.split('</script>',1)
    d=json.loads(raw); require(all(k in d for k in ('macro','rates','prices','ois','cot','liq','banks','cross')),'snapshot schema')
    return a,raw,c,d

def history(s, today):
    ds,vs=s['dates'],s['values']; require(len(ds)==len(vs)>0,'length mismatch/empty')
    require(ds==sorted(set(ds)),'dates unordered/duplicated')
    require(all(date(t)<=today for t in ds),'future date')
    require(all(type(v) in (float,int) and math.isfinite(v) and -20<=v<=30 for v in vs),'non-finite or implausible rate')
    require(s.get('last_date',ds[-1])==ds[-1] and abs(s.get('last_value',vs[-1])-vs[-1])<=1e-8,'last metadata mismatch')
    return dict(zip(ds,vs))

def merge(old,new,today):
    a,b=history(old,today),history(new,today)
    require(old['label']==new['label'],'instrument label mismatch')
    common=a.keys()&b.keys(); require(len(common)>=5,'insufficient overlap')
    require(all(abs(a[t]-b[t])<=1e-8 for t in common),'historical conflict')
    extra={t:v for t,v in b.items() if t not in a}; require(all(t>max(a) for t in extra),'historical backfill needs review')
    merged={**a,**extra}; ds=sorted(merged); out=copy.deepcopy(old)
    if extra: out.update(dates=ds,values=[merged[t] for t in ds],last_date=ds[-1],last_value=merged[ds[-1]])
    if extra and 'observation_count' in out: out['observation_count']=len(ds)
    return out, len(extra),len(common)

def refresh_summary(r, end, source):
    maps={k:dict(zip(r[k]['dates'],r[k]['values'])) for k in ('history2','history10')}; common=sorted(maps['history2'].keys()&maps['history10'].keys()); cutoff=date(end)-dt.timedelta(days=7)
    starts=[t for t in common if date(t)<=cutoff]; start=starts[-1] if starts and (cutoff-date(starts[-1])).days<=3 else None
    r.update(date=end,source=source,**{'2Y':maps['history2'][end],'10Y':maps['history10'][end]});r['curve_bp']=round(100*(r['10Y']-r['2Y']),1)
    for key,tenor in [('history2','2Y'),('history10','10Y')]:
        n=tenor[:-1]; v=maps[key];chg=round(100*(v[end]-v[start]),1) if start else None
        r['chg'+n+'_bp']=chg
        r['weekly'+n+'_validation']={'start_date':start,'start_value':v[start] if start else None,'end_date':end,'end_value':v[end],'change_bp':chg,'source':source,'note':'Latest common date at or before 7-calendar-day cutoff; max 3-day gap.'}
        for t in r.get('tenors',[]):
            if t['tenor']==tenor:t.update(value=v[end],date=end)
    x,y=r['chg2_bp'],r['chg10_bp']
    if x is None or y is None:r['curve_state']='Non valutabile'
    elif x*y>0:r['curve_state']=('Bear ' if x>0 else 'Bull ')+('steepening' if y>x else 'flattening' if y<x else 'stabile')
    else:r['curve_state']='Movimento misto'
    r['freshness_note']='Candidate: paired 2Y/10Y same-basis append through '+end+'; other tenors unchanged.'

def build(h,feed,today,receipt):
    a,raw,post,d=load_snapshot(h); original=copy.deepcopy(d)
    links=json.loads(re.search(r'const verifiedSharedSeries=(\[.*?\]);',post).group(1)); audit=[]; added=0
    for c in CURRENCIES:
        row={'currency':c,'baseline':d['rates'][c]['date'],'upstream':None,'added':0,'status':'REVIEW','reason':''}
        try:
            r=copy.deepcopy(d['rates'][c]); upstream=feed[c];row['upstream']=upstream['date']
            if c not in BASIS:
                row.update(status='MANUAL_REVIEW',reason='Basis/benchmark-roll approval pending; retain baseline');audit.append(row);continue
            require(r['source'].startswith(BASIS[c]) and upstream['source'].startswith(BASIS[c]),'source basis mismatch')
            require(upstream.get('quality')=='FULL_CURRENT_OFFICIAL','quality not admitted')
            require(date(upstream['date'])<=today,'future release')
            require(all(upstream[k]['last_date']==upstream['date'] for k in ('history2','history10')),'upstream tenors not aligned')
            merges={};counts=[];pending=[]
            for k in ('history2','history10'):
                merged,n,overlap=merge(r[k],upstream[k],today);merges[k]=merged;counts.append(n)
                for link in links:
                    if (link['section'],link['c'],link['k'])!=('rates',c,k):continue
                    matches=[(i,x) for i,x in enumerate(d['macro'][c]) if x['label']==link['label']];require(len(matches)==1,'macro alias ambiguous/missing')
                    i,x=matches[0]; candidate,_,_=merge(x,upstream[k],today); pending.append((i,candidate))
            require(merges['history2']['last_date']==merges['history10']['last_date'],'paired end dates mismatch')
            require(set(merges['history2']['dates'])-set(r['history2']['dates'])==set(merges['history10']['dates'])-set(r['history10']['dates']),'new observation dates differ')
            if not any(counts):row.update(status='PRESERVED',reason='No newer same-basis observation; no overwrite')
            else:
                r.update(merges);refresh_summary(r,r['history2']['last_date'],upstream['source']);r['sync_receipt_P09']=receipt
                for i,x in pending:d['macro'][c][i]=x
                d['rates'][c]=r;row.update(status='CANDIDATE_UPDATED',added=sum(counts),reason='Paired append; history protected');added+=sum(counts)
        except (KeyError,ValueError,TypeError,IndexError) as e:row.update(status='QUARANTINED',reason=str(e))
        audit.append(row)
    require(all(d[k]==original[k] for k in d if k not in ('rates','macro')),'unexpected mutation')
    require(sum(map(len,d['macro'].values()))==sum(map(len,original['macro'].values())),'macro count changed')
    if not added:return h,audit
    new=json.dumps(d,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('</','<\\/')
    return a+TAG+new+'</script>'+post,audit

def get(url):
    with urlopen(Request(url,headers={'User-Agent':'FXQuant-readonly-sync','Accept':'application/vnd.github+json'}),timeout=30) as r:
        b=r.read(30_000_001);require(len(b)<=30_000_000,'download exceeds bound');return b

def fetch():
    commit=os.environ.get('FXQUANT_UPSTREAM_COMMIT') or json.loads(get('https://api.github.com/repos/'+REPO+'/commits/main'))['sha']; require(re.fullmatch('[a-f0-9]{40}',commit),'invalid commit')
    base=f'https://raw.githubusercontent.com/{REPO}/{commit}/live_data/'
    manifest=json.loads(get(base+'manifest.v2.json'));require(manifest['schema']=='GMFQ_LIVE_DATA_MANIFEST_V2' and manifest['status']=='PASS' and not manifest['failures'],'manifest invalid')
    entries=[x for x in manifest['sections'] if x['key']=='NATIVE_RATES_DATA'];require(len(entries)==1,'rates entry missing/ambiguous');e=entries[0];require(e['direct_update_allowed'] and e['file']=='NATIVE_RATES_DATA.json','rates not approved by manifest')
    raw=get(base+'sections/NATIVE_RATES_DATA.json');require(len(raw)==e['bytes'] and sha(raw)==e['sha256'],'checksum mismatch')
    return json.loads(raw),{'commit':commit,'sha256':sha(raw),'url':base+'sections/NATIVE_RATES_DATA.json'}

def atomic(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        temp=Path(f.name);f.write(data);f.flush();os.fsync(f.fileno())
    try:os.replace(temp,path)
    finally:temp.unlink(missing_ok=True)

def inventory(h,today):
    _,_,_,d=load_snapshot(h)
    return {'macro_count':sum(map(len,d['macro'].values())),'fx_fixing':d['prices'][-1]['Date'],'cot':d['cot'].get('as_of'),'cross_asset':{k:v.get('date') for k,v in d['cross'].items()},'monetary_pricing':{c:{'as_of':x.get('as_of'),'status':x.get('status'),'source':x.get('source')} for c,x in d['ois']['currencies'].items()},'rates':{c:{'date':r['date'],'calendar_days_since_observation':(today-date(r['date'])).days} for c,r in d['rates'].items()}}

def main():
    p=argparse.ArgumentParser();p.add_argument('baseline',type=Path);p.add_argument('output',type=Path);args=p.parse_args();require(not args.output.exists(),'use new run directory');args.output.mkdir(parents=True)
    today=dt.datetime.now(dt.timezone.utc).date(); h=args.baseline.read_text(); report={'run_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'baseline_sha256':sha(h.encode()),'inventory':inventory(h,today),'deployment':False}
    try:
        feed,receipt=fetch();new,rows=build(h,feed,today,receipt);report.update(source=receipt,rates_audit=rows,status='CANDIDATE' if new!=h else 'NO_CHANGE_OR_QUARANTINE')
        if new!=h:atomic(args.output/'candidate.html',new.encode());report['candidate_sha256']=sha(new.encode())
    except Exception as e:report.update(status='UPSTREAM_OR_VALIDATION_FAILED',error=str(e));atomic(args.output/'report.json',json.dumps(report,indent=2,ensure_ascii=False).encode());raise
    atomic(args.output/'report.json',json.dumps(report,indent=2,ensure_ascii=False).encode())
if __name__=='__main__':main()
