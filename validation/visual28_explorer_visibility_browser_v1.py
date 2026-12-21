"""Verify the actual catalogue UI with normal user clicks, both viewports."""
import argparse, functools, shutil, threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

def check(path):
    server=ThreadingHTTPServer(("127.0.0.1",0),functools.partial(SimpleHTTPRequestHandler,directory=str(path.parent.resolve())))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as pw:
            exe=shutil.which("google-chrome") or shutil.which("chromium")
            browser=pw.chromium.launch(executable_path=exe,args=["--no-sandbox","--disable-dev-shm-usage"])
            for width,height in [(1440,1000),(390,844)]:
                page=browser.new_page(viewport={"width":width,"height":height},is_mobile=width<500,has_touch=width<500)
                errors=[]
                page.on("pageerror",lambda e:errors.append(str(e)))
                page.route("**/*",lambda r:r.continue_() if r.request.url.startswith(("http://127.0.0.1:","data:","blob:")) else r.abort())
                page.goto(f"http://127.0.0.1:{server.server_port}/{path.name}#desk",wait_until="load")
                for route in ["banks","rates","liquidity","forex","cross"]:
                    page.evaluate("(r)=>navigateSection(r)",route)
                    panel=page.locator("#rx-panel")
                    jump=page.locator("#rx-jump")
                    assert panel.count()==jump.count()==1,route
                    assert panel.is_hidden() and jump.get_attribute("aria-expanded")=="false",route
                    assert page.locator("#page h1").count()==1,route
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+2"),route
                    jump.click()
                    assert panel.is_visible() and jump.get_attribute("aria-expanded")=="true",route
                    assert panel.locator("#rx-search").is_visible()
                    assert panel.locator("#rx-search").evaluate("el=>el===document.activeElement")
                    if panel.locator("#rx-list [data-rx-id]").count():
                        panel.locator("#rx-list [data-rx-id]").first.click()
                        assert panel.locator("#rx-detail").is_visible()
                        canvas=panel.locator("canvas").first
                        if canvas.count():
                            assert canvas.bounding_box()["width"]>0
                    panel.locator("#rx-close").click()
                    assert panel.is_hidden() and jump.get_attribute("aria-expanded")=="false"
                    assert jump.evaluate("el=>el===document.activeElement")
                    jump.click()
                    assert panel.is_visible()
                    print(f"{width} {route}: collapsed, open, search, close and reopen PASS",flush=True)
                # Check customer-facing invariants on every production build, not only this edition.
                assert page.evaluate("fxqPublicTextV1('FRED · Motore FX Quant')")=='FRED'
                assert page.evaluate("fxqPublicPeriodV1('2026-07-01','quarterly')")=='T3 2026'
                page.evaluate("()=>{fv01UI.view='overview';navigateSection('forex')}")
                assert page.locator('#fx-price-strength-v1').count()==1
                assert page.locator('#fx-price-strength-v1').is_visible()
                if not page.evaluate("fv12Review().ok"):
                    assert page.locator('article.fv21-strength.fx29-archived').is_hidden()
                    page.evaluate("()=>{state.pair='EURUSD';fv01UI.view='pair';navigateSection('forex')}")
                    assert page.locator('.fv17-hold').is_visible()
                    assert page.locator('article.fv01-hero.fx29-archived').is_hidden()
                    assert page.locator('article.fx30-subset').is_hidden()
                page.evaluate("()=>navigateSection('rates')")
                page.locator("#rx-jump").click()
                page.locator("#rx-scope").select_option("all")
                page.locator("#rx-search").fill("Dollaro trade-weighted")
                page.locator("#rx-search").press("Enter")
                owner=page.locator("#rx-open-owner")
                assert owner.is_visible()
                owner.click()
                assert page.locator("#rx-panel").is_visible() and page.locator("#rx-jump").get_attribute("aria-expanded")=="true"
                assert "Forex" in page.locator("#page h1").inner_text()
                page.evaluate("()=>navigateSection('macro')")
                assert page.locator("#mv02-search").is_visible()

                # Fixed month boundaries, inclusive rolling horizon and explicit partial coverage.
                sample=page.evaluate("""()=>['30','next','7','1','all'].map(h=>fxqCalendarWindowV1('2026-12-21',h,{end:'2027-02-03'}))""")
                assert sample==[{'start':'2026-12-21','end':'2026-12-31'},{'start':'2027-01-01','end':'2027-01-31'},{'start':'2026-12-21','end':'2026-12-27'},{'start':'2026-12-21','end':'2026-12-22'},{'start':'2026-12-21','end':'2027-02-03'}]
                page.evaluate("()=>{state.calendar='ALL';state.calendarHorizon='30';state.calendarPriority=false;navigateSection('calendar')}")
                for choice in ['30','next','7','1','all']:
                    page.locator('#calendarHorizon').select_option(choice)
                    expected=page.evaluate("""h=>{const w=fxqCalendarWindowV1(calendarToday(),h,calendarCoverage);return [...new Set(calendarFuture().filter(r=>r[0]>=w.start&&r[0]<=w.end).map(r=>day(r[0])))].sort()}""",choice)
                    headings=page.locator('#page h2').all_inner_texts()
                    import re
                    actual=sorted([m.group(1) for h in headings if (m:=re.search(r' · (\d{2}/\d{2}/\d{4})$',h))])
                    assert actual==expected,(width,choice,actual,expected)
                    assert page.locator('#calendarHorizon').input_value()==choice
                assert page.get_by_text('Copertura e fonti del calendario',exact=True).is_visible()
                policy=page.evaluate("""()=>{const p={rate:1.25,rate_text:'1.25% · 1.50% dal 21/12/2026',last_date:'2026-12-18',policy_effective_date:'2026-12-21',policy_announced_rate:1.5,policy_effective_rate_text:'1.50%'};const before=JSON.stringify(p),early=fxqPolicyDisplayV1(p,'2026-12-20'),late=fxqPolicyDisplayV1(p,'2026-12-21');return {early,late,unchanged:before===JSON.stringify(p)}}""")
                assert policy['early']['value']=='1.25%' and 'Annunciato 1.50%' in policy['early']['effect']
                assert policy['late']['value']=='1.50%' and 'Efficacia dal 21/12/2026'==policy['late']['effect'] and policy['unchanged']
                page.evaluate("()=>{rv02.advanced=false;rv10UI.page='global';navigateSection('rates')}")
                assert page.get_by_text(page.evaluate('fxqGovDateStatusV1()'),exact=True).is_visible()
                print(f"{width}: calendar date windows, policy effective date, and G8 date alignment PASS",flush=True)

                # Provenance remains available, but not repeated as a full open panel.
                for route in ['desk','rates','forex','banks']:
                    page.evaluate("(r)=>navigateSection(r)",route)
                    archive=page.locator('#page details').filter(has=page.locator('summary',has_text=re.compile(r'^Archivio verificato · \d{2}/\d{2}/\d{4}
                for route in ['desk','macro','banks','rates','liquidity','forex','cross','cot','calendar','research']:
                    page.evaluate("(r)=>{state.ccy='JPY';navigateSection(r)}",route)
                    bad=page.evaluate("""()=>[...document.querySelectorAll('#page summary,#page h2,#page h3')].map(e=>e.textContent).filter(fxqPublicInternalLabelV1)""")
                    assert not bad,(width,route,bad)
                    assert page.get_by_text('Repository dati',exact=True).count()==0
                page.evaluate("()=>{state.ccy='JPY';navigateSection('macro')}")
                assert page.locator('#mv02-search').is_visible()
                assert page.evaluate("typeof macroPilotEvaluate('JPY')==='object'")
                page.evaluate("()=>{rv02.advanced=true;navigateSection('rates')}")
                assert not page.evaluate("""()=>[...document.querySelectorAll('#page summary,#page h2,#page h3')].map(e=>e.textContent).filter(fxqPublicInternalLabelV1)""")
                page.evaluate("()=>{rv02.advanced=false;rv10UI.page='global';navigateSection('rates')}")
                page.locator('#rx-jump').click()
                if page.locator('#rx-list [data-rx-id]').count():
                    page.locator('#rx-list [data-rx-id]').first.click()
                    assert '_history_value' not in page.locator('#rx-detail').text_content()
                print(f"{width}: administrative panels absent; research data remain usable PASS",flush=True)
                assert not errors,errors
                print(f"{width}: direct owner navigation and native Macro explorer PASS",flush=True)
                page.close()
            browser.close()
    finally:
        server.shutdown()

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("html",type=Path)
    check(p.parse_args().html)

)))
                    # Match the immediate summary only, not ancestors.
                    archive=page.locator('#page details:has(> summary:text-matches("^Archivio verificato · "))')
                    assert archive.count()==1 and archive.get_attribute('open') is None, (width,route)
                    archive.locator('summary').click()
                    assert archive.get_attribute('open') is not None
                    assert archive.locator('a').count()>=1
                    archive.locator('summary').click()
                page.evaluate("()=>{rv02.advanced=false;rv10UI.page='country';navigateSection('rates')}")
                assert page.locator('#rx-jump').inner_text()=='Cerca un indicatore'
                for c in ['USD','EUR','GBP','JPY','CHF','AUD','NZD','CAD']:
                    page.locator('[data-rv10-country="'+c+'"]').click()
                    expected=page.evaluate("""c=>{const g=rv03Gov(c),p=rv03Pricing(c).rows.find(x=>x.t==='6m');return [fxqRateMetricNoteV1(g.last?.[0],g.prev?.[0],g.w2),fxqRateMetricNoteV1(g.last?.[0],g.prev?.[0],g.w10),fxqRateMetricNoteV1(p?.as_of,p?.reference,p?.delta)]}""",c)
                    actual=page.locator('.rv10-summary .rv03-metrics').first.locator('.rv03-metric small').all_inner_texts()
                    assert actual[1:4]==expected,(width,c,actual,expected)
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+2"),(width,c)
                print(f"{width}: eight country rate dates and compact archive provenance PASS",flush=True)
                # No administrative diagnostics even in closed disclosure panels.
                for route in ['desk','macro','banks','rates','liquidity','forex','cross','cot','calendar','research']:
                    page.evaluate("(r)=>{state.ccy='JPY';navigateSection(r)}",route)
                    bad=page.evaluate("""()=>[...document.querySelectorAll('#page summary,#page h2,#page h3')].map(e=>e.textContent).filter(fxqPublicInternalLabelV1)""")
                    assert not bad,(width,route,bad)
                    assert page.get_by_text('Repository dati',exact=True).count()==0
                page.evaluate("()=>{state.ccy='JPY';navigateSection('macro')}")
                assert page.locator('#mv02-search').is_visible()
                assert page.evaluate("typeof macroPilotEvaluate('JPY')==='object'")
                page.evaluate("()=>{rv02.advanced=true;navigateSection('rates')}")
                assert not page.evaluate("""()=>[...document.querySelectorAll('#page summary,#page h2,#page h3')].map(e=>e.textContent).filter(fxqPublicInternalLabelV1)""")
                page.evaluate("()=>{rv02.advanced=false;rv10UI.page='global';navigateSection('rates')}")
                page.locator('#rx-jump').click()
                if page.locator('#rx-list [data-rx-id]').count():
                    page.locator('#rx-list [data-rx-id]').first.click()
                    assert '_history_value' not in page.locator('#rx-detail').text_content()
                print(f"{width}: administrative panels absent; research data remain usable PASS",flush=True)
                assert not errors,errors
                print(f"{width}: direct owner navigation and native Macro explorer PASS",flush=True)
                page.close()
            browser.close()
    finally:
        server.shutdown()

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("html",type=Path)
    check(p.parse_args().html)

