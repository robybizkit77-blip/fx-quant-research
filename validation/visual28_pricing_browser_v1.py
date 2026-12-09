"""Actual Chrome navigation on the digest-verified generated HTML.
Network blocked intentionally: verify archived display independently of live acquisition.
"""
import argparse,json,shutil
from pathlib import Path
from playwright.sync_api import sync_playwright
from validation.visual28_continuity_v1 import need
G8=("USD","EUR","GBP","JPY","CHF","CAD","AUD","NZD")
def check(path):
    executable=next((x for x in (shutil.which("google-chrome"),shutil.which("chromium"),shutil.which("chromium-browser")) if x),None)
    need(executable,"Chrome executable available")
    errors=[];blocked=[];results={}
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=executable,headless=True,args=["--no-sandbox","--disable-dev-shm-usage","--disable-background-networking"])
        page=browser.new_page(viewport={"width":1440,"height":1000})
        page.on("pageerror",lambda e: errors.append(str(e)))
        def route(r):
            if r.request.url.startswith(("file:","data:","blob:")):r.continue_()
            else:
                blocked.append(r.request.url.split("?")[0])
                r.abort()
        page.route("**/*",route)
        page.goto(path.resolve().as_uri()+"#rates",wait_until="load",timeout=60000)
        page.locator("main.rv10").wait_for(timeout=15000)
        page.locator('[data-rv10-page="global"]').click()
        hero=page.locator("article.rv10-summary").first
        need("dati archiviati" in hero.locator(".over").inner_text(),"global archival label")
        need("confronto settimanale omogeneo" in hero.inner_text(),"global narrative")
        for c in G8:
            page.locator('[data-rv10-country="'+c+'"]').first.click()
            hero=page.locator("article.rv10-summary").first
            need(c in hero.locator(".over").inner_text(),"country routing "+c)
            text=hero.inner_text()
            need("dati archiviati" in text and "non da una quotazione live" in text,"archival narrative "+c)
            need("Governativi:" in text,"government curve "+c)
            need(hero.locator("details").count()==1 and not hero.locator("details").evaluate("(el)=>el.open"),"previous prose archived "+c)
            results[c]=hero.locator("h2").inner_text()
        page.locator('[data-rv10-page="global"]').click()
        need("G8" in page.locator("article.rv10-summary .over").first.inner_text(),"return to global")
        page.locator('[data-rv10-page="fx"]').click()
        need(page.locator("main.rv10").count()==1,"rates FX route")
        browser.close()
    need(not errors,"uncaught browser errors: "+str(errors[:4]))
    print("G8_PRICING_BROWSER_PASS "+json.dumps({"countries":len(results),"global_navigation":True,"fx_navigation":True,"headings":results,"uncaught_errors":len(errors),"external_requests_blocked":len(blocked),"live_network_tested":False},ensure_ascii=False))
def main():
    p=argparse.ArgumentParser();p.add_argument("--html",type=Path,required=True);a=p.parse_args();check(a.html)
if __name__=="__main__":main()
