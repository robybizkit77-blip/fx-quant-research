import json, sys
from datetime import date
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools/macro_section"))
from check_macro_section import check

def _fx(tmp_path):
    (tmp_path/"tools/sector_lens").mkdir(parents=True); (tmp_path/"validation").mkdir()
    for n in ("visual28_auto_macro_v1.py","visual28_macro_narrative_v1.py"):
        (tmp_path/"tools"/n).write_text("x")
    (tmp_path/"tools/sector_lens/sector_lens.json").write_text("{}")
    (tmp_path/"validation/visual28_checkpoint_lock_v1.json").write_text(
        json.dumps({"run":1,"release_tag":"t","html_sha256":"h"}))
    return tmp_path

def _snap():
    return {"countries":{
      "EUR":{"status":"valutabile","series":[
        {"name":"core_cpi","cadence":"monthly","reference":"2026-11",
         "published":"2026-12-17","definition":"HICP core y/y",
         "comparable":True,"compared":True}]},
      "USD":{"status":"non_valutabile","declared":True},
      "CHF":{"status":"non_valutabile","declared":True}},
     "lens_slots":[{"sector":"immobiliare","country":"USD","role":"leading",
       "source_status":"da_inventariare","value":None}]}

def test_declared_cadence_and_not_evaluable_ok(tmp_path):
    p,lines,_=check(_fx(tmp_path),date(2026,12,31),_snap())
    assert p==[] and any("USD non_valutabile" in l for l in lines)

def test_stale_beyond_cadence_undeclared_blocks(tmp_path):
    s=_snap(); s["countries"]["EUR"]["series"][0]["published"]="2026-08-01"
    p,_,_=check(_fx(tmp_path),date(2026,12,31),s)
    assert any("oltre cadenza" in x for x in p)

def test_compared_without_comparable_definition_blocks(tmp_path):
    s=_snap(); s["countries"]["EUR"]["series"][0]["comparable"]=False
    p,_,_=check(_fx(tmp_path),date(2026,12,31),s)
    assert any("comparabile" in x for x in p)

def test_not_evaluable_with_judgment_blocks(tmp_path):
    s=_snap(); s["countries"]["USD"]["judgment"]="forte"
    p,_,_=check(_fx(tmp_path),date(2026,12,31),s)
    assert any("con giudizio" in x for x in p)

def test_lens_value_without_inventoried_source_blocks(tmp_path):
    s=_snap(); s["lens_slots"][0]["value"]=123
    p,_,_=check(_fx(tmp_path),date(2026,12,31),s)
    assert any("fonte non inventariata" in x for x in p)
