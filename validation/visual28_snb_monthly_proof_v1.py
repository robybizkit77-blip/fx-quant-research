import copy,csv,io,json
from datetime import date
from pathlib import Path
from unittest.mock import patch
from validation import visual28_swiss_family_v1 as s
from validation import visual28_continuity_v1 as c
import argparse
parser=argparse.ArgumentParser()
parser.add_argument("--html",type=Path,required=True)
parser.add_argument("--official",action="store_true")
args=parser.parse_args()
raw=args.html.read_bytes(); a=s.snapshot(raw); registry=json.loads(s.SHARED_REGISTRY.search(raw).group(1)); linked=c.links(raw,a)
combined=copy.deepcopy(a)
for spec in s.SPECS[:3]:
 ident=spec[0]; i,x=next((i,r) for i,r in enumerate(a['macro']['CHF']) if r.get('engine_series_id')==ident)
 cube,dims,key,unit=s.PUBLIC_MONTHLY[ident];hist=s.uk_series(x,'M');last=max(hist);y,m=map(int,last.split('-'));nextm=f'{y+(m==12):04d}-{m%12+1:02d}'
 def example(extra=True,revision=False,missing=False,badmeta=False):
  values={**hist}
  if extra:values[nextm]=values[last]+1
  if revision:values[min(values)]+=5
  if missing:values.pop(min(values))
  j={'timeseries':[{'metadata':{'key':key if not badmeta else 'OTHER','frequency':'P1M','scale':'','unit':unit},'values':[{'date':d,'value':v} for d,v in values.items()]}]}
  out=io.StringIO();w=csv.writer(out,delimiter=';');w.writerow(['Date',*dims,'Value']);w.writerows([[d,*dims.values(),v] for d,v in values.items()])
  file={'json':json.dumps(j).encode(),'csv':out.getvalue().encode()}
  def get(url):
   b=file['json' if '/json/' in url else 'csv'];return b,s.sha(b)
  return get
 b=copy.deepcopy(a)
 with patch.object(s,'get',example()): report=s.public_monthly(b,raw,date(2026,12,20),spec)
 assert report['added']==1
 y=b['macro']['CHF'][i];assert c.reviewed_publisher('CHF',x,y)
 staged=c.reviewed_rate_update(raw,a,b,copy.deepcopy(a),'CHF',i,linked,registry);assert staged==b
 assert c.links(raw,b)==linked
 combined['macro']['CHF'][i]=copy.deepcopy(b['macro']['CHF'][i])
 if ident=="CH_BANK_CREDIT_CUSTOMERS_history_value":combined["liq"]["CHF"]["credit"]=copy.deepcopy(b["liq"]["CHF"]["credit"])
 tampered=copy.deepcopy(y);tampered['staging_update_receipt']['source_url']='https://example.invalid/'
 assert not c.reviewed_publisher('CHF',x,tampered)
 for kwargs in ({'revision':True},{'missing':True},{'badmeta':True}):
  b=copy.deepcopy(a)
  try:
   with patch.object(s,'get',example(**kwargs)):s.public_monthly(b,raw,date(2026,12,20),spec)
  except ValueError: pass
  else:raise AssertionError(kwargs)
  assert b==a
 print('SNB_SYNTHETIC_TAIL_PASS',ident,i,len(hist),nextm,report['added'])
 if args.official:
  b=copy.deepcopy(a)
  q=s.public_monthly(b,raw,date.today(),spec)
  assert q['direct_source_checked'] and q['official_overlap']==len(hist)
  assert c.links(raw,b)==linked
  print('SNB_LIVE_SOURCE_PASS',json.dumps(q,ensure_ascii=False))

marker=c.PAT.search(raw)
payload=json.dumps(combined,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace("<","\\u003c").encode()
incoming=raw[:marker.start(1)]+payload+raw[marker.end(1):]
receipt={'candidate_sha256':c.sha(incoming),'publication':False,'shared_registry_passed':46,'observations_after':c.count(combined)}
out,report=c.merge(raw,incoming,receipt,c.sha(raw),c.sha(incoming))
assert c.read(out)==combined and c.count(c.read(out))==c.count(a)+3
assert c.links(out,c.read(out))==linked and c.PAT.sub(b'',out)==c.PAT.sub(b'',raw)
print('SNB_FULL_CONTINUITY_PASS',report['shared_registry_passed'],report['observations_before'],report['observations_after'])
