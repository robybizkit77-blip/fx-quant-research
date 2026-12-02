"""P0.10s: read-only ONS v1 API pilot, two exact CDIDs; respect server limits."""
import json,re,time
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.parse import urlencode,urlparse
from urllib.error import HTTPError
from ons_live_reconcile import candidates,reconcile,norm
from live_reconcile import load,check,digest,BASELINE

HOST='api.beta.ons.gov.uk'
PILOTS={'MGSX':'lms.csv','DKO8':'mm23.csv'}
def get(endpoint,params):
    check(endpoint in ('search','data'),'endpoint not admitted')
    url='https://'+HOST+'/v1/'+endpoint+'?'+urlencode(params)
    req=Request(url,headers={'Accept':'application/json','User-Agent':'FXQuantResearch/0.10s'})
    with urlopen(req,timeout=35) as r:
        u=urlparse(r.geturl());check(u.scheme=='https' and u.hostname==HOST,'unexpected redirect')
        raw=r.read(8_000_001);check(len(raw)<=8_000_000,'payload limit')
    return json.loads(raw),digest(raw)
def resolve(payload,r):
    check(isinstance(payload,dict) and isinstance(payload.get('items'),list),'invalid search schema')
    expected=r['archive'].removesuffix('.csv').lower()
    matches=[i for i in payload['items'] if str(i.get('cdid','')).upper()==r['cdid'] and str(i.get('dataset_id','')).lower()==expected]
    check(len(matches)==1,'missing or ambiguous exact CDID/dataset')
    item=matches[0];uri=item['uri']
    check(isinstance(uri,str) and re.fullmatch(r'/[A-Za-z0-9_/-]+',uri) and '/timeseries/' in uri,'unsafe series URI')
    return uri
def normalize(payload,r):
    desc=payload.get('description');check(isinstance(desc,dict),'missing description')
    check(str(desc.get('cdid','')).upper()==r['cdid'],'data CDID mismatch')
    check(str(desc.get('datasetId','')).lower()==r['archive'].removesuffix('.csv').lower(),'data dataset mismatch')
    check(norm(desc.get('title',''))==norm(r['source_title']),'source title changed')
    f=r['frequency'];key={'monthly':'months','quarterly':'quarters'}[f]
    check(isinstance(payload.get(key),list),'missing period array')
    remote={'title':desc['title'],'metadata':{'Unit':desc.get('unit',''),'PreUnit':desc.get('preUnit',''),'Release Date':desc.get('releaseDate','')[:10]},'monthly':{},'quarterly':{}}
    # API fields must identify the period unambiguously, never infer from order.
    for row in payload[key]:
        y=str(row.get('year',''))
        check(re.fullmatch(r'\d{4}',y),'invalid period year')
        if f=='monthly':
            mon=str(row.get('month','')).upper()[:3]
            months='JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split()
            check(mon in months,'invalid month');m=months.index(mon)+1
        else:
            q=str(row.get('quarter','')).upper().removeprefix('Q')
            check(q in '1234' and len(q)==1,'invalid quarter');m=(int(q)-1)*3+1
        k=f'{y}-{m:02}';check(k not in remote[f],'duplicate period')
        v=row.get('value');check(isinstance(v,(str,int,float)),'invalid value');remote[f][k]=str(v)
    return remote
def main():
    d,a=load();rs,_=candidates(d,a);rows=[];blocked=False
    for cdid,archive in PILOTS.items():
        matches=[r for r in rs if r['cdid']==cdid and r['archive']==archive]
        check(len(matches)==1,'pilot not unique in baseline')
        r=matches[0];row={'cdid':cdid,'archive':archive,'label':r['label'],'overlap':0}
        if blocked:
            rows.append({**row,'status':'SKIPPED_RATE_LIMIT_OR_DENIAL'});continue
        try:
            row['stage']='SEARCH';p,sha=get('search',{'content_type':'timeseries','cdids':cdid});row['search_sha256']=sha
            uri=resolve(p,r);row['uri']=uri
            time.sleep(2)
            row['stage']='DATA';p,sha=get('data',{'uri':uri});row['data_sha256']=sha
            row['stage']='RECONCILE';row.update(reconcile(d['macro'][r['currency']][r['index']],r,normalize(p,r)))
        except HTTPError as e:
            row.update(status='QUARANTINED',http_status=e.code,retry_after=e.headers.get('Retry-After'),error=str(e))
            if e.code in (403,429):blocked=True
        except Exception as e:row.update(status='QUARANTINED',error=str(e) or type(e).__name__)
        rows.append(row)
        if not blocked:time.sleep(2)
    check(digest(Path('baseline.html').read_bytes())==BASELINE,'baseline changed')
    report=dict(rows=rows,baseline_sha256=BASELINE,deployment=False)
    Path('ons-v1-pilot.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps([{k:r.get(k) for k in ('cdid','stage','status','overlap','http_status','retry_after','error')} for r in rows],indent=2))
if __name__=='__main__':main()
