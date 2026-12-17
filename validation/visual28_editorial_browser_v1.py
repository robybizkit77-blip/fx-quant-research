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
                page.evaluate("()=>{rv02.advanced=false;rv10UI.page='global';navigateSection('rates')}")
                assert page.locator('article.rv10-summary h2').first.inner_text()==page.evaluate("fxqEditorialEditionV1.rates.global.title")
                for c in countries:
                    page.evaluate("(c)=>{state.ccy=c;rv10UI.page='country';navigateSection('rates')}",c)
                    assert page.locator('article.rv10-summary h2').first.inner_text()==page.evaluate("(c)=>fxqEditorialEditionV1.rates[c].title",c)
                    assert page.locator('article.rv10-summary .fxq-edition-stamp').first.is_visible()
                pairs=page.evaluate("Object.keys(fxqEditorialEditionV1.forex.pairs)")
                assert len(pairs)==28
                page.evaluate("()=>{fv01UI.view='overview';navigateSection('forex')}")
                assert 'Il dollaro beneficia' in page.locator('.fv01-hero,.fv17-hold').first.inner_text()
                for pair in pairs:
                    page.evaluate("(p)=>{state.pair=p;fv01UI.view='detail';navigateSection('forex')}",pair)
                    hero=page.locator('#fx-current-judgment,.fv17-hold').first
                    e=page.evaluate("(p)=>fxqEditorialEditionV1.forex.pairs[p]",pair)
                    assert e['macro'] in hero.inner_text()
                    assert e['market'] in hero.inner_text()
                    assert e['price'] in hero.inner_text()
                    assert hero.locator('.fxq-edition-stamp').is_visible()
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
