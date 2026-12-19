"""Read-only proof of two exact archive recoveries against the Dec 19 production lock."""
import copy,io,json,os,zipfile
from pathlib import Path
from unittest.mock import patch
from validation.visual28_checkpoint_v1 import acquire,checkpoint,load_lock
from validation.visual28_persist_v1 import MAX_ACQUISITION_RECEIPT
from validation.visual28_continuity_v1 import read,count,links,REG,rowcheck
from validation.visual28_fred_residual_us_v1 import recover_claims,promote as fred
from validation.visual28_ecb_financial_reviewed_v1 import recover_exchange,promote as ecb
from validation.visual28_reviewed_dec18_vintages_v1 import archived_row,ARCHIVE_RUN

def main():
    lock=load_lock(Path("validation/visual28_checkpoint_lock_v1.json"))
    assert lock["run"]==50543132726
    raw=acquire(lock["run"],lock["artifact"],lock["zip_sha256"],os.environ["GH_TOKEN"],lock["release_tag"],lock["asset_name"])
    html,_=checkpoint(raw,lock["zip_sha256"],lock["html_sha256"])
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        info=z.getinfo("acquisition_evidence/receipt.json")
        assert 0<info.file_size<=MAX_ACQUISITION_RECEIPT
        receipt=json.loads(z.read(info))
    original=read(html);linked=links(html,original);regs=json.loads(REG.search(html)[1])
    f0=receipt["fred_residual_us_v1"];e0=receipt["ecb_financial_reviewed_v1"]
    f0={**f0,"rows":{"19":f0["rows"]["19"]}}
    e0={**e0,"rows":{"16":e0["rows"]["16"]}}
    assert f0["rows"]["19"]["status"]=="SOURCE_UNAVAILABLE"
    f=recover_claims(copy.deepcopy(f0),original)
    e=recover_exchange(copy.deepcopy(e0),original)
    assert f["rows"]["19"]["archived_checkpoint_run"]==e["rows"]["16"]["archived_checkpoint_run"]==ARCHIVE_RUN
    def trial():
        candidate=copy.deepcopy(original)
        fr,_=fred(candidate,original,{"fred_residual_us_v1":f},linked,regs)
        er,_=ecb(candidate,original,{"ecb_financial_reviewed_v1":e},linked)
        assert len(fr)==len(er)==1 and fr[0]["revised"]==er[0]["revised"]==1 and fr[0]["added"]==1 and er[0]["added"]==2
        expected={("USD",19),("EUR",16)}
        changed={(c,i) for c,rows in original["macro"].items() for i,row in enumerate(rows) if candidate["macro"][c][i]!=row}
        assert changed==expected and all(candidate[k]==original[k] for k in original if k!="macro")
        for c,i in expected:
            old=original["macro"][c][i];new=candidate["macro"][c][i];rowcheck(new)
            def saved(x):
                if isinstance(x,dict):return (x.get("dates")==old["dates"] and x.get("values")==old["values"]) or any(saved(v) for v in x.values())
                if isinstance(x,list):return any(saved(v) for v in x)
                return False
            assert set(old["dates"])<=set(new["dates"]) and saved(new["staging_update_receipt"])
        assert count(candidate)==count(original)+3 and links(html,candidate)==linked
        return candidate,fr,er
    out,fr,er=trial()
    assert trial()[0]==out
    # Invalid digest cannot be admitted; recovery cannot recur after successful admission.
    for scope,provider,index,field in ((f,fred,19,"source_sha256"),(e,ecb,16,"sha")):
        bad=copy.deepcopy(scope);bad["rows"][str(index)][field]="0"*64
        candidate=copy.deepcopy(original)
        if provider is fred:rows,_=provider(candidate,original,{"fred_residual_us_v1":bad},linked,regs)
        else:rows,_=provider(candidate,original,{"ecb_financial_reviewed_v1":bad},linked)
        assert rows==[] and candidate==original
    with patch("validation.visual28_fred_residual_us_v1.archived_row",side_effect=AssertionError("unexpected archive")),patch("validation.visual28_ecb_financial_reviewed_v1.archived_row",side_effect=AssertionError("unexpected archive")):
        assert recover_claims(copy.deepcopy(f0),out)==f0
        assert recover_exchange(copy.deepcopy(e0),out)==e0
    print("PINNED_RECOVERY_VERIFIED",json.dumps({"rows":fr+er,"observations_before":count(original),"observations_after":count(out),"registry":46,"publication":False,"exact_replay":True,"history_preserved":True},ensure_ascii=False))
if __name__=="__main__":main()
