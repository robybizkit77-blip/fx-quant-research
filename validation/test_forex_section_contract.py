import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/forex_section"))
from check_forex_section import check

def _fixture(tmp_path, home="fxq-forex-home Cosa guardo domani YTD"):
    (tmp_path/"tools").mkdir(); (tmp_path/"validation").mkdir()
    (tmp_path/"tools/visual28_forex_home_v1.py").write_text(home)
    (tmp_path/"validation/visual28_checkpoint_lock_v1.json").write_text(
        json.dumps({"run":1,"release_tag":"t","html_sha256":"h"}))
    return tmp_path

def test_ok(tmp_path):
    problems,_ = check(_fixture(tmp_path)); assert problems == []

def test_missing_ytd_blocks(tmp_path):
    problems,_ = check(_fixture(tmp_path, "fxq-forex-home Cosa guardo domani"))
    assert any("YTD" in p for p in problems)

def test_foreign_font_blocks(tmp_path):
    problems,_ = check(_fixture(tmp_path, "fxq-forex-home Cosa guardo domani YTD Georgia"))
    assert any("Georgia" in p for p in problems)
