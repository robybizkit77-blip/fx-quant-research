"""Read-only browser acceptance test of the editorial edition."""
import argparse
import json
import shutil
from pathlib import Path
import functools
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
import threading
from urllib.parse import quote
from playwright.sync_api import sync_playwright

def check(path,screenshots=None):
    edition_expected=json.loads((Path(__file__).resolve().parents[1]/'tools'/'visual28_editorial_edition_v1.json').read_text(encoding='utf-8'))
    date='/'.join(reversed(edition_expected['as_of'].split('-')))
    if screenshots:screenshots.mkdir(parents=True,exist_ok=True)
    handler=functools.partial(SimpleHTTPRequestHandler,directory=str(path.resolve().parent))
    server=ThreadingHTTPServer(('127.0.0.1',0),handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        url='http://127.0.0.1:'+str(server.server_port)+'/'+quote(path.name)
        with sync_playwright() as pw:
            exe=shutil.which('google-chrome') or shutil.which('chromium')
            browser=pw.chromium.launch(executable_path=exe,args=['--no-sandbox','--disable-dev-shm-usage'])
            for width,height in [(1440,1000),(390,844)]:
                page=browser.new_page(viewport={'width':width,'height':height})
                errors=[]; upstream=[]
                page.on("request",lambda r:upstream.append(r.url) if "api.github.com/repos/robybizkit77-blip/global-macro-fx-quant/" in r.url or "raw.githubusercontent.com/robybizkit77-blip/global-macro-fx-quant/" in r.url else None)
                page.on('pageerror',lambda error:errors.append(str(error)))
                page.route('**/*',lambda r:r.continue_() if r.request.url.startswith(('http://127.0.0.1:','data:','blob:')) else r.abort())
                page.goto(url+'#desk',wait_until='load')
                page.locator('.c2-open').wait_for()
                assert page.evaluate("fxqPublicTextV1('FRED · Motore FX Quant')")== 'FRED'
                assert page.evaluate("fxqPublicTextV1('Motore FX Quant (fonte primaria non esposta)')")=='Fonte primaria non documentata'
                assert page.evaluate("fxqPublicPeriodV1('2026-07-01','quarterly')")=='T3 2026'
                assert page.evaluate("fxqPublicPeriodV1('2026-11-01','monthly')")=='11/2026'
                assert page.evaluate("fxqPublicPeriodV1('2026-12-18','daily')")=='18/12/2026'
                delivery=page.locator('#visual28-live-status.railfoot')
                # Rail hidden until boot completes: wait for visible dated
                # stamp before reading it (see pricing validator).
                page.wait_for_function(r"()=>/^Archivio \d{2}\/\d{2}\/\d{4}$/.test(document.querySelector('#visual28-live-status.railfoot')?.innerText||'')",timeout=30000)
                stamp=delivery.inner_text().removeprefix('Archivio ')
                assert page.get_by_text('Archivio verificato · '+stamp,exact=True).count()==1
                assert page.get_by_text('Coerenza e aggiornamento · 6 dicembre',exact=True).count()==0
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
                assert edition_expected['scope']['control']['title']==page.locator('.c2-open h2').inner_text()
                assert date in page.locator('.c2-open .c2-meta').inner_text()
                # Owner decision 2026-12-31: clean Control Room replaces legacy front page.
                assert page.locator('#fxq-control-home').count()==1
                assert page.locator('#fxq-control-home').is_visible()
                assert page.evaluate("document.querySelector('#fxq-control-home').dataset.edition")==edition_expected['as_of']
                assert 'Atlante macro' not in page.locator('#page').inner_text()
                assert 'Non è un’edizione firmata dal desk' not in page.locator('#fxq-control-home').inner_text()
                assert page.locator('.c2-open h2').evaluate('e=>getComputedStyle(e).fontFamily').startswith('Inter')
                if screenshots:page.screenshot(path=str(screenshots/f'Control-Room-{width}.png'),animations='disabled')
                countries=['USD','EUR','GBP','JPY','CHF','CAD','AUD','NZD']
                for c in countries:
                    page.evaluate("(c)=>{state.ccy=c;navigateSection('macro')}",c)
                    edition=page.evaluate("(c)=>fxqEditorialEditionV1.scope[c]",c)
                    assert page.locator('.mv02-title').inner_text()==edition['title']
                    assert edition['macro'] in page.locator('.mv02-copy').inner_text()
                    assert 'velocità normalizzata' not in page.locator('.mv02-copy').inner_text()
                    assert 'Regime descrittivo:' not in page.locator('.mv02-copy').inner_text()
                    assert 'Calcolo automatico' not in page.locator('#macro-editorial .mv03-date').inner_text()
                    assert date in page.locator('#macro-editorial .fxq-edition-stamp').inner_text()
                    assert 'data:image/' in page.locator('.m07.mv01>.mv-top').evaluate("e=>getComputedStyle(e,'::before').backgroundImage")
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
                    if screenshots and c=='USD':page.screenshot(path=str(screenshots/f'Macro-USA-{width}.png'),animations='disabled')
                    page.evaluate("()=>navigateSection('banks')")
                    bank=page.evaluate("(c)=>fxqEditorialEditionV1.banks[c]",c)
                    assert page.locator('.bv01-hero .mv02-title').inner_text()==bank['title']
                    assert bank['want'] in page.locator('.bv01-drivers article').nth(0).inner_text()
                    assert bank['price'] in page.locator('.bv01-drivers article').nth(2).inner_text()
                    assert date in page.locator('.bv01-hero .mv03-date').inner_text()
                    if screenshots and c=='USD':page.screenshot(path=str(screenshots/f'Fed-{width}.png'),animations='disabled')
                    page.evaluate("()=>navigateSection('desk')")
                    # Clean Control Room: Atlas detail lives in Macro, not desk.
                    assert page.locator('#fxq-control-home').is_visible()
                    assert page.locator('.c3-detail').count()==0
                page.evaluate("()=>{rv02.advanced=false;rv10UI.page='global';navigateSection('rates')}")
                assert page.locator('article.rv10-summary h2').first.inner_text()==page.evaluate("fxqEditorialEditionV1.rates.global.title")
                for c in countries:
                    page.evaluate("(c)=>{state.ccy=c;rv10UI.page='country';navigateSection('rates')}",c)
                    assert page.locator('article.rv10-summary h2').first.inner_text()==page.evaluate("(c)=>fxqEditorialEditionV1.rates[c].title",c)
                    assert page.locator('article.rv10-summary .fxq-edition-stamp').first.is_visible()
                pairs=page.evaluate("Object.keys(fxqEditorialEditionV1.forex.pairs)")
                assert len(pairs)==28
                page.evaluate("()=>{fv01UI.view='overview';navigateSection('forex')}")
                # Owner decision 2026-12-29: approved Forex home replaces the legacy
                # overview entirely; editorial pair detail below stays validated.
                assert page.locator('#fxq-forex-home').count()==1
                assert page.locator('#fxq-forex-home').is_visible()
                assert page.locator('#fxq-forex-home [data-fh-pair]').count()==28
                assert page.locator('#fx-price-strength-v1').count()==0
                assert page.locator('.fxq-editorial-pairs').count()==0
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
                if screenshots:page.screenshot(path=str(screenshots/f'Forex-overview-{width}.png'),animations='disabled')
                for pair in pairs:
                    page.evaluate("(p)=>{state.pair=p;fv01UI.view='pair';navigateSection('forex')}",pair)
                    hero=page.locator('#fx-current-judgment,.fv17-hold').first
                    e=page.evaluate("(p)=>fxqEditorialEditionV1.forex.pairs[p]",pair)
                    assert e['macro'] in hero.inner_text()
                    assert e['market'] in hero.inner_text()
                    assert e['price'] in hero.inner_text()
                    assert hero.locator('.fxq-edition-stamp').is_visible()
                    if not page.evaluate("fv12Review().ok"):
                        old=page.locator('article.fv01-hero.fx29-archived')
                        assert old.count()==1 and old.is_hidden(),pair
                        assert page.locator('article.fx30-subset').is_hidden(),pair
                        assert hero.is_visible(),pair
                        if pair=='EURUSD':
                            details=old.locator('xpath=..')
                            details.locator(':scope > summary').click()
                            assert old.is_visible()
                            details.locator(':scope > summary').click()
                            assert old.is_hidden()
                    if screenshots and pair=='EURUSD':page.screenshot(path=str(screenshots/f'EURUSD-{width}.png'),animations='disabled')
                for c in countries:
                    page.evaluate("(c)=>{state.cotCurrency=c;navigateSection('cot')}",c)
                    e=page.evaluate("(c)=>fxqEditorialEditionV1.cot[c]",c)
                    assert e['body'] in page.locator('.cot-story').inner_text()
                    assert page.locator('.cot-story .fxq-edition-stamp').is_visible()
                    for area in ['system','economy']:
                        page.evaluate("([c,a])=>{state.ccy=c;lrSelection.area=a;navigateSection('liquidity')}",[c,area])
                        expected=page.evaluate("([c,a])=>fxqEditorialEditionV1.liquidity[c][a]",[c,area])
                        assert expected in page.locator('.desk-call').first.inner_text()
                page.evaluate("()=>{caView='overview';navigateSection('cross')}")
                assert page.evaluate("fxqEditorialEditionV1.cross.body") in page.locator('.desk-call').first.inner_text()
                for route in ['equity','vol','credit']:
                    page.evaluate("(r)=>{caView=r;navigateSection('cross')}",route)
                    assert page.evaluate("(r)=>fxqEditorialEditionV1.cross[r]",route) in page.locator('#page').inner_text()
                page.evaluate("()=>navigateSection('calendar')")
                assert page.locator('.desk-call').first.is_visible()
                if edition_expected['as_of']=='2026-12-20' and page.evaluate("fxqEditorialEditionV1.calendar_archive_match&&fxqEditorialEditionV1.calendar_coverage_match"):
                    reviewed=page.evaluate("()=>({coverage:calendarCoverage,rows:calendarEvents.filter(r=>r[0]>='2026-12-20'),sources:calendarSources})")
                    assert reviewed['coverage']['verified']=='2026-12-20'
                    assert len(reviewed['rows'])==22
                    assert len({(r[0],r[2],r[3]) for r in reviewed['rows']})==22
                    assert all(r[7:10]==[None,None,None] for r in reviewed['rows'])
                    assert all(r[5].startswith('cal20_') and reviewed['sources'][r[5]][1].startswith('https://') for r in reviewed['rows'])
                    assert 'Verificato 20/12/2026' in page.locator('#page').inner_text()
                    if screenshots:page.screenshot(path=str(screenshots/f'Calendar-{width}.png'),animations='disabled')

                page.evaluate("()=>navigateSection('research')")
                assert page.evaluate("fxqEditorialEditionV1.research.body") in page.locator('.desk-call').first.inner_text()
                page.evaluate("()=>{state.ccy='USD';navigateSection('macro')}")
                # Simulate one append on an isolated browser copy only.
                page.evaluate("()=>{const r=D.macro.USD.find(x=>x.label==='Consumi reali');r.dates.push('2026-11-01');r.values.push(r.values.at(-1));navigateSection('macro')}")
                assert 'in attesa di revisione' in page.locator('#macro-editorial .fxq-edition-stamp').inner_text()
                page.evaluate("()=>{fv01UI.view='overview';navigateSection('forex')}")
                assert page.locator('#fxq-forex-home').is_visible()
                assert page.locator('.fxq-editorial-pairs').count()==0

                page.evaluate("()=>navigateSection('desk')")
                meta=page.locator('.c2-open .c2-meta').inner_text()
                assert date in meta and ('Edizione del desk' in meta or 'Edizione storica' in meta),meta
                assert not upstream,upstream
                assert not errors,errors
                print(f'{width}x{height}: editorial, Inter, original photo and stale guard passed')
                page.close()
            browser.close()
    finally:
        server.shutdown();server.server_close()
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('html',type=Path);p.add_argument('--screenshots',type=Path);a=p.parse_args();check(a.html,a.screenshots)

