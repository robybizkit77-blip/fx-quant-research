"""Read-only Chromium check of nine historical photographs on both viewports."""
import argparse, functools, hashlib, json, re, shutil, threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote
from playwright.sync_api import sync_playwright

ROUTES = {
    'macro': '.m07.mv01>.mv-top', 'rates': '.rv10>header',
    'forex': '.fv01>header.mv-top', 'banks': '.hero-banks',
    'cross': '.hero-cross', 'liquidity': '.hero-liquidity',
    'cot': '.hero-cot', 'calendar': '.hero-calendar',
    'research': '.hero-research',
}
# The order in the canonical CSS is fixed.
ORDER = ('macro','cross','rates','forex','banks','liquidity','cot','calendar','research')

def check(path):
    # Existing immutable original photograph URIs, not generated substitutes.
    first = re.search(rb'<style>(.*?)</style>',path.read_bytes(),re.S).group(1)
    images = re.findall(rb'data:image/[^\s\)\"\'<>]+',first)
    assert len(images)==9
    expected = dict(zip(ORDER,images))
    handler=functools.partial(SimpleHTTPRequestHandler,directory=str(path.resolve().parent))
    server=ThreadingHTTPServer(('127.0.0.1',0),handler)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    results=[]
    try:
        url='http://127.0.0.1:'+str(server.server_port)+'/'+quote(path.name)
        exe=next((x for x in (shutil.which('google-chrome'),shutil.which('chromium'),shutil.which('chromium-browser')) if x),None)
        assert exe,'Chrome is unavailable'
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=exe,args=['--no-sandbox','--disable-dev-shm-usage'])
            for width,height in [(1440,1000),(390,844)]:
                page=browser.new_page(viewport={'width':width,'height':height})
                page.route('**/*',lambda r:r.continue_() if r.request.url.startswith(('http://127.0.0.1:','data:','blob:')) else r.abort())
                page.goto(url,wait_until='load')
                for route,selector in ROUTES.items():
                    page.evaluate('(id)=>navigateSection(id)',route)
                    loc=page.locator(selector).first
                    loc.wait_for()
                    info=loc.evaluate('''e=>{const s=getComputedStyle(e,'::before'),r=e.getBoundingClientRect();return {image:s.backgroundImage,position:s.backgroundPosition,content:s.content,w:r.width,h:r.height,overflow:document.documentElement.scrollWidth-innerWidth,heading:e.querySelector('h1')?.textContent}}''')
                    assert expected[route].decode() in info['image'],f'{width} {route}: historical photo absent'
                    assert info['content']!='none' and info['w']>0 and info['h']>0 and info['heading'],f'{width} {route}: invisible header'
                    assert '64%' in info['position'] if width==390 and route in ('macro','rates','forex') else True
                    results.append(dict(viewport=width,route=route,photo_sha256=hashlib.sha256(expected[route]).hexdigest(),height=round(info['h']),position=info['position'],overflow=info['overflow']))
                page.close()
            browser.close()
    finally:
        server.shutdown();server.server_close();thread.join()
    print('DARK_DESK_BROWSER_PASS '+json.dumps(results,ensure_ascii=False))
    return results

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--html',type=Path,required=True)
    check(p.parse_args().html)
