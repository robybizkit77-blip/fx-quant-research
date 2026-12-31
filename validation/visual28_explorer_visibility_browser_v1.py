"""Verify the actual catalogue UI with normal user clicks, both viewports."""
import argparse, functools, shutil, threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

class StartupProofHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if '?startup-proof=1' not in self.path:
            return super().do_GET()
        first,tail=self.server.startup_parts
        self.send_response(200)
        self.send_header('Content-Type','text/html; charset=utf-8')
        self.send_header('Content-Length',str(len(first)+len(tail)))
        self.end_headers()
        self.wfile.write(first)
        self.wfile.flush()
        # Simulate the connection stalling after the former initial renderer,
        # before the remaining scripts, stylesheet and final renderer arrive.
        self.server.startup_release.wait(90)
        self.wfile.write(tail)
        self.wfile.flush()

def check(path):
    raw=path.read_bytes()
    # Deterministic generation and fail-closed cases use the actual delivered
    # snapshot without modifying its observations.
    import json, re, datetime
    from tools.visual28_auto_macro_v1 import generate, observe, sector_text
    payload=json.loads(re.search(rb'<script id="snapshot" type="application/json">(.*?)</script>',raw,re.S)[1])
    edition=json.JSONDecoder().raw_decode(raw.split(b'const fxqEditorialEditionV1=',1)[1].decode('utf-8'))[0]
    asof=edition['current_macro']['as_of']
    assert generate(payload,asof)==edition['current_macro']
    future=(datetime.date.fromisoformat(asof)+datetime.timedelta(days=365)).isoformat()
    stale=generate(payload,future)
    for country in stale['countries'].values():
        assert all(v is None for v in country['evidence'].values())
        assert 'manca un confronto recente verificabile' in country['macro']
    cfg={'label':'PMI test','source_series_id':'official-test','unit':'index','frequency':'monthly','source_url':'https://example.invalid','source_name':'Test fixture','mode':'pmi','display':'PMI','horizon':'mensile'}
    fixture=dict(cfg,dates=['2026-10','2026-11'],values=[49,52],last_date='2026-11',last_value=52)
    v,reason=observe([fixture],cfg,'2026-12-20')
    assert not reason and 'passaggio della soglia' in sector_text(v,cfg) and 'non misura direttamente la produzione' in sector_text(v,cfg)
    assert observe([dict(fixture,source_url='different')],cfg,'2026-12-20')[0] is None
    assert observe([dict(fixture,dates=['2026-09','2026-11'])],cfg,'2026-12-20')[0] is None
    assert observe([dict(fixture,values=[49,102],last_value=102)],cfg,'2026-12-20')[0] is None
    snapshot=raw.index(b'</script>',raw.index(b'<script id="snapshot"'))
    boundary=raw.index(b'</script>',snapshot+len(b'</script>'))+len(b'</script>')
    server=ThreadingHTTPServer(("127.0.0.1",0),functools.partial(StartupProofHandler,directory=str(path.parent.resolve())))
    server.startup_parts=(raw[:boundary],raw[boundary:])
    server.startup_release=threading.Event()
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
                # A real streamed initial load, paused at the old flash point.
                server.startup_release.clear()
                route='desk' if width>500 else 'forex'
                try:
                    page.goto(f"http://127.0.0.1:{server.server_port}/{path.name}?startup-proof=1#{route}",wait_until="commit")
                    page.wait_for_function("typeof fv01Overview==='function'",timeout=60000)
                    assert page.locator('#fxq-startup-status').is_visible(),width
                    assert page.locator('#page').is_hidden() and page.locator('#rail').is_hidden(),width
                    assert page.locator('#page > *').count()==0,width
                    assert page.locator('#nav > *').count()==0,width
                finally:
                    server.startup_release.set()
                page.wait_for_load_state('load',timeout=60000)
                assert page.locator('html').get_attribute('data-fxq-boot')=='ready',width
                assert page.locator('#fxq-startup-status').count()==0,width
                assert page.locator('#rail').is_visible() and page.locator('#page').is_visible(),width
                assert page.locator('#page h1').count()==1,width
                assert page.locator('#nav a[aria-current="page"]').get_attribute('href')=='#'+route,width
                assert not errors,errors
                print(f"{width} {route}: streamed startup exposes only loading state and final desk PASS",flush=True)
                page.evaluate("()=>navigateSection('desk')")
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
                assert page.locator('#fxq-forex-home').count()==1
                assert page.locator('#fxq-forex-home').is_visible()
                assert page.locator('#fx-price-strength-v1').count()==0
                if not page.evaluate("fv12Review().ok"):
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
                    # Match the immediate summary only, not ancestors.
                    archive=page.locator('#page details:has(> summary:text-matches("^Archivio verificato · "))')
                    # Some dedicated desk routes have their own dated provenance and never included this panel.
                    if route!='desk' and archive.count()==0:
                        assert page.get_by_text(re.compile(r'^Archivio verificato · ')).count()==0,(width,route)
                        continue
                    assert archive.count()==1 and archive.get_attribute('open') is None, (width,route)
                    if not archive.locator('summary').is_visible():
                        assert route!='desk', (width,route)
                        continue
                    archive.locator('summary').click(timeout=5000)
                    assert archive.get_attribute('open') is not None
                    assert archive.locator('a').count()>=1
                    archive.locator('summary').click(timeout=5000)
                page.evaluate("()=>{rv02.advanced=false;rv10UI.page='country';navigateSection('rates')}")
                assert page.locator('#rx-jump').inner_text()=='Cerca un indicatore'
                for c in ['USD','EUR','GBP','JPY','CHF','AUD','NZD','CAD']:
                    page.locator('[data-rv10-country="'+c+'"]').click(timeout=5000)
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
                # Exercise the next-checkpoint code path even if this build still
                # matches the signed edition. Change only the test's in-memory flag.
                original=page.evaluate("fxqEditorialEditionV1.archive_match")
                snapshot_before=page.evaluate("fxqEditorialSignatureV1(null)")
                try:
                    page.evaluate("()=>{fxqEditorialEditionV1.archive_match=false}")
                    for c in ['USD','EUR','GBP','JPY','CHF','CAD','AUD','NZD']:
                        page.evaluate("(c)=>{state.ccy=c;navigateSection('macro')}",c)
                        current=page.evaluate("(c)=>fxqCurrentMacroV1(c)",c)
                        assert current and set(current['evidence'])=={'growth','inflation','labour','demand','industry'},(width,c)
                        assert page.locator('#macro-editorial .mv02-title').inner_text()==current['title'],(width,c)
                        assert current['macro'] in page.locator('#macro-editorial .mv02-copy').inner_text(),(width,c)
                        stamp=page.locator('#macro-editorial .fxq-edition-stamp').inner_text()
                        assert 'Lettura condizionata' in stamp and 'undefined' not in stamp,(width,c)
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+2"),(width,c)
                        page.evaluate("()=>navigateSection('desk')")
                        # Clean Control Room (owner 2026-12-31): no Atlas detail
                        # on the front page; country evidence stays in Macro.
                        assert page.locator('#fxq-control-home').is_visible(),(width,c)
                        assert page.locator('.c3-detail').count()==0,(width,c)
                    # Signed desk edition on the front page, never the generic
                    # conditional reading; historical editions are declared.
                    edition_home=page.evaluate("fxqEditorialEditionV1.scope.control")
                    assert edition_home['title'] in page.locator('#fxq-control-home').inner_text(),width
                    assert edition_home['macro'] in page.locator('#fxq-control-home').inner_text(),width
                    assert 'Non \u00e8 un\u2019edizione firmata dal desk' not in page.locator('#fxq-control-home').inner_text(),width
                    # Both classification edge cases and the visible eight-country desk.
                    page.evaluate("""()=>{
                      const g={status:'OK',from:'2026-12-11',to:'2026-12-18',delta_a_bp:7,delta_b_bp:1,spread_bp:-3,spread_change_bp:-6,intervals:5};
                      const require=(ok,label)=>{if(!ok)throw new Error(label)};
                      const x=fxqRatesCurveStateV1(g,'2026-12-21');
                      require(x.valid&&x.fresh&&x.crossing.includes('invertita')&&x.mode.includes('bear flattening'),'inversion crossing');
                      require(!fxqRatesCurveStateV1(g,'2026-12-30').fresh,'stale window');
                      require(!fxqRatesCurveStateV1({...g,to:'2026-02-30'},'2026-12-21').valid,'invalid day');
                      require(fxqRatesCurveStateV1({...g,delta_a_bp:.1,delta_b_bp:.2,spread_change_bp:.1},'2026-12-21').mode==='rendimenti quasi invariati','noise tolerance');
                      const n={as_of:g.to,weekly_reference:g.from,weekly_change_bp:2};
                      const q={kind:'OIS',weekly_comparison_verified:true,nodes:{'3m':n,'6m':n,'12m':n}};
                      require(fxqRatesPricingReadV1(q,g,'2026-12-21').link.includes('non prova causale'),'same window');
                      require(!fxqRatesPricingReadV1({...q,kind:'PROXY FUTURES'},g,'2026-12-21').link.includes('stessa direzione'),'proxy excluded');
                      require(!fxqRatesPricingWindowV1({...q,nodes:{...q.nodes,'12m':{...n,as_of:'2026-12-17'}}}),'mixed windows excluded');
                      require(!fxqRatesPricingReadV1(q,g,'2026-12-30').link.includes('stessa direzione'),'historical confirmation excluded');
                    }""")
                    page.evaluate("()=>{rv02.advanced=false;rv10UI.page='country';navigateSection('rates')}")
                    for c in ['USD','EUR','GBP','JPY','CHF','CAD','AUD','NZD']:
                        page.locator('[data-rv10-country="'+c+'"]').click(timeout=5000)
                        expected=page.evaluate("""c=>{const d=fxqEditorialEditionV1.current_macro.as_of,g=fxqArchivedCurveDeskV1[c],q=fxqArchivedPricingDeskV1[c],curve=fxqRatesCurveReadV1(g,D.rates[c],d),p=fxqRatesPricingReadV1(q,g,d);return {title:curve.valid?curve.title:p.title,curve:curve.text,pricing:p.title+'. '+p.text,link:p.link}}""",c)
                        hero=page.locator('article.rv10-summary').first
                        assert hero.locator('h2').inner_text()==expected['title'],(width,c)
                        for key in ['curve','pricing','link']:
                            assert expected[key] in hero.inner_text(),(width,c,key)
                        assert 'Lettura condizionata' in hero.locator('.fxq-edition-stamp').inner_text(),(width,c)
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+2"),(width,c)
                    print(f"{width}: automatic Rates eight countries, inversion, dates, proxy and stale safeguards PASS",flush=True)
                    assert page.evaluate("fxqEditorialSignatureV1(null)")==snapshot_before
                    print(f"{width}: automatic next-checkpoint Macro, Atlas and Control Room sector evidence PASS",flush=True)
                finally:
                    page.evaluate("(v)=>{fxqEditorialEditionV1.archive_match=v;navigateSection('desk')}",original)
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

