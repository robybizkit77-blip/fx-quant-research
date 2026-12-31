import json, sys
from datetime import date
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools/rates_section"))
from check_rates_section import check
def _fx(tmp_path):
    (tmp_path/"tools/rates_labels").mkdir(parents=True); (tmp_path/"validation").mkdir()
    (tmp_path/"tools/rates_labels/rates_labels.py").write_text("x")
    (tmp_path/"tools/visual28_rates_narrative_v1.py").write_text("x")
    (tmp_path/"validation/visual28_checkpoint_lock_v1.json").write_text(json.dumps({"run":1,"release_tag":"t","html_sha256":"h"}))
    return tmp_path
def test_gbp_pause_not_red(tmp_path):
    p,lines,_=check(_fx(tmp_path),date(2026,12,31),{"GBP":"2026-12-17","USD":"2026-12-30"},{"CAD":"WITHHELD"})
    assert p==[] and any("pausa" in l for l in lines)
def test_true_delay_blocks(tmp_path):
    p,_,_=check(_fx(tmp_path),date(2026,12,31),{"USD":"2026-12-01"})
    assert any("USD ritardo vero" in x for x in p)
def test_ois_withheld_as_official_blocks(tmp_path):
    p,_,_=check(_fx(tmp_path),date(2026,12,31),{},{"CAD":"OFFICIAL"})
    assert any("withheld" in x for x in p)
def test_declared_holes_not_block(tmp_path):
    p,lines,_=check(_fx(tmp_path),date(2026,12,31),{"NZD":"2026-12-01","CHF":"2026-09-30"})
    assert p==[] and sum("buco dichiarato" in l for l in lines)==2
