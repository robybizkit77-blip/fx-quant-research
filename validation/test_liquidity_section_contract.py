import json, sys
from datetime import date
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools/liquidity_section"))
from check_liquidity_section import check

def _fx(tmp_path):
    (tmp_path/"tools").mkdir(parents=True); (tmp_path/"validation").mkdir()
    (tmp_path/"tools/visual28_liquidity_narrative_v1.py").write_text("x")
    (tmp_path/"validation/visual28_checkpoint_lock_v1.json").write_text(
        json.dumps({"run":1,"release_tag":"t","html_sha256":"h"}))
    return tmp_path

def _snap():
    return {"judgment":"normale","indicators":[
      {"name":"sofr","plane":"operativa","cadence":"daily","as_of":"2026-12-30",
       "quality":"ufficiale","declared":True,"used_for_judgment":True},
      {"name":"m2_usd","plane":"contesto","cadence":"monthly","as_of":"2026-11-30",
       "quality":"ufficiale","declared":True,"used_for_judgment":False},
      {"name":"proxy_eur","plane":"operativa","cadence":"weekly","as_of":"2026-12-24",
       "quality":"stimato","declared":True,"used_for_judgment":False}]}

def test_operative_fresh_and_context_declared_ok(tmp_path):
    p,lines,_=check(_fx(tmp_path),date(2026,12,31),_snap())
    assert p==[] and any("m2_usd piano=contesto" in l for l in lines)

def test_m2_as_fresh_signal_blocks(tmp_path):
    s=_snap(); s["indicators"][1]["used_for_judgment"]=True
    p,_,_=check(_fx(tmp_path),date(2026,12,31),s)
    assert any("segnale fresco" in x for x in p)

def test_stress_without_operative_indicators_blocks(tmp_path):
    s=_snap(); s["judgment"]="stress"; s["indicators"][0]["used_for_judgment"]=False
    p,_,_=check(_fx(tmp_path),date(2026,12,31),s)
    assert any("senza indicatori operativi" in x for x in p)

def test_undeclared_estimate_blocks(tmp_path):
    s=_snap(); s["indicators"][2]["declared"]=False
    p,_,_=check(_fx(tmp_path),date(2026,12,31),s)
    assert any("stimato non dichiarato" in x for x in p)

def test_stale_native_undeclared_blocks(tmp_path):
    s=_snap(); s["indicators"].append(
      {"name":"nativa_chf","plane":"contesto","cadence":"monthly",
       "as_of":"2026-09-30","quality":"ufficiale","declared":True,
       "used_for_judgment":False})
    p,_,_=check(_fx(tmp_path),date(2026,12,31),s)
    assert any("oltre cadenza" in x for x in p)
