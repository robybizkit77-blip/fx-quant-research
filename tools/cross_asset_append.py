"""Read-only Cross-Asset append gate; verified source receipt ZIP -> candidate HTML.
No network or publication. Reject changes to historical observations; never substitute proxies.
"""
import argparse, csv, datetime as dt, hashlib, io, json, math, re, zipfile
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
IDS={'SP500':'SP500','NASDAQCOM':'NASDAQCOM','IG_OAS':'BAMLC0A0CM','HY_OAS':'BAMLH0A0HYM2','DJIA':'DJIA'}
OTHER={'VIX':'https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv','SX5E':'https://www.stoxx.com/document/Indices/Current/HistoricalData/h_3msx5e.txt'}
VIX_PRIMARY='https://cdn-api.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv'
def sha(x):return hashlib.sha256(x).hexdigest()
def require(ok,reason):
    if not ok:raise ValueError(reason)
def parse_source(key,url,raw,asof,metadata=None):
    text=raw.decode('utf-8-sig');rows={}
    def add(date,value):
        require(date not in rows,'duplicate period')
        require(dt.date.fromisoformat(date)<=asof,'future period')
        n=float(value);require(math.isfinite(n) and n>0,'nonpositive/nonfinite value');rows[date]=n
    if key=='VIX':
        require(url in (OTHER[key],VIX_PRIMARY),'source identity')
        reader=csv.DictReader(io.StringIO(text));require(reader.fieldnames==['DATE','OPEN','HIGH','LOW','CLOSE'],'Cboe columns')
        for r in reader:add(dt.datetime.strptime(r['DATE'],'%m/%d/%Y').date().isoformat(),r['CLOSE'])
    elif key=='SX5E':
        require(url==OTHER[key],'source identity')
        for line in text.splitlines():
            parts=line.strip().split(';')
            if not re.fullmatch(r'\d\d\.\d\d\.\d{4}',parts[0]):continue
            require(parts[1]=='SX5E','STOXX symbol');add(dt.datetime.strptime(parts[0],'%d.%m.%Y').date().isoformat(),parts[2])
    else:
        id=IDS[key];u=urlsplit(url);require(u.scheme=='https','FRED source scheme')
        if u.hostname=='api.stlouisfed.org':
            require(u.path=='/fred/series/observations' and parse_qs(u.query)=={'series_id':[id]},'FRED API identity')
            md=metadata['seriess'];require(len(md)==1 and md[0]['id']==id and md[0]['frequency_short']=='D' and md[0]['seasonal_adjustment_short']=='NSA','FRED metadata identity')
            unit='%' if key in ('IG_OAS','HY_OAS') else 'Index Feb 5, 1971=100' if key=='NASDAQCOM' else 'Index'
            require(md[0]['units_short']==unit,'FRED unit mismatch')
            d=json.loads(text);obs=d['observations'];require(d['units']=='lin' and d['output_type']==1 and d['offset']==0 and d['count']==len(obs),'FRED API response incomplete or transformed')
            for row in obs:
                if row['value']!='.':add(row['date'],row['value'])
        elif u.hostname=='fred.stlouisfed.org' and u.path=='/data/'+id+'.txt':
            require(re.search(r'^Series ID:\s*'+re.escape(id)+r'\s*$',text,re.M) is not None or re.search(r'^\s*DATE\s+'+re.escape(id)+r'\s*$',text,re.M) is not None,'FRED text series identity')
            for line in text.splitlines():
                m=re.fullmatch(r'\s*(\d{4}-\d{2}-\d{2})\s+([^\s]+)\s*',line)
                if m and m[2] not in ('.',''):add(m[1],m[2])
        else:
            require(u.hostname=='fred.stlouisfed.org' and u.path=='/graph/fredgraph.csv' and parse_qs(u.query).get('id')==[id],'FRED series ID')
            reader=csv.DictReader(io.StringIO(text));require(reader.fieldnames in [['observation_date',id],['DATE',id]],'FRED columns')
            for r in reader:
                if r[id] not in ('','.'):add(r[reader.fieldnames[0]],r[id])
    require(bool(rows),'empty observations');return rows

def run(src,receipt,dest,asof):
    require(src.resolve()!=dest.resolve(),'refuse in-place write');raw=src.read_bytes();s=raw.decode();m=re.search(r'(<script[^>]*id=[\'"]snapshot[\'"][^>]*>)(.*?)(</script>)',s,re.S);require(m is not None,'snapshot missing');d=json.loads(m[2]);before=json.loads(m[2]);audit=[]
    require(set(d['cross'])==set(IDS)|set(OTHER),'cross registry changed')
    with zipfile.ZipFile(receipt) as z:
        manifest=json.loads(z.read('manifest.json'));require(manifest['schema']=='FXQ_CROSS_REVIEW_V1' and manifest['publication'] is False,'receipt schema')
        recs=manifest['results'];require(len(recs)==7 and {x['key'] for x in recs}==set(d['cross']),'receipt registry')
        for r in recs:
            key=r['key'];old=d['cross'][key];a={'key':key,'state':'BLOCKED','added':0,'previous_date':old['date']}
            try:
                require(r['state']=='ACQUIRED_REVIEW_ONLY',r.get('reason','source blocked'));b=z.read(r['file']);require(sha(b)==r['sha256'] and len(b)==r['bytes'],'receipt checksum');
                metadata=None
                if urlsplit(r['url']).hostname=='api.stlouisfed.org':
                    require(r['series_id']==IDS[key],'receipt ID');mb=z.read(r['metadata_file']);require(sha(mb)==r['metadata_sha256'],'metadata checksum');metadata=json.loads(mb)
                rows=parse_source(key,r['url'],b,asof,metadata)
                oldrows=dict(old['history']);require(len(oldrows)==len(old['history']) and list(oldrows)==sorted(oldrows) and old['date']==max(oldrows) and old['value']==oldrows[old['date']],'baseline integrity');common=oldrows.keys()&rows.keys();conf=[x for x in common if abs(oldrows[x]-rows[x])>1e-8];missing=oldrows.keys()-common;rolling=key=='SX5E' and len(common)>=30 and all(x<min(rows) for x in missing);a.update(overlap=len(common),conflicts=len(conf),source_latest=max(rows),rolling_prefix_preserved=len(missing) if rolling else 0)
                require((not missing or rolling) and not conf,'overlap incomplete or revised');require(0<=(asof-dt.date.fromisoformat(max(rows))).days<=old['max_source_age_days'],'source too old');new=[[x,rows[x]] for x in sorted(rows) if x>old['date']];require(all(0<(dt.date.fromisoformat(y[0])-dt.date.fromisoformat(x[0])).days<=5 for x,y in zip([old['history'][-1]]+new,new)),'gap requires review')
                if new:
                    old['history'].extend(new);p,l=old['history'][-2:];old.update(date=l[0],previous_date=p[0],value=l[1],previous=p[1],change_1d_pct=round(100*(l[1]/p[1]-1),4),source_age_calendar_days=(asof-dt.date.fromisoformat(l[0])).days,source_receipt={'sha256':r['sha256'],'acquired_at':manifest['acquired_at'],'overlap':len(common),'source':r['url']});a.update(state='APPENDED',added=len(new),new_date=l[0])
                else:a['state']='NO_CHANGE'
            except Exception as e:a['reason']=str(e)
            audit.append(a)
    require(all(d[k]==v for k,v in before.items() if k!='cross'),'unrelated snapshot mutation')
    for k,v in before['cross'].items():require(d['cross'][k]['history'][:len(v['history'])]==v['history'],'history mutated')
    if d!=before:s=s[:m.start(2)]+json.dumps(d,ensure_ascii=False,separators=(',',':'))+s[m.end(2):]
    dest.write_bytes(s.encode());return {'baseline_sha256':sha(raw),'candidate_sha256':sha(dest.read_bytes()),'series':audit,'new_observations':sum(x['added'] for x in audit),'blocked':sum(x['state']=='BLOCKED' for x in audit),'publication':False}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('html',type=Path);p.add_argument('receipt',type=Path);p.add_argument('output',type=Path);p.add_argument('--as-of',required=True,type=dt.date.fromisoformat);a=p.parse_args();print(json.dumps(run(a.html,a.receipt,a.output,a.as_of),indent=2))
