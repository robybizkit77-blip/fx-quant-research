"""Read-only browser acceptance test of the two editorial pilot sections."""
import argparse
from pathlib import Path
import functools
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
import threading
from urllib.parse import quote
from playwright.sync_api import sync_playwright

def check(path):
    handler=functools.partial(SimpleHTTPRequestHandler,directory=str(path.resolve().parent))
    server=ThreadingHTTPServer(('127.0.0.1',0),handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        url='http://127.0.0.1:'+str(server.server_port)+'/'+quote(path.name)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=['--no-sandbox','--disable-dev-shm-usage'])
            for width,height in [(1440,1000),(390,844)]:
                page=browser.new_page(viewport={'width':width,'height':height})
                errors=[]
                page.on('pageerror',lambda error:errors.append(str(error)))
                page.route('**/*',lambda r:r.continue_() if r.request.url.startswith(('http://127.0.0.1:','data:','blob:')) else r.abort())
                page.goto(url+'#desk',wait_until='load')
                page.locator('.c2-open').wait_for()
                assert 'Il dollaro tiene' in page.locator('.c2-open h2').inner_text()
                assert '16/12/2026' in page.locator('.c2-open .c2-meta').inner_text()
                assert page.locator('.c2-open h2').evaluate('e=>getComputedStyle(e).fontFamily').startswith('Inter')
                countries=['USD','EUR','GBP','JPY','CHF','CAD','AUD','NZD']
                for c in countries:
                    page.evaluate("(c)=>{state.ccy=c;navigateSection('macro')}",c)
                    edition=page.evaluate("(c)=>fxqEditorialEditionV1.scope[c]",c)
                    assert page.locator('.mv02-title').inner_text()==edition['title']
                    assert edition['macro'] in page.locator('.mv02-copy').inner_text()
                    assert 'velocità normalizzata' not in page.locator('.mv02-copy').inner_text()
                    assert '16/12/2026' in page.locator('.mv-hero .fxq-edition-stamp').inner_text()
                    assert page.locator('.mv-top').evaluate("e=>getComputedStyle(e,'::before').backgroundImage").startswith('url("data:image/')
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
                    page.evaluate("()=>navigateSection('banks')")
                    bank=page.evaluate("(c)=>fxqEditorialEditionV1.banks[c]",c)
                    assert page.locator('.bv01-hero .mv02-title').inner_text()==bank['title']
                    assert bank['want'] in page.locator('.bv01-drivers article').nth(0).inner_text()
                    assert bank['price'] in page.locator('.bv01-drivers article').nth(2).inner_text()
                    assert '16/12/2026' in page.locator('.bv01-hero .mv03-date').inner_text()
                    page.evaluate("()=>navigateSection('desk')")
                    assert page.locator('.c3-detail h3').inner_text()==edition['title']
                page.evaluate("()=>{state.ccy='USD';navigateSection('macro')}")
                # Simulate one append on an isolated browser copy only.
                page.evaluate("()=>{const r=D.macro.USD.find(x=>x.label==='Consumi reali');r.dates.push('2026-11-01');r.values.push(r.values.at(-1));navigateSection('macro')}")
                assert 'in attesa di revisione' in page.locator('.mv-hero .fxq-edition-stamp').inner_text()
                page.evaluate("()=>navigateSection('desk')")
                assert 'in attesa di revisione' in page.locator('.c2-open .c2-meta').inner_text()
                assert not errors,errors
                print(f'{width}x{height}: editorial, Inter, original photo and stale guard passed')
                page.close()
            browser.close()
    finally:
        server.shutdown();server.server_close()
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('html',type=Path);check(p.parse_args().html)
