"""WDS pilot: four actual baseline vectors, recent-period comparison only."""
import datetime as dt, json, math, time
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.parse import urlparse
from urllib.error import HTTPError
from live_reconcile import load,history,check,digest,BASELINE,TODAY

PILOTS={803313:('16100047','raw',0),41690974:('18100004','yoy',0),52300158:('34100158','units',3),800450:('16100047','millions',3)}
HOST='www150.statcan.gc.ca'
def post(method,body):
    check(method in ('getSeriesInfoFromVector','getDataFromVectorsAndLatestNPeriods'),'invalid method')
    req=Request(f'https://{HOST}/t1/wds/rest/{method}',data=json.dumps(body).encode(),headers={'Content-Type':'application/json','Accept':'application/json'},method='POST')
    with urlopen(req,timeout=45) as r:
        u=urlparse(r.geturl());check(u.scheme=='https' and u.hostname==HOST,'redirect mismatch')
        raw=r.read(8_000_001);check(len(raw)<=8_000_000,'size limit')
    return json.loads(raw),digest(raw)
def one(payload,vid,table):
    check(isinstance(payload,list) and len(payload)==1,'response count')
    entry=payload[0];check(isinstance(entry,dict) and entry.get('status')=='SUCCESS','WDS status not SUCCESS: '+str(entry)[:300])
    x=entry['object'];check(isinstance(x,dict) and x.get('responseStatusCode')==0,'WDS response status: '+str(x)[:300])
    check(str(x.get('vectorId'))==str(vid),'vector mismatch')
    check(str(x.get('productId')) in (table,table+'01'),'product mismatch')
    return x
def coord(s):
    v=[int(x) for x in s.split('.')]
    while v and v[-1]==0:v.pop()
    return v
def pilot(d,aliases,vid,spec,request=post):
    table,mode,scale=spec
    matches=[]
    for x in d['macro']['CAD']:
        p=x.get('current_vintage_provenance')
        if not isinstance(p,dict):continue
        if p.get('dimension_key')=='v'+str(vid) and p.get('status')=='OFFICIAL_ARCHIVE_IMPORTED' and ('CAD',x['label']) not in aliases and table in (x.get('source_url') or ''):matches.append(x)
    check(len(matches)==1,'baseline identity ambiguous')
    x=matches[0];check(x['frequency']=='monthly','frequency mismatch')
    dim=x['current_vintage_provenance']['dimensions'];check(isinstance(dim,dict),'dimensions missing or invalid');a=history(x)
    result={'vector':vid,'table':table,'label':x['label'],'transform':mode,'scope':'latest 36 source periods; not full-history validation','overlap':0}
    try:
        payload,sha=request('getSeriesInfoFromVector',[{'vectorId':vid}]);m=one(payload,vid,table)
        check(m.get('scalarFactorCode')==scale and m.get('terminated')==0,'scalar or termination mismatch')
        if dim.get('UOM_ID'):check(str(m.get('memberUomCode'))==str(dim['UOM_ID']),'unit code mismatch')
        if dim.get('COORDINATE'):check(coord(m['coordinate'])==coord(dim['COORDINATE']),'coordinate mismatch')
        check(isinstance(m.get('SeriesTitleEn'),str) and dim['GEO'] in m['SeriesTitleEn'],'geography title mismatch')
        result.update(metadata=m,metadata_sha256=sha,metadata_complete_for_release=False)
        payload,sha=request('getDataFromVectorsAndLatestNPeriods',[{'vectorId':vid,'latestN':36}]);q=one(payload,vid,table)
        check(coord(q['coordinate'])==coord(m['coordinate']),'data coordinate mismatch')
        b={};flags={};seen=set()
        for v in q['vectorDataPoint']:
            k=v.get('refPerRaw') or v['refPer'];date=dt.date.fromisoformat(k);check(date<=TODAY and date.day==1,'period invalid');k=k[:7]
            check(k not in seen,'duplicate date');seen.add(k)
            check(v['frequencyCode']==m['frequencyCode'] and v['scalarFactorCode']==scale,'point metadata mismatch')
            check(v['securityLevelCode']==0,'restricted data point')
            release=dt.datetime.fromisoformat(v['releaseTime']);check(release.date()<=TODAY,'future release')
            if v.get('symbolCode',0) or v.get('statusCode',0):flags[k]=[v.get('symbolCode'),v.get('statusCode')]
            if v.get('statusCode') not in (0,3,4,5,6,7):continue
            val=v.get('value');check(val is not None and math.isfinite(float(val)),'invalid numeric point');b[k]=float(val)
        if mode=='yoy':
            b={k:100*(v/b[str(int(k[:4])-1)+k[4:]]-1) for k,v in b.items() if b.get(str(int(k[:4])-1)+k[4:]) not in (None,0)}
        elif mode=='units':b={k:v*1000 for k,v in b.items()}
        elif mode=='millions':b={k:v/1000 for k,v in b.items()}
        common=sorted(a.keys()&b.keys());check(len(common)>=5,'insufficient overlap')
        conflicts=[{'date':k,'local':a[k],'source':b[k]} for k in common if abs(a[k]-b[k])>1e-8]
        result.update(status='RECENT_CONFLICT_REVIEW' if conflicts else 'RECENT_OVERLAP_MATCH',overlap=len(common),conflicts=conflicts,source_latest=max(b),flags=flags,data_sha256=sha,remote_points=len(b))
    except Exception as e:result.update(status='QUARANTINED',error=str(e) or type(e).__name__)
    return result
def main():
    d,a=load();rows=[]
    for vid,spec in PILOTS.items():
        try:rows.append(pilot(d,a,vid,spec))
        except Exception as e:rows.append(dict(vector=vid,status='QUARANTINED',overlap=0,error=str(e),stage='LOCAL_MAPPING'))
        time.sleep(1)
    check(digest(Path('baseline.html').read_bytes())==BASELINE,'baseline changed')
    report=dict(rows=rows,baseline_sha256=BASELINE,deployment=False,full_history_certified=False)
    Path('statcan-wds-pilot.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps([{k:r.get(k) for k in ('vector','status','overlap','error')} for r in rows],indent=2))
if __name__=='__main__':main()
