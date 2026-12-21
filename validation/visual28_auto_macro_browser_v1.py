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
