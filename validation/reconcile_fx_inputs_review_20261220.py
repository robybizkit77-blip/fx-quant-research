"""Read-only evidence builder: official source comparison, no score activation."""
import csv, hashlib, json
from pathlib import Path
from math import isfinite
root=Path(__file__).parent
def read(n): return (root/n).read_bytes()
def sha(b): return hashlib.sha256(b).hexdigest()
raw=read("live.html"); text=raw.decode()
needle='"fxResearchInputs":'
old,_=json.JSONDecoder().raw_decode(text[text.index(needle)+len(needle):])
assert old['status']=='BASELINE_FIXTURE_ONLY'
report={'schema':'FXQ_ALT_MACRO_SOURCE_REVIEW_V1','status':'REVIEW_ONLY_NOT_ADMITTED','reviewed_as_of':'2026-12-20','production_html_sha256':sha(raw),'original_package':old,'source_receipts':{},'series':[]}
for row,n in zip(old['EUR'],['ecb-hh.raw','ecb-nfc.raw']):
    b=read(n); records=list(csv.DictReader(b.decode('utf-8-sig').splitlines()))
    assert all(r['KEY']==row['source_series_id'] and r['FREQ']=='M' and r['ADJUSTMENT']=='Y' and r['UNIT']=='PCCH' for r in records)
    actual={r['TIME_PERIOD']:float(r['OBS_VALUE']) for r in records}
    assert len(actual)==len(records)==130
    assert actual==dict(zip(row['dates'],row['values']))
    flags={r['TIME_PERIOD']:r['OBS_STATUS'] for r in records}
    report['series'].append({'currency':'EUR','source_id':row['source_series_id'],'last_observation':max(actual),'overlap':len(actual),'revision_count':0,'new_count':0,'source_sha256':sha(b),'source_flags':flags})
b=read('getDataFromVectorsAndLatestNPeriods.json')
m=read('getSeriesInfoFromVector.json')
report['source_receipts']={'wds_data_sha256':sha(b),'wds_metadata_sha256':sha(m),'wds_endpoint':'https://www150.statcan.gc.ca/t1/wds/rest/getDataFromVectorsAndLatestNPeriods','wds_metadata_endpoint':'https://www150.statcan.gc.ca/t1/wds/rest/getSeriesInfoFromVector','metadata':json.loads(m)}
meta={z['object']['vectorId']:z['object'] for z in json.loads(m) if z['status']=='SUCCESS'}
expected={1231415625:(36100639,'Total credit liabilities of households'),1231415688:(36100640,'Non-mortgage loans'),1231415692:(36100640,'Mortgage loans')}
assert set(meta)==set(expected)
for k,(pid,title) in expected.items():
    v=meta[k]
    assert v['productId']==pid and v['SeriesTitleEn']=='Canada;Seasonally adjusted data;'+title and v['scalarFactorCode']==6 and v['frequencyCode']==6 and v['memberUomCode']==81
maps={}
for z in json.loads(b):
    assert z['status']=='SUCCESS'
    v=z['object']; k=v['vectorId']; obs=v['vectorDataPoint']
    assert v['productId']==expected[k][0] and v['coordinate']==meta[k]['coordinate']
    assert all(p['scalarFactorCode']==6 and p['frequencyCode']==6 and p['symbolCode']==0 and p['securityLevelCode']==0 and isfinite(p['value']) for p in obs)
    maps[k]={p['refPer'][:7]:p['value'] for p in obs}
    assert len(maps[k])==len(obs)==442
assert set(maps)==set(expected) and all(set(x)==set(maps[1231415625]) for x in maps.values())
for row,actual in zip(old['CAD'],[maps[1231415625],{d:maps[1231415688][d]+maps[1231415692][d] for d in maps[1231415688]}]):
    prior=dict(zip(row['dates'],row['values']))
    assert set(prior)<set(actual) and set(actual)-set(prior)=={'2026-10'}
    changes=[{'date':d,'old':v,'new':actual[d]} for d,v in prior.items() if actual[d]!=v]
    assert len(changes)==81 and changes[0]['date']=='2020-01' and changes[-1]['date']=='2026-09'
    report['series'].append({'currency':'CAD','source_id':row['source_series_id'],'last_observation':max(actual),'overlap':len(prior),'revision_count':len(changes),'new_count':1,'revisions':changes,'new_observations':{'2026-10':actual['2026-10']},'release':'2026-12-18','candidate_values':actual})
report['note']='Preserves original package and exact revision deltas. Do not change asOf or activate scorer: separate common-rate timing and admission tests pending.'
out=root/'fx_alt_macro_source_review_20261220.json'
out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
print([(r['currency'],r['source_id'],r['overlap'],r['revision_count'],r['new_count']) for r in report['series']],out.stat().st_size)
