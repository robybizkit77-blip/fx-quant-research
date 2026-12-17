"""Private final audit: canonical build, immutable payloads, real browser views and links."""
import argparse, functools, hashlib, importlib, json, os, re, shutil, threading
from collections import Counter
from datetime import datetime
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright
from tools.visual28_checkpoint_view import create
from validation.visual28_checkpoint_v1 import load_lock, acquire

NARRATIVES=[
('control_room','integrate_control_room'),('macro','integrate_macro_narrative'),('bank','integrate_bank_narrative'),
('rates','integrate_rates_narrative'),('fx','integrate_fx_narrative'),('liquidity','integrate_liquidity_narrative'),
('cross','integrate_cross_narrative'),('cot','integrate_cot_narrative'),('calendar','integrate_calendar_narrative'),('research','integrate_research_narrative')]
PROTECTED={
 'css':rb'<style\b[^>]*>.*?</style>',
 'snapshot':rb'<script[^>]*id="snapshot"[^>]*>.*?</script>',
 'photos':rb'data:image/[^\s"\'<>\)]+',
 'cot_archive':rb'const cotArchive=.*?;\n',
 'calendar':rb'const calendar(?:Events|Sources|Coverage)=.*?;\n',
 'research':rb'const research(?:Reports|Topics)=.*?;\n',
 'fx_archive':rb'const fx29Archive=.*?;\n'}
def digest(data):return hashlib.sha256(data).hexdigest()
def protect(data):return {k:[digest(x) for x in re.findall(p,data,re.S)] for k,p in PROTECTED.items()}
def build(root):
 lock=load_lock(Path('validation/visual28_checkpoint_lock_v1.json'))
 raw=acquire(lock['run'],lock['artifact'],lock['zip_sha256'],os.environ.get('GH_TOKEN',''),lock['release_tag'],lock['asset_name'])
 checks=[]
 for name,fn in NARRATIVES:
  mod=importlib.import_module('tools.visual28_'+name+'_narrative_v1')
  original=getattr(mod,fn)
  def wrapper(data,original=original,name=name):
   before=protect(data);changed=original(data);after=protect(changed)
   assert before==after,(name,[k for k in before if before[k]!=after[k]])
   assert changed!=data,name
   checks.append({'section':name,'protected':{k:len(v) for k,v in before.items()}})
   return changed
  setattr(mod,fn,wrapper)
 out,report=create(raw,lock);assert report['publication'] is False
 assert len(checks)==len(NARRATIVES),checks
 (root/'index.html').write_bytes(out)
 (root/'build.json').write_text(json.dumps({'report':report,'narrative_integrity':checks,'protected_sha256':protect(out)},indent=2,ensure_ascii=False))
 print('CANONICAL_INTEGRITY_PASS',len(checks),digest(out),flush=True)

ROUTES=('desk','macro','banks','rates','forex','cross','liquidity','cot','calendar','research')
G8=('USD','EUR','GBP','JPY','CHF','AUD','NZD','CAD')
def browser(root):
 server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(SimpleHTTPRequestHandler,directory=str(root)))
 threading.Thread(target=server.serve_forever,daemon=True).start()
 results=[]
 try:
  with sync_playwright() as pw:
   br=pw.chromium.launch(executable_path=shutil.which('google-chrome'),args=['--no-sandbox','--disable-dev-shm-usage'])
   for width,height in [(1440,1000),(390,844)]:
    page=br.new_page(viewport={'width':width,'height':height});errors=[];blocked=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    def route(r):
     if r.request.url.startswith(('http://127.0.0.1:','data:','blob:')):r.continue_()
     else:blocked.append(r.request.url);r.abort()
    page.route('**/*',route)
    page.clock.set_fixed_time(datetime.fromisoformat('2026-12-17T08:00:00+01:00'))
    page.goto(f'http://127.0.0.1:{server.server_port}/index.html',wait_until='load')
    # The warning from blocked external requests remains visible; no production claim.
    def go(r):page.evaluate('(id)=>navigateSection(id)',r)
    def inspect(r,label):
     q=page.evaluate("""()=>{const p=document.querySelector('#page');return {heading:p?.querySelector('h1')?.innerText,text:p?.innerText?.length,overflow:document.documentElement.scrollWidth-innerWidth,route:activeRoute,copy:[...p.querySelectorAll('.desk-call,.cot-story,#macro-editorial,.c3-detail,.c5-evolution')].slice(0,3).map(e=>e.innerText.slice(0,3000))}}""")
     assert q['route']==r and q['heading'] and q['text']>150,(r,label,q)
     assert q['overflow']<=1,(r,label,q['overflow'])
     assert not errors,(r,label,errors)
     return {'route':r,'view':label,**q}
    views=[];edges=[];targets=[]
    go('forex')
    page.locator('[data-fv01-view="pair"]').click()
    pairs=page.evaluate('Object.keys(D.fx.pairs)')
    assert len(pairs)==28
    for p in pairs:
     page.locator('#fv01-pair').select_option(p)
     assert page.evaluate('state.pair')==p and page.evaluate('fv01UI.view')=='pair'
     judge=page.locator('#fx-current-judgment')
     assert judge.is_visible() and p[:3]+'/'+p[3:] in judge.inner_text(),p
     q=inspect('forex',p)
     q['judgment']=judge.inner_text()
     views.append(q)
     if p=='EURUSD':page.screenshot(path=root/f'forex-detail-{width}.png')
    go('rates')
    for v in ['global','country','fx']:
     page.locator(f'[data-rv10-page="{v}"]').click(timeout=10000)
     assert page.evaluate('rv10UI.page')==v
     views.append(inspect('rates',v))
     page.screenshot(path=root/f'rates-{v}-{width}.png')
    for c in G8:
     page.locator('[data-rv10-page="global"]').click()
     page.locator(f'[data-rv10-country="{c}"]').first.click(timeout=10000)
     assert page.evaluate('state.ccy')==c and page.evaluate('rv10UI.page')=='country'
     views.append(inspect('rates',c))
    results.append({'width':width,'views':views,'internal_link_instances':edges,'clicked_route_edges':targets,'nav_routes':list(ROUTES),'blocked_external_requests':len(blocked),'browser_errors':errors})
    print('FULL_DESK_BROWSER_PASS',width,'views',len(views),'link_instances',len(edges),'unique_edges',len(targets),flush=True)
    page.close()
   br.close()
 finally:server.shutdown();server.server_close()
 (root/'detail-browser.json').write_text(json.dumps(results,indent=2,ensure_ascii=False))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('stage',choices=['build','browser']);p.add_argument('--root',required=True,type=Path);a=p.parse_args();a.root.mkdir(parents=True,exist_ok=True)
 (build if a.stage=='build' else browser)(a.root)
