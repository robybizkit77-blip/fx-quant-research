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

