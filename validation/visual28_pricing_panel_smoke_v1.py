"""Static main-panel wiring test, not a browser test."""
import argparse,json,re
from pathlib import Path
from validation.visual28_continuity_v1 import need
def main():
    p=argparse.ArgumentParser();p.add_argument("--html",type=Path,required=True);a=p.parse_args()
    raw=a.html.read_bytes()
    m=re.findall(rb'const fxqArchivedPricingDeskV1=(\{[^\n]*\});',raw)
    need(len(m)==1,"one pricing dataset")
    d=json.loads(m[0]);need(set(d)=={"USD","EUR","GBP","JPY","CHF","CAD","AUD","NZD"},"G8")
    for name in (b"function fxqPreviousRv10Country(c){",b"function fxqPreviousRv10Global(){",b"function rv10Country(c){return fxqMainRatesDeskV1(",b"function rv10Global(){return fxqMainRatesDeskV1("):
        need(raw.count(name)==1,"main function wiring")
    need(raw.count(b"function fxqMainRatesDeskV1(")==1,"one main renderer")
    print("G8_PRICING_MAIN_WIRING_PASS "+json.dumps({"currencies":len(d),"weekly_comparisons":sum(bool(v["weekly_comparison_verified"]) for v in d.values()),"full_browser_test":False}))
if __name__=="__main__":main()
