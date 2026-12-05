"""Append-only CFTC Legacy G8 gate. Requires integrated HTML and verified official receipt ZIP.
No network calls, no publication. Preserves prior observations and all non-COT snapshot fields.
"""
import argparse, json, re, hashlib, zipfile, datetime as dt, pathlib, copy, statistics

def compact(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'))
def digest(x):return hashlib.sha256(x).hexdigest()
def read_const(s,k):
    start=s.index('const '+k+'=')+len('const '+k+'=')
    d,n=json.JSONDecoder().raw_decode(s[start:]);return d,start,start+n

def run(src,receipt,dest,asof):
    raw=src.read_bytes();s=raw.decode();m=re.search(r'(<script[^>]*id=[\'"]snapshot[\'"][^>]*>)(.*?)(</script>)',s,re.S);assert m
    d=json.loads(m[2]);before=copy.deepcopy(d);a,_,_=read_const(s,'cotArchive');old=copy.deepcopy(a);prior,_,_=read_const(s,'cotPrior')
    with zipfile.ZipFile(receipt) as z:
        rb=z.read('CFTC-legacy.json');manifest=json.loads(z.read('manifest.json'))
    assert manifest['schema']=='FXQ_COT_LEGACY_V1' and not manifest['publication'] and manifest['source'].startswith('https://publicreporting.cftc.gov/resource/6dca-aqww.json?') and digest(rb)==manifest['sha256']
    rows=json.loads(rb);assert len(rows)==manifest['rows'];lookup={};codes={c:v['market_code'] for c,v in d['cot']['currencies'].items()};assert len(codes)==8 and len(set(codes.values()))==8 and d['cot']['report_type']=='LEGACY_FUTURES_ONLY'
    for r in rows:
        k=r['cftc_contract_market_code'];date=r['report_date_as_yyyy_mm_dd'][:10];assert k in codes.values() and (k,date) not in lookup and dt.date.fromisoformat(date)<=asof
        l,sh,oi=(int(r[x]) for x in ('noncomm_positions_long_all','noncomm_positions_short_all','open_interest_all'));assert 0<=l<=oi and 0<=sh<=oi and oi>0
        lookup[k,date]=(l,sh,oi)
    results={};total=0;dates_new=None;dates_last=set();overlap=0
    for c,h in a.items():
        code=codes[c];old_dates=h['dates'][:];assert len(old_dates)>=104 and old_dates==sorted(set(old_dates));assert all(len(v)==len(old_dates) for v in h.values());dates=sorted(date for k,date in lookup if k==code)
        idx=dates.index(old_dates[0]);assert idx>0;l,sh,oi=lookup[code,dates[idx-1]];assert l-sh==prior[c]
        for i,date in enumerate(old_dates):
            l,sh,oi=lookup[code,date];assert (l,sh,l-sh)==(h['long'][i],h['short'][i],h['net'][i]) and abs(100*(l-sh)/oi-h['netoi'][i])<=.000501,(c,date,'historical discrepancy');overlap+=1
        prev=d['cot']['currencies'][c];assert prev['date']==old_dates[-1] and (prev['long'],prev['short'],prev['open_interest'])==lookup[code,old_dates[-1]]
        new_dates=[x for x in dates if x>old_dates[-1]]
        if dates_new is None:dates_new=new_dates
        assert dates_new==new_dates,'asynchronous G8 dates'
        preceding=dt.date.fromisoformat(old_dates[-1]);
        for date in new_dates:
            day=dt.date.fromisoformat(date);assert 1<=(day-preceding).days<=10,'weekly gap/holiday requires review';preceding=day
            l,sh,oi=lookup[code,date];n=l-sh;baseline=([prior[c]]+h['net'])[-104:];assert len(baseline)==104
            pct=round(100*sum(v<n for v in baseline)/104,6)
            for k,val in {'dates':date,'long':l,'short':sh,'net':n,'netoi':round(100*n/oi,3),'percentile':pct}.items():h[k].append(val)
            total+=1
        l,sh,oi=lookup[code,h['dates'][-1]];n=l-sh;date=h['dates'][-1];dates_last.add(date)
        if new_dates:prev.update(date=date,long=l,short=sh,net=n,open_interest=oi,source_url='https://publicreporting.cftc.gov/Commitments-of-Traders/Legacy-Futures-Only/6dca-aqww')
        for k,v in old[c].items():assert h[k][:len(v)]==v
        base=([prior[c]]+h['net'][:-1])[-104:];results[c]={'date':date,'net':n,'delta_1w':n-h['net'][-2],'p104':round(100*sum(v<n for v in base)/104,6),'z104':(n-statistics.mean(base))/statistics.stdev(base),'netoi':round(100*n/oi,3),'added':len(new_dates)}
    assert len(dates_last)==1;date=dates_last.pop();assert (asof-dt.date.fromisoformat(date)).days<=10,'CFTC source stale'
    if total:
        d['cot']['as_of']=date;d['cot']['source_receipt']={'source':manifest['source'],'sha256':manifest['sha256'],'acquired_at':manifest['acquired_at'],'rows':len(rows),'overlap':overlap,'added':total,'report_type':'LEGACY_FUTURES_ONLY','validation':'exact long/short/net, net/OI at stored precision, all 8 prior anchors'}
        assert all(d[k]==v for k,v in before.items() if k!='cot')
        s=s[:m.start(2)]+compact(d)+s[m.end(2):];_,i,j=read_const(s,'cotArchive');s=s[:i]+compact(a)+s[j:]
    dest.write_text(s,encoding='utf-8');return {'before_sha256':digest(raw),'after_sha256':digest(dest.read_bytes()),'source_sha256':manifest['sha256'],'historical_rows':overlap,'prior_anchors':8,'added':total,'as_of':date,'results':results,'publication':False}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('html',type=pathlib.Path);p.add_argument('receipt',type=pathlib.Path);p.add_argument('output',type=pathlib.Path);p.add_argument('--as-of',required=True,type=dt.date.fromisoformat);args=p.parse_args();print(json.dumps(run(args.html,args.receipt,args.output,args.as_of),indent=2))
