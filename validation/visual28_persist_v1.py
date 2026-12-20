"""Validate a successful private assembly and prepare an immutable checkpoint rotation.
No remote writes here: the manually selected persist job performs release and lock writes.
"""
import argparse, io, json, os, urllib.request, urllib.parse, zipfile
from datetime import datetime, timezone
from pathlib import Path
from validation.visual28_checkpoint_v1 import REPO, MAX_ZIP, MAX_HTML, MAX_RECEIPT, SHA, acquire, checkpoint, load_lock
from validation.visual28_continuity_v1 import merge, sha, need

# Source evidence embeds base64 publisher archives and reviewed ABS vintages.
# Retain a finite decompression budget independently of the checkpoint receipt.
# Verified run 49782836081 contained 193,650,492 bytes of authenticated
# acquisition evidence. Allow the expanded publisher cohort with a hard cap;
# compressed archive, HTML, duplicate-entry and byte-for-byte replay guards stay unchanged.
MAX_ACQUISITION_RECEIPT = 224_000_000


def verify_rotation(previous_zip, new_zip, lock, new_hash):
    previous, previous_receipt = checkpoint(previous_zip, lock['zip_sha256'], lock['html_sha256'])
    need(len(new_zip)<=MAX_ZIP and sha(new_zip)==new_hash,'incoming archive fingerprint')
    with zipfile.ZipFile(io.BytesIO(new_zip)) as z:
        names=z.namelist();need(len(names)==len(set(names)),'duplicate ZIP entries')
        def member(name,limit):
            info=z.getinfo(name)
            need(0<info.file_size<=limit,f'member size {name}: {info.file_size} bytes (limit {limit})')
            raw=z.read(info);need(len(raw)==info.file_size,'member size mismatch '+name);return raw
        incoming=member('acquisition_evidence/visual28.html',MAX_HTML)
        receipt=json.loads(member('acquisition_evidence/receipt.json',MAX_ACQUISITION_RECEIPT))
        result_receipt=json.loads(member('receipt.json',MAX_RECEIPT))
    new_html,result=checkpoint(new_zip,new_hash,result_receipt['candidate_sha256'])
    expected,report=merge(previous,incoming,receipt,lock['html_sha256'],receipt['candidate_sha256'])
    from validation.visual28_chf_credit_persistence_v1 import apply_context
    report=apply_context(previous_receipt,receipt,report)
    if new_html!=expected or result!=report:
        # Keep the byte-for-byte guard. Report only bounded metadata, never raw history.
        print("CONTINUITY_REPLAY_DIAGNOSTIC",json.dumps({"expected_html":sha(expected),"actual_html":sha(new_html),"different_report_keys":sorted(k for k in set(result)|set(report) if result.get(k)!=report.get(k)),"ecfin_actual":{k:v for k,v in (result.get("ecfin_batch") or {}).items() if k!="rows"},"ecfin_replayed":{k:v for k,v in (report.get("ecfin_batch") or {}).items() if k!="rows"}},sort_keys=True),flush=True)
    need(new_html==expected and result==report,'continuity replay differs')
    need(report['observations_after']>=report['observations_before'],'observation regression')
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--lock',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();need(not a.output.exists(),'new output directory required')
    need(os.environ.get('GITHUB_REPOSITORY')==REPO and os.environ.get('GITHUB_REF')=='refs/heads/main','repository/ref')
    run=int(os.environ['GITHUB_RUN_ID']);token=os.environ['GH_TOKEN'];lock=load_lock(a.lock)
    api='https://api.github.com/repos/'+REPO
    def get(path):
        req=urllib.request.Request(api+path,headers={'Accept':'application/vnd.github+json','Authorization':'Bearer '+token,'User-Agent':'FX Quant Research checkpoint rotation','X-GitHub-Api-Version':'2022-11-28'})
        with urllib.request.urlopen(req,timeout=30) as f:
            need(f.status==200 and urllib.parse.urlparse(f.url).hostname=='api.github.com','GitHub metadata response')
            raw=f.read(2_000_001);need(len(raw)<=2_000_000,'metadata limit');return json.loads(raw)
    info=get('');need(type(info.get('private')) is bool and info.get('full_name')==REPO,'repository identity')
    current=get('/git/ref/heads/main')['object']['sha'];need(current==os.environ['GITHUB_SHA'],'main moved since assembly')
    arts=get('/actions/runs/'+str(run)+'/artifacts?per_page=100')['artifacts'];hits=[x for x in arts if x.get('name')=='visual28-unpublished-shadow' and x.get('expired') is False]
    need(len(hits)==1,'unique current assembly artifact');artifact=hits[0];digest=artifact.get('digest','');need(digest.startswith('sha256:') and SHA.fullmatch(digest[7:]),'artifact digest')
    zh=digest[7:];tag='visual28-checkpoint-'+datetime.now(timezone.utc).strftime('%Y%m%d')+'-'+str(run);name='visual28-verified-shadow-'+str(run)+'.zip'
    old=acquire(lock['run'],lock['artifact'],lock['zip_sha256'],token,lock['release_tag'],lock['asset_name'])
    raw=acquire(run,artifact['id'],zh,token,tag,name);r=verify_rotation(old,raw,lock,zh)
    a.output.mkdir();(a.output/'report.json').write_text(json.dumps(r,ensure_ascii=False,indent=2))
    if r['added']==0 and r.get('ecfin_batch',{}).get('revised',0)==0 and not any(x['state']=='REVISED' for x in r['rows']) and r.get('fx_fixings',{}).get('added',0)==0 and r.get('dxy_fixings',{}).get('added',0)==0 and r.get('cross_fixings',{}).get('added',0)==0 and r.get('cross_fixings',{}).get('revised',0)==0 and r.get('cot_fixings',{}).get('added',0)==0 and r.get('asx_pricing',{}).get('added',0)==0 and r.get('policy_decisions',{}).get('added',0)==0 and r.get('fx_credit_review',{}).get('changed',0)==0 and r.get('chf_credit_context_result_v1',{}).get('changed',0)==0:
        print('NO_NEW_OBSERVATIONS: previous checkpoint retained');return
    next_lock=dict(lock,run=run,artifact=artifact['id'],zip_sha256=zh,html_sha256=r['candidate_sha256'],release_tag=tag,asset_name=name)
    (a.output/name).write_bytes(raw);(a.output/'next-lock.json').write_text(json.dumps(next_lock,indent=2)+'\n')
    print(json.dumps({'status':'VERIFIED_PRIVATE_ROTATION','added':r['added'],'observations_after':r['observations_after'],'release_tag':tag}))
if __name__=='__main__':main()
