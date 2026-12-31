import json, sys
from datetime import date
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools/cross_section"))
from check_cross_section import check

def _fx(tmp_path):
    (tmp_path/"tools").mkdir(exist_ok=True); (tmp_path/"validation").mkdir(exist_ok=True)
    for n in ("cross_asset_append.py","visual28_cross_narrative_v1.py"):
        (tmp_path/"tools"/n).write_text("x")
    (tmp_path/"validation/visual28_checkpoint_lock_v1.json").write_text(
        json.dumps({"run":1,"release_tag":"t","html_sha256":"h"}))
    return tmp_path

def _snap(hy=-8.0,aud=0.6,sp=1.2,vix=-0.4):
    return {"window":{"start":"2026-12-22","end":"2026-12-30","declared":True},
      "rows":{"SP500":{"date":"2026-12-30","five":sp,"color":"green" if sp>0 else "red"},
              "VIX":{"date":"2026-12-30","five":vix},
              "HY_OAS":{"date":"2026-12-30","five":hy,"color":"green" if hy>0 else "red"},
              "AUDJPY":{"date":"2026-12-30","five":aud}},
      "claims":["credit_tight","aud_recovery","relief"],
      "narrative":"credito stretto e recupero AUD"}

def test_coherent_signs_ok(tmp_path):
    p,lines,_=check(_fx(tmp_path),date(2026,12,31),_snap())
    assert p==[] and any("HY_OAS" in l for l in lines)

def test_tight_credit_claim_vs_widening_spread_blocks(tmp_path):
    # incoerenza nota 22/12: narrativa credito stretto, spread in allargamento
    p,_,_=check(_fx(tmp_path),date(2026,12,31),_snap(hy=12.0))
    assert any("credito stretto" in x for x in p)

def test_aud_recovery_claim_vs_negative_aud_blocks(tmp_path):
    p,_,_=check(_fx(tmp_path),date(2026,12,31),_snap(aud=-0.9))
    assert any("recupero AUD" in x for x in p)

def test_mixed_dates_undeclared_blocks(tmp_path):
    s=_snap(); s["rows"]["HY_OAS"]["date"]="2026-12-17"
    p,_,_=check(_fx(tmp_path),date(2026,12,31),s)
    assert any("non dichiarata" in x for x in p)
    s["rows"]["HY_OAS"]["declared_mixed_date"]=True
    p,_,_=check(_fx(tmp_path),date(2026,12,31),s)
    assert p==[]

def test_color_must_follow_sign_not_judgment(tmp_path):
    s=_snap(hy=12.0); s["claims"]=[]; s["narrative"]=""
    s["rows"]["HY_OAS"]["color"]="red"  # spread su = verde per segno, non giudizio
    p,_,_=check(_fx(tmp_path),date(2026,12,31),s)
    assert any("colore" in x for x in p)
