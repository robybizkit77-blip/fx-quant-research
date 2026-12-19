"""Read-only replay of two targeted source guard changes on the December 18 evidence."""
import argparse,copy,json,zipfile,io
from pathlib import Path
from decimal import Decimal
from validation.visual28_checkpoint_v1 import checkpoint
from validation.visual28_persist_v1 import MAX_ACQUISITION_RECEIPT
from validation.visual28_continuity_v1 import need,read,sha
from validation.visual28_rba_residual_v1 import promote_rba
from validation.visual28_statsnz_gdp_v1 import promote,growth_matches_published_precision

def run(path,lock):
    raw=path.read_bytes()
    html,_=checkpoint(raw,lock["zip_sha256"],lock["html_sha256"])
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        info=z.getinfo("acquisition_evidence/receipt.json")
        need(0<info.file_size<=MAX_ACQUISITION_RECEIPT,"receipt bounds")
        evidence=json.loads(z.read(info))
    need(growth_matches_published_precision(Decimal("3.5"),"69991","67657"),"reviewed rounding boundary")
    need(not growth_matches_published_precision(Decimal("3.6"),"69991","67657"),"reject genuine mismatch")
    need(not growth_matches_published_precision(Decimal("3.5"),"69991.00","67657.00"),"respect displayed precision")
    need(not growth_matches_published_precision(Decimal("3.55"),"69991","67657"),"one decimal growth contract")
    current=read(html);data=copy.deepcopy(current)
    _,r=promote_rba(data,current,evidence,set())
    rb=next(row for row in r["rows"] if row["i"]==90)
    print("RBA_QUARTER_RELEASE",json.dumps(rb),flush=True)
    old=current["macro"]["AUD"][90];new=data["macro"]["AUD"][90]
    need(rb["status"]!="BLOCKED_REVIEW" and len(new["dates"])==len(old["dates"])+1 and new["dates"][-1][:7] in ("2026-10","2026-12"),"RBA actual chronology replay")
    need(new["dates"][:len(old["dates"])]==old["dates"] and new["values"][:len(old["values"])]==old["values"],"RBA history unchanged")
    print("RBA_NEW_PERIOD",new["dates"][-1],new["values"][-1],flush=True)
    _,g=promote(data,current,evidence,set())
    print("NZ_GDP_REPLAY",json.dumps(g),flush=True)
    old=current["macro"]["NZD"][0];new=data["macro"]["NZD"][0]
    need(new["dates"][:len(old["dates"])]==old["dates"] and new["values"][:len(old["values"])]==old["values"],"NZ GDP history unchanged")
    if g["verified"]==0:need(new==old,"GDP must preserve history when publisher revision remains")
    need(sha(html)==lock["html_sha256"],"original checkpoint unchanged")
    print("TARGETED_SHADOW_PASS",json.dumps({"rba":rb,"gdp":g,"publication":False}),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--zip",type=Path,required=True);p.add_argument("--lock",type=Path,required=True);a=p.parse_args()
    run(a.zip,json.loads(a.lock.read_text()))
