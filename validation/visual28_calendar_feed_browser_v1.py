"""Verify the actual rendered calendar at desktop and mobile widths."""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright
from tools.visual28_calendar_review_v1 import get
import json

def main():
    p=argparse.ArgumentParser();p.add_argument("--html",required=True);a=p.parse_args()
    file=Path(a.html)
    events,_=get(file.read_bytes(),"calendarEvents")
    coverage,_=get(file.read_bytes(),"calendarCoverage")
    receipt=json.loads(Path("tools/visual28_calendar_live_v1.json").read_text())
    assert receipt["checked"] in coverage["quality"] and "BLS non automatizzato" in coverage["quality"]
    observed=[r for r in events if r[5]=="cal_auto_bea" and r[0]>receipt["checked"]]
    assert observed, "No future BEA rows in actual HTML"
    # Consensus allowed only from the dated secondary-feed receipt, never invented.
    crec=json.loads(Path("tools/visual28_calendar_consensus_v1.json").read_text())
    assert crec["as_of"] in coverage["quality"] and "secondaria" in coverage["quality"]
    for r in events:
        if r[7] is not None:
            hit=crec["matched"].get("|".join((r[0],r[2],r[3])))
            assert hit and hit["consensus"]==r[7] and r[8]==hit.get("previous"), "Consensus without receipt "+str(r[:4])
            assert r[9] == "faireconomy" and "secondaria" in r[12], "Consensus source not declared"
    assert all(r[7:10]==[None,None,None] for r in observed
               if "|".join((r[0],r[2],r[3])) not in crec["matched"])
    extra=[r for r in events if r[5] in receipt.get("additional",{}) and r[0]>=receipt["checked"]]
    if receipt.get("additional"):
        assert extra,"No supplemental events rendered"
        assert all(r[7:10]==[None,None,None] for r in extra
                   if "|".join((r[0],r[2],r[3])) not in crec["matched"])
        assert len({(r[0],r[2],r[3]) for r in extra})==len(extra)
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel="chrome",headless=True,args=["--no-sandbox"])
        for width,height in ((1440,1000),(390,844)):
            page=browser.new_page(viewport={"width":width,"height":height})
            page.goto(file.resolve().as_uri()+"#calendar",wait_until="domcontentloaded")
            page.wait_for_function("document.body.innerText.includes('BLS non automatizzato')")
            body=page.locator("body").inner_text()
            assert any(r[3] in body for r in observed), "BEA event not visible"
            for key in {r[5] for r in extra}:
                assert any(r[5]==key and r[3] in body for r in extra), "Supplemental events not visible "+key
            print("CALENDAR_FEED_RENDER_VERIFIED", width, len(observed), "supplemental",len(extra))
            page.close()
        browser.close()
if __name__=="__main__": main()
