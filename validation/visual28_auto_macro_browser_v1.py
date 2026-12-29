"""Read-only browser proof: real approved archive and simulated mismatch."""
import argparse, functools, json, shutil, threading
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
                page=browser.new_page(viewport={"width":width,"height":height})
                errors=[]
                page.on("pageerror",lambda e:errors.append(str(e)))
                page.route("**/*",lambda r:r.continue_() if r.request.url.startswith(("http://127.0.0.1:","data:","blob:")) else r.abort())
                page.goto(f"http://127.0.0.1:{server.server_port}/{path.name}#macro",wait_until="load")
                page.locator("#macro-editorial").wait_for()
                assert page.evaluate("fxqEditorialEditionV1.archive_match")
                page.evaluate("()=>{state.ccy='USD';navigateSection('macro')}")
                assert page.locator("#macro-editorial .mv02-title").inner_text()==page.evaluate("fxqEditorialEditionV1.scope.USD.title")
                page.evaluate("()=>navigateSection('desk')")
                assert page.locator(".c2-open h2").inner_text()==page.evaluate("fxqEditorialEditionV1.scope.control.title")
                assert page.evaluate("fxqCurrentControlV1()===null")
                for flag in ["pricing_archive_match","curve_archive_match","cot_archive_match"]:
                    page.evaluate("(f)=>{fxqEditorialEditionV1[f]=false;navigateSection('desk')}",flag)
                    current=page.evaluate("fxqCurrentControlV1()")
                    assert current and current["title"]==page.locator(".c2-open h2").inner_text()
                    assert current["fx"] in page.locator(".c2-open .c2-article").inner_text()
                    assert "Non è un’edizione firmata dal desk" in page.locator(".c2-open .c2-meta").inner_text()
                    if flag in ["pricing_archive_match","curve_archive_match"]:
                        page.evaluate("()=>{rv02.advanced=false;rv10UI.page='global';navigateSection('rates')}")
                        assert page.evaluate("fxqCurrentRatesDateV1(null)") is not None
                        assert "Lettura condizionata" in page.locator("article.rv10-summary .fxq-edition-stamp").first.inner_text()
                    page.evaluate("(f)=>{fxqEditorialEditionV1[f]=true;navigateSection('desk')}",flag)
                assert page.locator(".c2-open h2").inner_text()==page.evaluate("fxqEditorialEditionV1.scope.control.title")
                # Isolated simulation of an archive mismatch, not a new official data release.
                page.evaluate("()=>{fxqEditorialEditionV1.archive_match=false;}")
                page.evaluate("()=>navigateSection('desk')")
                current=page.evaluate("fxqCurrentControlV1()")
                assert current["title"]==page.locator(".c2-open h2").inner_text()
                for key in ["macro","policy","fx"]:
                    assert current[key] in page.locator(".c2-open .c2-article").inner_text(),key
                assert "Non è un’edizione firmata dal desk" in page.locator(".c2-open .c2-meta").inner_text()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
                for c in ["USD","EUR","GBP","JPY","CHF","CAD","AUD","NZD"]:
                    page.evaluate("(c)=>{state.ccy=c;navigateSection('macro')}",c)
                    row=page.evaluate("(c)=>fxqEditorialEditionV1.current_macro.countries[c]",c)
                    assert page.locator("#macro-editorial .mv02-title").inner_text()==row["title"],c
                    assert row["macro"] in page.locator("#macro-editorial .mv02-copy").inner_text(),c
                    assert row["policy"] in page.locator("#macro-editorial .mv02-copy").inner_text(),c
                    assert "Non è un’edizione firmata dal desk" in page.locator("#macro-editorial .fxq-edition-stamp").inner_text()
                    assert 'data:image/' in page.locator('.m07.mv01>.mv-top').evaluate("e=>getComputedStyle(e,'::before').backgroundImage")
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"),c
                    assert page.evaluate("(c)=>atlasRead06(c,macroPilotEvaluate(c)).title",c)==row["title"],c
                    page.evaluate("()=>navigateSection('banks')")
                    bank=page.evaluate("(c)=>fxqCurrentBankV1(c)",c)
                    assert bank and bank["date"]==page.evaluate("fxqEditorialEditionV1.current_macro.as_of"),c
                    hero=page.locator(".bv01-hero")
                    assert hero.locator(".mv02-title").inner_text()==bank["title"],c
                    for i,k in enumerate(["want","can","price"]):
                        assert bank[k] in hero.locator(".bv01-drivers article").nth(i).inner_text(),(c,k)
                    assert "non comunicato ufficiale" in hero.locator(".mv03-date").inner_text(),c
                    assert bank["watch"] in hero.locator(".bv01-decision").inner_text(),c
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"),c

                page.evaluate("()=>{rv02.advanced=false;rv10UI.page='global';navigateSection('rates')}")
                expected=page.evaluate("fxqRatesGlobalReadV1(fxqArchivedPricingDeskV1,fxqArchivedCurveDeskV1,fxqEditorialEditionV1.current_macro.as_of)")
                hero=page.locator("article.rv10-summary").first
                assert hero.locator("h2").inner_text()==expected["title"]
                assert expected["text"] in hero.inner_text() and expected["pricing"] in hero.inner_text()
                for c in ["USD","EUR","GBP","JPY","CHF","CAD","AUD","NZD"]:
                    page.evaluate("(c)=>{state.ccy=c;rv10UI.page='country';navigateSection('rates')}",c)
                    hero=page.locator("article.rv10-summary").first
                    expected=page.evaluate("(c)=>{const d=fxqEditorialEditionV1.current_macro.as_of,g=fxqArchivedCurveDeskV1[c],q=fxqArchivedPricingDeskV1[c];return {p:fxqRatesPricingReadV1(q,g,d),curve:fxqRatesCurveReadV1(g,D.rates[c],d),forward:fxqRatesForwardReadV1(pc09Series(c))}}",c)
                    assert hero.locator("h2").inner_text()==(expected["curve"]["title"] if expected["curve"]["valid"] else expected["p"]["title"]),c
                    assert all(v in hero.inner_text() for v in [expected["p"]["text"],expected["p"]["link"],expected["curve"]["text"],expected["forward"]]),c
                    assert "Lettura condizionata" in hero.locator(".fxq-edition-stamp").inner_text(),c
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"),c
                relative=page.evaluate("""()=>{state.spreadPair='EURUSD';const rows=matchedMarket('EURUSD'),stale=!rows.length||pairRatesStale('EURUSD',rows),expected=fxqEditorialPriorRatesPairV1('EURUSD',rows,stale),t=document.createElement('template');t.innerHTML=rv03Pair();return {expected,actual:t.content.querySelector('#rv03-relative > p')?.textContent};}""")
                assert relative["expected"] in relative["actual"]
                assert "Archivio " in relative["actual"]
                pairs=page.evaluate("Object.keys(fxqEditorialEditionV1.forex.pairs)")
                assert len(pairs)==28
                page.evaluate("()=>{fv01UI.view='overview';navigateSection('forex')}")
                assert page.evaluate("fxqCurrentFXDateV1()") is not None
                if not page.evaluate("fv12Review().ok"):
                    table=page.locator(".fxq-editorial-pairs")
                    assert table.locator("tbody tr").count()==28
                    assert "nessun orientamento operativo corrente" in table.locator(":scope > p").inner_text()
                    assert "lettura condizionata" in table.locator(".over").inner_text().casefold(),table.locator(".over").inner_text()
                    expected=page.evaluate("""()=>{const book=fxCurrentCountryBook(),out={};for(const p of Object.keys(fxqEditorialEditionV1.forex.pairs)){const q=fxCurrentPairEvidence(p,book),x=fx11Assess(q,calendarToday());out[p]=fxqEditorialPriorPairReadV1(q,x,{ok:false},fx26Bilateral(p));}return out;}""")
                    for pair in pairs:
                        row=table.locator("tbody tr").filter(has=page.locator(f'[data-fv01-pair="{pair}"]'))
                        assert expected[pair]["market"] in row.locator(".fx27-judgment").inner_text(),pair
                        assert expected[pair]["price"] in row.locator(".fx27-judgment").inner_text(),pair
                        assert expected[pair]["watch"] in row.locator(".fx27-watch").inner_text(),pair
                        assert row.locator(".fx29-historical-side").count()==0,pair
                for pair in pairs:
                    page.evaluate("(p)=>{state.pair=p;fv01UI.view='pair';navigateSection('forex')}",pair)
                    expected=page.evaluate("""p=>{const q=fxCurrentPairEvidence(p,fxCurrentCountryBook()),x=fx11Assess(q,calendarToday()),r=fv12Review(),v=fv13Review(),ready=r.ok&&v.ok,z=ready?v.rows.find(z=>z.p===p):null;return fxqEditorialPriorPairReadV1(q,x,{ok:ready&&!!z,z},fx26Bilateral(p));}""",pair)
                    hero=page.locator("#fx-current-judgment,.fv17-hold").first
                    for k in ["macro","policy","market","price","cot","forward","watch"]:
                        assert expected[k] in hero.inner_text(),(pair,k)
                    assert "Lettura condizionata" in hero.locator(".fxq-edition-stamp").inner_text(),pair
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"),pair
                for c in ["USD","EUR","GBP","JPY","CHF","CAD","AUD","NZD"]:
                    for area in ["system","economy"]:
                        page.evaluate("([c,a])=>{state.ccy=c;lrSelection.area=a;navigateSection('liquidity')}",[c,area])
                        expected=page.evaluate("([c,a])=>fxqLiqReadV1(c,a,calendarToday())",[c,area])
                        hero=page.locator(".desk-call").first
                        assert all(p in hero.inner_text() for p in expected["parts"]),(c,area)
                        assert expected["watch"] in hero.inner_text(),(c,area)
                        assert "Lettura condizionata" in hero.inner_text(),(c,area)
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"),(c,area)
                page.evaluate("()=>{lrSelection.area='risk';navigateSection('liquidity')}")
                expected=page.evaluate("fxqLiqReadV1(state.ccy,'risk',calendarToday())")
                assert all(p in page.locator(".desk-call").first.inner_text() for p in expected["parts"])
                page.evaluate("()=>{caView='overview';navigateSection('cross')}")
                expected=page.evaluate("fxqCrossOverviewV1(calendarToday())")
                assert expected["body"] in page.locator(".desk-call").first.inner_text()
                assert expected["watch"] in page.locator(".desk-call").first.inner_text()
                for route,keys in [("equity",["SP500","NASDAQCOM","DJIA","SX5E"]),("vol",["SP500","VIX"]),("credit",["IG_OAS","HY_OAS"])]:
                    page.evaluate("(r)=>{caView=r;navigateSection('cross')}",route)
                    expected=page.evaluate("(k)=>fxqCurrentCrossTabReadV1(k,fxqCurrentCrossDateV1())",keys)
                    assert expected in page.locator("#page").inner_text(),route
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"),route
                page.evaluate("()=>{caView='credit';navigateSection('cross')}")
                assert page.evaluate("fxqCurrentCrossFXReadV1(fxqCurrentCrossDateV1())") in page.locator("#page").inner_text()
                page.evaluate("()=>navigateSection('research')")
                assert "Lettura condizionata" in page.locator(".desk-call").first.inner_text()
                assert "non un notiziario live" in page.locator(".desk-call").first.inner_text()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
                assert page.evaluate("fxqEditorialEditionV1.current_macro.countries.NZD.holds.growth") is not None
                page.evaluate("()=>navigateSection('calendar')")
                assert page.locator(".desk-call").first.is_visible()
                assert "Agenda modificata, analisi da aggiornare" not in page.locator(".desk-call").first.inner_text()
                assert not errors,errors
                print(f"{width}x{height}: approved edition, 8 macro/atlas conditional readings, dates, original backgrounds, calendar and layout passed")
                page.close()
            browser.close()
    finally:server.shutdown()

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("html",type=Path);check(p.parse_args().html)
