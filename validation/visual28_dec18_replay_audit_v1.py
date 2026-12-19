import io,json,zipfile, pathlib
from decimal import Decimal
from validation.visual28_checkpoint_v1 import checkpoint
from validation.visual28_continuity_v1 import merge,read,sha,count,links
prior_sha='6b67499ffdd3b3952ce5a25a212304848b8d4d2d201ce4fd7b542903295d80dc'
prior,_=checkpoint(pathlib.Path('/tmp/prior.zip').read_bytes(),'191a893cdcd27baf765b418872295a7440f5d19849f339bfbb7552b1ea3f8bdd',prior_sha)
newraw=pathlib.Path('/tmp/latest.zip').read_bytes()
latest,_=checkpoint(newraw,'14e5bad3714c5c5285af9bd5f7da5ed74b511f9f61a9f8f3c88c55dd6d88e2e7','77706d48a5412fdc2a4559cb769a126a385623f7eefedc437da08a28ed28036b')
with zipfile.ZipFile(io.BytesIO(newraw)) as z:
    receipt=json.loads(z.read('acquisition_evidence/receipt.json'))
    incoming=z.read('acquisition_evidence/visual28.html')
result,report=merge(prior,incoming,receipt,prior_sha,receipt['candidate_sha256'])
a,b=read(latest),read(result)
targets={('USD',19),('AUD',6),('AUD',7),('AUD',90),('EUR',30),('EUR',15),('EUR',16),('CAD',14),('CAD',1),('NZD',0)}
def saved(obj,old):
    if isinstance(obj,dict):
        if obj.get('dates')==old['dates'] and obj.get('values')==old['values']:return True
        return any(saved(v,old) for v in obj.values())
    if isinstance(obj,list):return any(saved(v,old) for v in obj if isinstance(v,(dict,list)))
    return False
changed=set()
added=revised=0
errors=[]
for c,rows in a['macro'].items():
    for i,old in enumerate(rows):
        new=b['macro'][c][i]
        if old!=new:
            changed.add((c,i))
            previous=dict(zip(old['dates'],old['values']))
            current=dict(zip(new['dates'],new['values']))
            r=sum(Decimal(str(v))!=Decimal(str(current[d])) for d,v in previous.items() if d in current)
            n=len(set(current)-set(previous))
            preserved=saved(new.get('staging_update_receipt',{}),old)
            print(json.dumps(dict(country=c,index=i,label=old['label'],added=n,revised=r,preserved=preserved,last=new['last_date']),ensure_ascii=False))
            if not set(previous)<=set(current):errors.append((c,i,'lost dates'))
            if r and not preserved:errors.append((c,i,'missing original history'))
            added+=n;revised+=r
for k in ('fred_residual_us','abs_exact_residual','rba_residual','eurostat_core_residual','boc_boj_exact_residual','statsnz_gdp','ecb_financial_reviewed','ca_labour_final'):
    print(k,json.dumps(report[k],ensure_ascii=False)[:10000])
nonmacro=[k for k in a if k!='macro' and a[k]!=b[k]]
print(json.dumps(dict(changed=sorted(changed),missing=sorted(targets-changed),unexpected=sorted(changed-targets),added=added,revised=revised,observations=count(b),nonmacro=nonmacro,errors=errors,links=report['shared_registry_passed'])))
import copy
assert nonmacro==['liq']
expect=copy.deepcopy(a['liq'])
expect['CAD']['money']=b['liq']['CAD']['money']
assert expect==b['liq'] and saved(b['liq']['CAD']['money'].get('staging_update_receipt'),a['liq']['CAD']['money'])
assert changed==targets and not errors and added==14 and revised==1242 and report['shared_registry_passed']==46
