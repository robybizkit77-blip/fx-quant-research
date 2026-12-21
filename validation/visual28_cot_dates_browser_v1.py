"""Read-only proof of COT date semantics and safe new-archive narrative."""
import argparse, functools, shutil, threading
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

def check(path):
    server=ThreadingHTTPServer(("127.0.0.1",0),functools.partial(SimpleHTTPRequestHandler,directory=str(path.parent.resolve())))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=shutil.which("google-chrome") or shutil.which("chromium"),args=["--no-sandbox","--disable-dev-shm-usage"])
            for width,height in [(1440,1000),(390,844)]:
                page=browser.new_page(viewport={"width":width,"height":height})
                errs=[]
                page.on("pageerror",lambda e:errs.append(str(e)))
                page.route("**/*",lambda r:r.continue_() if r.request.url.startswith(("http://127.0.0.1:","data:","blob:")) else r.abort())
                page.goto(f"http://127.0.0.1:{server.server_port}/{path.name}#cot",wait_until="load")
                page.locator(".cot-story").wait_for()
                assert page.evaluate("fxqEditorialEditionV1.cot_archive_match")
                for c in ["USD","EUR","GBP","JPY","CHF","CAD","AUD","NZD"]:
                    page.evaluate("(c)=>{state.cotCurrency=c;navigateSection('cot')}",c)
                    story=page.locator(".cot-story")
                    assert page.evaluate("(c)=>fxqEditorialEditionV1.cot[c].body",c) in story.inner_text(),c
                    stamp=story.locator(".fxq-edition-stamp").inner_text()
                    assert "14/12/2026" in stamp and "16/12/2026" in stamp and "Intervallo non settimanale" in stamp,c
                    assert page.get_by_text("Δ Net 1W",exact=True).count()==0
                    assert page.get_by_text("Δ Net rilev.",exact=True).count()==1
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"),c
                # Simulate changed archive identity only, with the same real dated input.
                page.evaluate("()=>{fxqEditorialEditionV1.cot_archive_match=false;}")
                for c in ["USD","EUR","GBP","JPY","CHF","CAD","AUD","NZD"]:
                    page.evaluate("(c)=>{state.cotCurrency=c;navigateSection('cot')}",c)
                    story=page.locator(".cot-story")
                    assert "non è corretto interpretare la differenza come variazione settimanale" in story.inner_text(),c
                    assert "non un’edizione firmata dal desk" in story.locator(".fxq-edition-stamp").inner_text()
                    assert "contratti)" not in story.locator(":scope > p").first.inner_text()
                # Weekly synthetic fixture, no real data alteration.
                q=page.evaluate("""()=>{
                  const h={dates:['2026-12-01','2026-12-08','2026-12-15'],net:[10,13,19],long:[20,24,30],short:[10,11,11]};
                  const r={m:{date:'2026-12-15',weekly:6,net:19,band:'neutral'},long:6,short:0,aligned:[['2026-12-08',13,1],['2026-12-15',19,1.01]],fx:1};
                  const read=fxqCotReadV1('USD',r,h,'EURUSD',null);
                  const wrong=fxqCotReadV1('USD',{...r,long:5},h,'EURUSD',null);
                  h.dates[1]='2026-12-15';
                  const duplicate=fxqCotReadV1('USD',r,h,'EURUSD',null);
                  return {read,wrong,duplicate};
                }""")
                assert "il movimento accelera" in " ".join(q["read"]["parts"])
                assert "non riconciliato" in q["wrong"]["title"] and "non riconciliato" in q["duplicate"]["title"]
                assert not errs,errs
                print(f"{width}x{height}: eight dated COT readings, changed-archive fallback, weekly and invalid fixtures passed")
                page.close()
            browser.close()
    finally:server.shutdown()

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("html",type=Path);check(p.parse_args().html)
