"""P0.11v: reconcile 48 residual engine route identities against protected baseline."""
import json,re
from pathlib import Path
from collections import Counter,defaultdict
from urllib.parse import urlparse
from live_reconcile import load,check,digest,BASELINE
def main():
    d,a=load();p=json.loads(Path('p011v_engine_residual_routes.json').read_text())
    check(p['engine_blob_sha']=='48d40ec9fe56c3a9a9b034d8a9d378d942eb967a' and len(p['rows'])==48,'engine provenance mismatch')
    lookup=defaultdict(list)
    for c,arr in d['macro'].items():
        for i,x in enumerate(arr):
            if x.get('engine_series_id') and (c,x['label']) not in a:
                lookup[c,x['engine_series_id']].append((i,x))
    out=[]
    for r in p['rows']:
        matches=lookup[r['currency'],r['engine_id']]
        check(len(matches)==1,'ambiguous baseline route '+r['engine_id'])
        i,x=matches[0]
        check('github.com/robybizkit77-blip/global-macro-fx-quant/' in x.get('source_url',''),'not engine route')
        row={**r,'index':i,'label':x['label'],'local_count':len(x['dates']),'local_unit':x['unit'],'local_frequency':x['frequency'],'automatic_publication':False,'value_reconciliation_required':True}
        if r['source_url']:
            u=urlparse(r['source_url']);check(u.scheme=='https' and u.hostname and not u.username and not u.password,'invalid route')
            row['host']=u.hostname
            row['access_previously_blocked']=u.hostname in ('www.bankofengland.co.uk','www150.statcan.gc.ca','rbnz.govt.nz','www.rbnz.govt.nz')
        if r['status']=='PRIMARY_ID_AND_URL_REVIEW':
            check(r['primary_id'] and r['source_url'] and r['provenance'],'incomplete primary provenance')
        out.append(row)
    check(len({(r['currency'],r['index']) for r in out})==48,'duplicate series')
    counts=dict(Counter(r['status'] for r in out))
    check(counts=={'PRIMARY_NOT_EXPOSED':15,'PRIMARY_ID_AND_URL_REVIEW':31,'TABLE_ONLY_REVIEW':2},'route count changed')
    check(digest(Path('baseline.html').read_bytes())==BASELINE,'baseline changed')
    report=dict(summary=counts,source_hosts=dict(Counter(r.get('host','not exposed') for r in out)),baseline_sha256=BASELINE,rows=out,observations_compared=0,deployment=False)
    Path('engine-residual-route-audit.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
if __name__=='__main__':main()
