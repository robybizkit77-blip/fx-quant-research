"""Read-only, metadata-only redistribution inventory from the locked canonical HTML.
No observations, credentials, query strings, HTML, or raw source URLs are emitted.
No rights are inferred from source family or technical validation.
"""
import argparse, json, re
from collections import Counter
from pathlib import Path
from validation.visual28_checkpoint_v1 import load_lock
from validation.visual28_continuity_v1 import read, sha, need, count
from validation.visual28_source_catalog_v1 import host_family, exact_fred_id

PRIORITY={"FRED","OTHER","ENGINE_GITHUB","OECD","NO_URL","INVALID_URL"}
SAFE_ID=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,95}")
def safe_id(x):
    return x if isinstance(x,str) and SAFE_ID.fullmatch(x) else None

def inventory(raw,lock):
    need(sha(raw)==lock["html_sha256"],"canonical HTML digest")
    d=read(raw)
    need(sum(map(len,d["macro"].values()))==1240,"macro inventory")
    groups=Counter(); priority=[]
    for currency,rows in sorted(d["macro"].items()):
        need(currency in {"USD","EUR","GBP","JPY","CHF","CAD","AUD","NZD"},"currency")
        for i,row in enumerate(rows):
            family,url=host_family(row.get("source_url"))
            groups[family]+=1
            if family in PRIORITY:
                # Ordinal is canonical within the pinned snapshot. Use only a
                # FRED series code from a recognized public series URL; never
                # print arbitrary URLs, source identifiers, labels or values.
                fid=exact_fred_id(row,url) if family=="FRED" else None
                priority.append({"currency":currency,"site_index":i,"family":family,
                    "fred_code":safe_id(fid),"status":"REVIEW_REQUIRED"})
    return {"checkpoint":lock["release_tag"],"html_sha256":lock["html_sha256"],
            "macro_series":sum(groups.values()),"macro_observations":count(d),
            "families":dict(sorted(groups.items())),"priority_series":len(priority),
            "priority_rows":priority,"nonmacro_sections_count":len(d)-1,
            "series_cleared":0,"publication":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--html",type=Path,required=True)
    p.add_argument("--lock",type=Path,required=True)
    a=p.parse_args()
    report=inventory(a.html.read_bytes(),load_lock(a.lock))
    for row in report.pop("priority_rows"):
        print("RIGHTS_ROW",json.dumps(row,separators=(",",":")))
    print("RIGHTS_SUMMARY",json.dumps(report,sort_keys=True))
if __name__=="__main__":main()
