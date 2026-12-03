"""P0.11n: exact additional RBA and OECD/FRED NZ routes; diagnostic only."""
import json,re,time,math,sys
from collections import Counter,defaultdict
from pathlib import Path
from urllib.parse import urlencode
from live_reconcile import load,history,compare,check,digest,BASELINE,TODAY,fred_parse,fetch as fred_fetch
from australia_live_reconcile import fetch,rba_unpack,frequency,key
RBA={17:['ARBAATAW'],18:['FXRTWI'],20:['FCMYGBAG2D'],21:['FCMYGBAG5D'],132:['FNFYBBB3M','FNFYA3M'],133:['FNFYBBB5M','FNFYA5M']}
NZ={2:'CPALTT01NZQ659N',8:'LRUNTTTTNZQ156S',31:'NAEXKP01NZQ657S',32:'NAEXKP01NZQ657S'}
def chain(b,base):
    ks=sorted(k for k in b if k>=base);check(ks and ks[0]==base,'missing base')
    out={base:100.0}
    from seco_esri_value_replay import shift
    for a,k in zip(ks,ks[1:]):
        check(shift(a,3)==k and b[k]>-100,'invalid chain growth');out[k]=out[a]*(1+b[k]/100)
    return out
def qshift(b):
    # FRED quarterly period begins in Jan/Apr/Jul/Oct; local end-month labels in these two series.
    from seco_esri_value_replay import shift
    check(all(int(k[5:7]) in (1,4,7,10) for k in b),'quarter convention')
    return {shift(k,2):v for k,v in b.items()}
def spread(a,b):
    return {k:round(100*(a[k]-b[k]),8) for k in a.keys()&b.keys()}
def rba_series(s,f):
    check(frequency(s['frequency'])==f,'frequency mismatch');b={};seen=set();flags={}
    for t,v in s['rows']:
        if v is None or str(v).strip() in ('','..','-','NA','N/A','TRAILING_FIELD_NOT_PROVIDED'):continue
        k=key(t,f);check(k not in seen,'duplicate period');seen.add(k)
        try:n=float(v)
        except (ValueError,TypeError):flags[k]=str(v);continue
        check(math.isfinite(n),'nonfinite observation');b[k]=n
    return b,flags
def main():
    name=sys.argv[1];check(name in ('rba','nz'),'unknown provider');d,aliases=load();c='AUD' if name=='rba' else 'NZD';spec=RBA if name=='rba' else NZ
    groups=defaultdict(list);out=[]
    for i,ids in spec.items():
        x=d['macro'][c][i];p=x.get('current_vintage_provenance') or {};r=x.get('external_sync_route') or {};u=x['source_url']
        check((c,x['label']) not in aliases and not x.get('proxy'),'alias or proxy')
        if name=='rba':
            check(re.fullmatch(r'https://www\.rba\.gov\.au/statistics/tables/csv/[a-z]\d+-data\.csv',u) and r['source_url']==u,'RBA route mismatch')
            if len(ids)==1:check(x['source_series_id']==r['source_series_id']==ids[0],'identity mismatch')
            else:check(p['source_series_ids']==ids and p['derived'] and x['unit']=='Punti base','spread provenance')
            groups[u].append((i,x,ids))
        else:
            check(x['source_series_id']==ids and u=='https://fred.stlouisfed.org/data/'+ids and x['frequency']=='quarterly','NZ identity mismatch')
            if i>=31:check(r['series_code']==ids and r['source_frequency']=='Quarterly','NZ growth provenance')
            groups[ids].append((i,x,[ids]))
    denied=False
    for u,g in groups.items():
        if denied:
            out.extend(dict(currency=c,index=i,status='SKIPPED_RATE_LIMIT_OR_DENIAL') for i,x,ids in g);continue
        try:
            if name=='rba':
                raw,end=fetch(u);p=rba_unpack(raw,{sid for i,x,ids in g for sid in ids})
            else:
                # Full native history first; one bounded retry only for a transient timeout.
                # Denials and rate limits propagate without retry.
                import socket
                from urllib.error import URLError
                end='https://fred.stlouisfed.org/graph/fredgraph.csv?'+urlencode({'id':u})
                try:raw=fred_fetch(end,'fred.stlouisfed.org')
                except (TimeoutError, socket.timeout, URLError) as exc:
                    if not isinstance(exc,(TimeoutError,socket.timeout)) and not isinstance(getattr(exc,'reason',None),(TimeoutError,socket.timeout)):raise
                    earliest=min(min(history(x)) for i,x,ids in g)
                    from seco_esri_value_replay import shift
                    start=shift(earliest,-3)+'-01'
                    end='https://fred.stlouisfed.org/graph/fredgraph.csv?'+urlencode({'id':u,'cosd':start})
                    raw=fred_fetch(end,'fred.stlouisfed.org')
                p=fred_parse(raw,u,'quarterly')
            sha=digest(raw)
        except Exception as e:
            out.extend(dict(currency=c,index=i,status='QUARANTINED',error=str(e),http_status=getattr(e,'code',None)) for i,x,ids in g)
            if getattr(e,'code',None) in (403,429):denied=True
            continue
        for i,x,ids in g:
            row=dict(currency=c,index=i,label=x['label'],ids=ids,source_sha256=sha,acquisition_url=end,automatic_publication=False)
            try:
                a=history(x)
                if name=='rba':
                    parts=[rba_series(p[sid],x['frequency']) for sid in ids]
                    meta=[{k:p[sid][k] for k in ('title','unit','type','frequency')} for sid in ids]
                    if len(ids)==2:
                        check(all('per cent' in str(m['unit']).lower() for m in meta),'spread native unit mismatch')
                        b=spread(parts[0][0],parts[1][0])
                    else:b=parts[0][0]
                    row.update(source_metadata=meta,source_flags=[v[1] for v in parts])
                else:b=qshift(p) if i in (2,8) else chain(p,'2005-01') if i==32 else p
                check(set(a)<=set(b),'incomplete local history')
                row.update(compare(x,b));row['numeric_status']=row['status'];row['metadata_and_release_verification_required']=True
                if row['status']!='REVISION_REVIEW':row.update(status='METADATA_REVIEW',proposed=[])
            except Exception as e:row.update(status='QUARANTINED',error=str(e) or type(e).__name__)
            out.append(row)
        time.sleep(2)
    check(len(out)==len(spec) and digest(Path('baseline.html').read_bytes())==BASELINE,'baseline changed')
    report=dict(summary=dict(Counter(r['status'] for r in out)),numeric_summary=dict(Counter(r.get('numeric_status','NOT_COMPARED') for r in out)),observations_compared=sum(r.get('overlap',0) for r in out),rows=out,baseline_sha256=BASELINE,deployment=False)
    Path(name+'-residual-review.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
    print(json.dumps([{'index':r['index'],'status':r['status'],'error':r.get('error')} for r in out]))
if __name__=='__main__':
    check(spread({'a':3.2},{'a':3.0,'b':2})=={'a':20},'spread test')
    check(chain({'2005-01':9,'2005-04':2},'2005-01')=={'2005-01':100,'2005-04':102},'chain test')
    check(qshift({'2020-01':1})=={'2020-03':1},'quarter label test')
    print('Residual selftests 3/3 PASS',flush=True)
    main()
