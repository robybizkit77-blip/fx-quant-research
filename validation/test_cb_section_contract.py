import json, sys
from datetime import date
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools/cb_section"))
from check_cb_section import check

def _fx(tmp_path):
    (tmp_path/"tools").mkdir(); (tmp_path/"validation").mkdir()
    for n in ("visual28_bank_desk_v1.py","visual28_bank_narrative_v1.py","visual28_pricing_panel_v1.py"):
        (tmp_path/"tools"/n).write_text("x")
    (tmp_path/"validation/visual28_checkpoint_lock_v1.json").write_text(
        json.dumps({"run":1,"release_tag":"t","html_sha256":"h"}))
    return tmp_path

def test_dates_and_declared_pricing_ok(tmp_path):
    p,lines,_=check(_fx(tmp_path),date(2026,12,31),{"USD":{
        "last_decision":"2026-12-10","next_meeting":"2027-01-27",
        "pricing":{"kind":"FUTURES","as_of":"2026-12-30","homogeneous":False,
                   "declared_nonhomogeneous":True}}})
    assert p==[] and "prossima=2027-01-27" in lines[0]

def test_past_next_meeting_blocks(tmp_path):
    p,_,_=check(_fx(tmp_path),date(2026,12,31),{"EUR":{
        "last_decision":"2026-12-18","next_meeting":"2026-12-18"}})
    assert any("non futura" in x for x in p)

def test_undeclared_nonhomogeneous_blocks(tmp_path):
    p,_,_=check(_fx(tmp_path),date(2026,12,31),{"GBP":{
        "last_decision":"2026-12-18","next_meeting":"2027-02-04",
        "pricing":{"kind":"PROXY","as_of":"2026-12-30","homogeneous":False}}})
    assert any("non dichiarato" in x for x in p)

def test_clean_probability_from_nonhomogeneous_blocks(tmp_path):
    p,_,_=check(_fx(tmp_path),date(2026,12,31),{"JPY":{
        "last_decision":"2026-12-19","next_meeting":"2027-01-23",
        "pricing":{"kind":"OIS","as_of":"2026-12-30","homogeneous":False,
                   "declared_nonhomogeneous":True,"probability":0.7}}})
    assert any("probabilita pulita" in x for x in p)
