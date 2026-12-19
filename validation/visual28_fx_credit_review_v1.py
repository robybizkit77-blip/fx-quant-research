"""Exact official credit inputs for the existing partial Forex diagnostic.
Separate from the immutable baseline fixture and from the full G8 gate.
Receipts reparse publisher bytes during persistence; no PIT certification.
"""
import argparse, base64, copy, csv, hashlib, io, json, math, re, struct
from datetime import date, datetime
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlparse
from zoneinfo import ZoneInfo
KEY='fx_credit_review_v1'
SCHEMA='FXQ_REVIEWED_CREDIT_DIAGNOSTIC_V1'
ECB_IDS=('BSI.M.U2.Y.U.A20T.A.I.U2.2250.Z01.A','BSI.M.U2.Y.U.A20T.A.I.U2.2240.Z01.A')
CAD_IDS=('v1231415625','v1231415688+v1231415692')
VECTORS={1231415625:(36100639,'Total credit liabilities of households','1.2.33.0.0.0.0.0.0.0'),
         1231415688:(36100640,'Non-mortgage loans','1.2.1.0.0.0.0.0.0.0'),
         1231415692:(36100640,'Mortgage loans','1.2.12.0.0.0.0.0.0.0')}
WDS='https://www150.statcan.gc.ca/t1/wds/rest/'
URLS={k:'https://data-api.ecb.europa.eu/service/data/BSI/'+i.removeprefix('BSI.')+'?startPeriod=2016-01&format=csvdata' for k,i in zip(('eur_hh','eur_nfc'),ECB_IDS)}
URLS.update(cad_data=WDS+'getDataFromVectorsAndLatestNPeriods',cad_meta=WDS+'getSeriesInfoFromVector')
def need(ok,msg):
    if not ok: raise ValueError(msg)
def sha(b): return hashlib.sha256(b).hexdigest()
def digest(x):return sha(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode())
def month(d):return int(d[:4])*12+int(d[5:7])
def validate_dates(ds,review):
    need(bool(ds) and all(re.fullmatch(r'\d{4}-(0[1-9]|1[0-2])',d) for d in ds),'monthly date identity')
    need(ds[-1]<=review[:7] and all(month(b)==month(a)+1 for a,b in zip(ds,ds[1:])),'monthly coverage')
def fingerprint(row):
    h=2166136261
    for d,v in zip(row['dates'],row['values']):
        for a in d.encode()+struct.pack('<d',v):h=((h^a)*16777619)&0xffffffff
    return f'{h:08x}'
def read_ecb(raw,ident,review):
    rows=list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))))
    need(all(r['KEY']==ident and r['FREQ']=='M' and r['ADJUSTMENT']=='Y' and r['UNIT']=='PCCH' and r['UNIT_MULT']=='0' and r['OBS_CONF']=='F' and r['OBS_STATUS'] in ('A','P') for r in rows),'ECB identity or flags')
    dates=[r['TIME_PERIOD'] for r in rows];validate_dates(dates,review)
    values=[float(r['OBS_VALUE']) for r in rows]
    need(all(math.isfinite(x) for x in values),'ECB nonfinite')
    return dates,values,[r['OBS_STATUS'] for r in rows]
def parse_statcan(raw,meta,review):
    def index(raw):
        rows=json.loads(raw)
        need(isinstance(rows,list) and len(rows)==3 and all(r['status']=='SUCCESS' and r['object']['responseStatusCode']==0 for r in rows),'WDS status')
        result={r['object']['vectorId']:r['object'] for r in rows}
        need(set(result)==set(VECTORS),'WDS inventory');return result
    data,metadata=index(raw),index(meta);maps={};releases={}
    for k,(pid,title,coordinate) in VECTORS.items():
        v=metadata[k];a=data[k]
        need(v['productId']==a['productId']==pid and v['coordinate']==a['coordinate']==coordinate
             and v['SeriesTitleEn']=='Canada;Seasonally adjusted data;'+title and v['scalarFactorCode']==6
             and v['frequencyCode']==6 and v['memberUomCode']==81 and v['terminated']==0,'WDS metadata')
        obs=a['vectorDataPoint']
        need(all(p['refPer']==p['refPerRaw'] and re.fullmatch(r'\d{4}-\d{2}-01',p['refPer'])
                 and p['frequencyCode']==6 and p['scalarFactorCode']==6 and p['symbolCode']==0
                 and p['statusCode']==0 and p['securityLevelCode']==0 and type(p['value']) in (int,float)
                 and math.isfinite(p['value']) and p['value']>0
                 and datetime.fromisoformat(p['releaseTime']).date()<=date.fromisoformat(review) for p in obs),'WDS observation identity')
        dates=[p['refPer'][:7] for p in obs];validate_dates(dates,review)
        maps[k]=dict(zip(dates,[p['value'] for p in obs]));releases[k]=max(p['releaseTime'] for p in obs)
    need(all(list(m)==list(maps[1231415625]) for m in maps.values()),'WDS periods differ')
    need(releases[1231415688]==releases[1231415692],'WDS business component vintages differ')
    dates=list(maps[1231415625])
    return [(dates,list(maps[1231415625].values()),None),(dates,[maps[1231415688][d]+maps[1231415692][d] for d in dates],None)],releases
def fetch(key):
    body=None
    if key=='cad_data':body=[{'vectorId':v,'latestN':1000} for v in VECTORS]
    if key=='cad_meta':body=[{'vectorId':v} for v in VECTORS]
    url=URLS[key];request=Request(url,data=json.dumps(body).encode() if body else None,headers={'User-Agent':'FX Quant Research official series acquisition','Accept':'application/json' if body else 'text/csv',**({'Content-Type':'application/json'} if body else {})})
    with urlopen(request,timeout=35) as response:
        need(response.status==200 and urlparse(response.url).scheme=='https' and urlparse(response.url).hostname==urlparse(url).hostname,'publisher response')
        raw=response.read(2_000_001);need(0<len(raw)<=2_000_000,'publisher bytes bound')
    return raw
def receipt_from_raw(raw,review):
    return {'schema':SCHEMA,'reviewed_as_of':review,'sources':{k:{'url':URLS[k],'sha256':sha(b),'base64':base64.b64encode(b).decode()} for k,b in raw.items()}}
def materialize(out,receipt):
    need(receipt.get('schema')==SCHEMA,'review receipt schema')
    review=receipt['reviewed_as_of'];need(date.fromisoformat(review).isoformat()==review,'review date')
    need(set(receipt['sources'])==set(URLS),'source inventory')
    raw={}
    for k,r in receipt['sources'].items():
        b=base64.b64decode(r['base64'],validate=True)
        need(0<len(b)<=2_000_000 and r['url']==URLS[k] and r['sha256']==sha(b),'official receipt digest')
        raw[k]=b
    eu=[read_ecb(raw[k],i,review) for k,i in zip(('eur_hh','eur_nfc'),ECB_IDS)]
    ca,releases=parse_statcan(raw['cad_data'],raw['cad_meta'],review)
    base=out['fxResearchInputs']
    need(base['schema']=='FXQR_ALT_MACRO_V13' and base['status']=='BASELINE_FIXTURE_ONLY','baseline identity')
    previous=base.get('reviewedCredit')
    if previous:
        need(previous['schema']==SCHEMA and previous['reviewed_as_of']<=review,'review date regression')
    rows={};summary=[]
    for c,ids,actual,sourcekeys in [('EUR',ECB_IDS,eu,('eur_hh','eur_nfc')),('CAD',CAD_IDS,ca,('cad_data','cad_data'))]:
        old_rows=(previous or base)[c]
        need(len(old_rows)==len(base[c])==2,'baseline row count')
        rows[c]=[]
        for i,(ident,(dates,values,flags),key) in enumerate(zip(ids,actual,sourcekeys)):
            old=old_rows[i];reference=base[c][i]
            need(old['source_series_id']==reference['source_series_id']==ident and old['unit']==reference['unit'] and old['frequency']==reference['frequency']=='monthly','row identity')
            need(dates[:len(old['dates'])]==old['dates'] and len(old['dates'])==len(old['values']),'coverage regression or gap')
            row=copy.deepcopy(reference);row.update(dates=dates,values=values,last_date=dates[-1],last_value=values[-1],observation_count=len(dates))
            if flags is not None:row['flags']=flags
            row['archive_sha256']=sha(raw[key]);row['series_sha256']=digest([dates,values,flags])
            row['source_sha256']=sha(raw[key]);row['fingerprint']=fingerprint(row)
            row['history_note']='Fonte ufficiale riconfermata '+review+'; vintage corrente non PIT. Solo ricerca Forex parziale.'
            changes=sum(a!=b for a,b in zip(old['values'],values));new=len(dates)-len(old['dates'])
            summary.append({'currency':c,'source':ident,'last':row['last_date'],'overlap':len(old['dates']),'revised':changes,'new':new})
            rows[c].append(row)
    vintage_digest=digest({c:[[x['dates'],x['values'],x.get('flags')] for x in rows[c]] for c in rows})
    archive=copy.deepcopy(previous.get('prior_vintages',[]) if previous else [])
    if previous and previous['vintage_sha256']!=vintage_digest:
        archive.append({k:copy.deepcopy(v) for k,v in previous.items() if k!='prior_vintages'})
    package={'schema':SCHEMA,'status':'PARTIAL_DIAGNOSTIC_ONLY','reviewed_as_of':review,'vintage_sha256':vintage_digest,'source_sha256':{k:sha(b) for k,b in raw.items()},'statcan_release':{str(k):v for k,v in releases.items()},**rows,'prior_vintages':archive}
    if previous and previous['reviewed_as_of']==review and previous['vintage_sha256']==vintage_digest:
        return previous,summary
    return package,summary
def apply(out,receipt):
    if receipt is None or receipt.get('status')=='UNAVAILABLE':
        return {'changed':0,'status':'NOT_REVIEWED','rows':[]}
    package,rows=materialize(out,receipt);previous=out['fxResearchInputs'].get('reviewedCredit')
    changed=int(previous!=package)
    if changed:out['fxResearchInputs']['reviewedCredit']=package
    return {'changed':changed,'status':'PARTIAL_DIAGNOSTIC_ONLY','reviewed_as_of':package['reviewed_as_of'],'rows':rows,'vintage_sha256':package['vintage_sha256']}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--current',type=Path,required=True);p.add_argument('--receipt',type=Path,required=True);a=p.parse_args()
    from validation.visual28_continuity_v1 import read
    review=datetime.now(ZoneInfo('Europe/Rome')).date().isoformat()
    try:
        evidence=receipt_from_raw({k:fetch(k) for k in URLS},review)
        report=apply(read(a.current.read_bytes()),evidence)
    except Exception as e:
        evidence={'status':'UNAVAILABLE','reason':str(e)[:250]};report={'status':'NOT_REVIEWED','reason':str(e)[:250]}
    r=json.loads(a.receipt.read_text());r[KEY]=evidence;a.receipt.write_text(json.dumps(r,ensure_ascii=False))
    print('FX_CREDIT_REVIEW',json.dumps(report,ensure_ascii=False))
if __name__=='__main__':main()
