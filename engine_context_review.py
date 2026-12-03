"""P0.11w: inspect exact SECO, OECD and Stats NZ routes recovered from engine."""
import json,sys,io,zipfile,csv
from pathlib import Path
from urllib.parse import urlparse
from live_reconcile import load,check,digest,BASELINE
from engine_primary_review import fetch
from engine_swiss_japan_review import probe
SPECS={'seco':('CHF',19,'ks_i63_index_q:index:csa','scheduler.swissdatas.ch'),'oecd':('AUD',23,'DSD_STES@DF_CLI(4.1)/AUS.M.LI.IX._Z.AA.IX._Z.H','sdmx.oecd.org'),'statsnz':('NZD',1,'RTTQ.SF91KS','www.stats.govt.nz')}
def main():
    name=sys.argv[1];c,i,sid,host=SPECS[name];d,a=load();x=d['macro'][c][i]
    p=json.loads(Path('p011v_engine_residual_routes.json').read_text());check(p['engine_blob_sha']=='48d40ec9fe56c3a9a9b034d8a9d378d942eb967a','engine vintage')
    matches=[r for r in p['rows'] if r['currency']==c and r['engine_id']==x['engine_series_id'] and r['primary_id']==sid]
    check(len(matches)==1 and (c,x['label']) not in a,'identity mismatch');u=matches[0]['source_url'];check(urlparse(u).hostname==host,'host mismatch')
    row=dict(currency=c,index=i,id=sid,label=x['label'],local_count=len(x['dates']),automatic_publication=False,release_and_redistribution_verification_required=True)
    try:
        raw,end=fetch(u,host);row.update(source_sha256=digest(raw),acquisition_url=end)
        if name=='statsnz':
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                check(sum(v.file_size for v in z.infolist())<=180_000_000 and len(set(z.namelist()))==len(z.namelist()),'archive expansion or duplicate member')
                members=[]
                for v in z.infolist():
                    if v.filename.lower().endswith('.csv'):
                        with z.open(v) as f:
                            rd=csv.reader(io.TextIOWrapper(f,encoding='utf-8-sig',errors='strict'))
                            head=[r[:35] for _,r in zip(range(8),rd)]
                        members.append(dict(name=v.filename,bytes=v.file_size,preview=head))
                check(members,'no CSV members')
                row['schema']=dict(format='zip',members=members)
        else:row['schema']=probe(raw)
        row.update(status='ARCHIVE_SCHEMA_REVIEW',value_reconciliation_required=True)
    except Exception as e:row.update(status='QUARANTINED',error=str(e),http_status=getattr(e,'code',None))
    check(digest(Path('baseline.html').read_bytes())==BASELINE,'baseline changed')
    report=dict(summary={row['status']:1},observations_compared=0,rows=[row],baseline_sha256=BASELINE,deployment=False)
    Path(name+'-p011w-context.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2));print(json.dumps({k:v for k,v in row.items() if k!='schema'},ensure_ascii=False))
if __name__=='__main__':main()
