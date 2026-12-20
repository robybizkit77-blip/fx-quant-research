"""Private continuity checkpoint loader. Never publishes or modifies an input.
Pinned run/artifact/ZIP/HTML fingerprints; local replay uses the same verifier.
"""
import argparse, io, json, os, re, urllib.request, urllib.parse, urllib.error, zipfile
from pathlib import Path
from validation.visual28_continuity_v1 import merge, sha, need, read, count, links

REPO='robybizkit77-blip/fx-quant-research'
# Acquisition evidence grows with each verified source cohort. Keep a finite
# compressed archive limit; HTML/receipt decompression and SHA checks stay unchanged.
MAX_ZIP=128_000_000
MAX_HTML=30_000_000
MAX_RECEIPT=8_000_000
SHA=re.compile(r'[a-f0-9]{64}')
RELEASE_TAG='visual28-checkpoint-20261208'
ASSET_NAME='visual28-verified-shadow-48165788115.zip'

class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        u=urllib.parse.urlparse(newurl)
        host=u.hostname or ''
        need(u.scheme=='https' and not u.username and not u.password and not u.port and (host in {'api.github.com','github.com','objects.githubusercontent.com','release-assets.githubusercontent.com'} or host.endswith('.blob.core.windows.net') or host.endswith('.actions.githubusercontent.com')),'unexpected artifact redirect')
        out=super().redirect_request(req,fp,code,msg,headers,newurl)
        if host!='api.github.com':
            out.remove_header('Authorization')
        return out

def acquire(run,artifact,zip_hash,token,release_tag=RELEASE_TAG,asset_name=ASSET_NAME):
    need(re.fullmatch(r'visual28-checkpoint-\d{8}(?:-\d+)?',release_tag) and asset_name=='visual28-verified-shadow-'+str(run)+'.zip','release pin')
    need(type(run)==int and run>0 and type(artifact)==int and artifact>0 and SHA.fullmatch(zip_hash),'invalid artifact pin')
    need(bool(token),'missing GitHub token')
    base='https://api.github.com/repos/'+REPO
    opener=urllib.request.build_opener(SafeRedirect())
    def get(path,limit,accept):
        req=urllib.request.Request(base+path,headers={'Accept':accept,'Authorization':'Bearer '+token,'User-Agent':'FX Quant Research private checkpoint','X-GitHub-Api-Version':'2022-11-28'})
        with opener.open(req,timeout=45) as res:
            raw=res.read(limit+1);need(res.status==200 and len(raw)<=limit,'artifact response size/status')
            return raw
    info=json.loads(get('',2_000_000,'application/vnd.github+json'))
    need(info.get('full_name')==REPO and type(info.get('private')) is bool,'repository identity')
    # A private, explicitly uploaded immutable release asset outlives Actions retention.
    # Missing release alone permits the exact pinned Actions artifact fallback.
    try:
        release=json.loads(get('/releases/tags/'+release_tag,2_000_000,'application/vnd.github+json'))
    except urllib.error.HTTPError as e:
        if e.code!=404:raise
        release=None
    if release is not None:
        need(release.get('tag_name')==release_tag and release.get('draft') is False,'checkpoint release identity')
        hits=[a for a in release.get('assets',[]) if a.get('name')==asset_name]
        need(len(hits)==1,'checkpoint release asset required')
        a=hits[0];aid=a.get('id');size=a.get('size')
        need(type(aid)==int and aid>0 and type(size)==int and 0<size<=MAX_ZIP and a.get('state')=='uploaded','checkpoint release asset metadata')
        raw=get('/releases/assets/'+str(aid),MAX_ZIP,'application/octet-stream')
        need(len(raw)==size and sha(raw)==zip_hash,'checkpoint release bytes/digest')
        return raw
    listing=json.loads(get('/actions/runs/'+str(run)+'/artifacts?per_page=100',2_000_000,'application/vnd.github+json'))
    hits=[a for a in listing.get('artifacts',[]) if a.get('id')==artifact]
    need(len(hits)==1,'artifact not found in pinned run')
    a=hits[0];need(a.get('expired') is False and a.get('name') in {'visual28-unpublished-shadow','visual28-continuity-checkpoint'} and a.get('digest')=='sha256:'+zip_hash and 0<a.get('size_in_bytes',0)<=MAX_ZIP,'artifact identity/expiry/digest')
    wr=a.get('workflow_run') or {};need(wr.get('id')==run and wr.get('head_branch')=='main','artifact run identity')
    raw=get('/actions/artifacts/'+str(artifact)+'/zip',MAX_ZIP,'application/vnd.github+json')
    need(len(raw)==a['size_in_bytes'] and sha(raw)==zip_hash,'archive bytes/digest')
    return raw

def checkpoint(raw,zip_hash,html_hash):
    need(SHA.fullmatch(zip_hash) and SHA.fullmatch(html_hash) and len(raw)<=MAX_ZIP and sha(raw)==zip_hash,'checkpoint archive digest')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist();need(len(names)==len(set(names)),'duplicate ZIP entries')
        need('visual28.html' in names and 'receipt.json' in names,'checkpoint ZIP members')
        need(0<z.getinfo('visual28.html').file_size<=MAX_HTML and 0<z.getinfo('receipt.json').file_size<=MAX_RECEIPT,'checkpoint ZIP member size')
        html=z.read('visual28.html');r=json.loads(z.read('receipt.json'))
    need(sha(html)==html_hash and r.get('candidate_sha256')==html_hash and r.get('publication') is False and r.get('shared_registry_passed')==46,'checkpoint receipt identity')
    need(r.get('status') in {'UNPUBLISHED_SHADOW','UNPUBLISHED_CONTINUITY_CANDIDATE'},'checkpoint state')
    d=read(html);need(sum(map(len,d['macro'].values()))==1240 and count(d)==r['observations_after'] and len(links(html,d))>0,'checkpoint inventory')
    return html,r

def load_lock(path):
    p=json.loads(path.read_text())
    need(set(p)=={'schema','repository','run','artifact','zip_sha256','html_sha256','release_tag','asset_name'},'checkpoint lock fields')
    need(p['schema']=='FXQ_PRIVATE_CHECKPOINT_V1' and p['repository']==REPO,'checkpoint lock identity')
    need(type(p['run'])==int and p['run']>0 and type(p['artifact'])==int and p['artifact']>0,'checkpoint run/artifact pin')
    need(SHA.fullmatch(p['zip_sha256']) and SHA.fullmatch(p['html_sha256']),'checkpoint digest pin')
    need(re.fullmatch(r'visual28-checkpoint-\d{8}(?:-\d+)?',p['release_tag']) and p['asset_name']=='visual28-verified-shadow-'+str(p['run'])+'.zip','checkpoint release pin')
    return p

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run',type=int);p.add_argument('--artifact',type=int);p.add_argument('--zip',type=Path)
    p.add_argument('--lock',type=Path);p.add_argument('--zip-sha');p.add_argument('--html-sha')
    p.add_argument('--output',type=Path,required=True);p.add_argument('--incoming',type=Path);p.add_argument('--archive-out',type=Path)
    a=p.parse_args();need(not a.output.exists(),'new checkpoint directory required')
    need(not any((x/'.git').exists() for x in a.output.resolve().parents),'output outside Git worktree')
    release_tag,asset_name=RELEASE_TAG,ASSET_NAME
    if a.lock:
        need(all(v is None for v in (a.run,a.artifact,a.zip_sha,a.html_sha)),'lock or explicit pins, not both')
        lock=load_lock(a.lock);a.zip_sha=lock['zip_sha256'];a.html_sha=lock['html_sha256'];release_tag=lock['release_tag'];asset_name=lock['asset_name']
        if not a.zip:a.run=lock['run'];a.artifact=lock['artifact']
    need(isinstance(a.zip_sha,str) and isinstance(a.html_sha,str) and SHA.fullmatch(a.zip_sha) and SHA.fullmatch(a.html_sha),'checkpoint digests required')
    if a.zip:
        need(a.run is None and a.artifact is None,'local or pinned remote, not both');raw=a.zip.read_bytes()
    else:
        raw=acquire(a.run,a.artifact,a.zip_sha,os.environ.get('GH_TOKEN',''),release_tag,asset_name)
    html,r=checkpoint(raw,a.zip_sha,a.html_sha)
    if a.incoming:
        b=(a.incoming/'visual28.html').read_bytes();receipt=json.loads((a.incoming/'receipt.json').read_text())
        # Incoming is the output of the authenticated source assembly in the same job.
        previous_receipt=r
        html,r=merge(html,b,receipt,a.html_sha,receipt['candidate_sha256'])
        from validation.visual28_chf_credit_persistence_v1 import apply_context
        r=apply_context(previous_receipt,receipt,r)
    if a.archive_out:
        need(not a.archive_out.exists() and not any((x/'.git').exists() for x in a.archive_out.resolve().parents),'new archive outside Git worktree')
        with a.archive_out.open('xb') as f:f.write(raw)
    a.output.mkdir();(a.output/'visual28.html').write_bytes(html);(a.output/'receipt.json').write_text(json.dumps(r,ensure_ascii=False,indent=2))
    print(json.dumps({'status':r['status'],'observations_after':r['observations_after'],'candidate_sha256':r['candidate_sha256'],'publication':False,'added':r.get('added',0)}))
if __name__=='__main__':main()
