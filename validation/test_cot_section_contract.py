import importlib.util, json, pathlib, tempfile
spec = importlib.util.spec_from_file_location("chk", pathlib.Path(__file__).parent.parent/"tools/cot_section/check_cot_section.py")
chk = importlib.util.module_from_spec(spec); spec.loader.exec_module(chk)

def fixture(root):
    files = {
     "tools/cot_g8_append.py": "LEGACY_FUTURES_ONLY publicreporting.cftc.gov 104",
     "tools/visual28_cot_narrative_v1.py": "fxqCotReadV1 non riconciliato",
     "validation/visual28_cot_v1.py": "x",
     "validation/visual28_cot_dates_browser_v1.py": "x",
    }
    for rel, txt in files.items():
        p = root/rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(txt)
    lp = root/"validation/visual28_checkpoint_lock_v1.json"
    lp.write_text(json.dumps({"run":1,"release_tag":"t","html_sha256":"h"}))

def test_ok_dates_distinte():
    with tempfile.TemporaryDirectory() as d:
        r = pathlib.Path(d); fixture(r)
        problems, _ = chk.check(r, "2026-12-28", "2026-12-30")
        assert problems == [], problems

def test_rilascio_prima_posizioni_blocca():
    with tempfile.TemporaryDirectory() as d:
        r = pathlib.Path(d); fixture(r)
        problems, _ = chk.check(r, "2026-12-30", "2026-12-28")
        assert any("non successivo" in p for p in problems)

def test_gate_assente_blocca():
    with tempfile.TemporaryDirectory() as d:
        r = pathlib.Path(d); fixture(r)
        (r/"tools/cot_g8_append.py").unlink()
        problems, _ = chk.check(r)
        assert any("cot_g8_append" in p for p in problems)

if __name__ == "__main__":
    test_ok_dates_distinte(); test_rilascio_prima_posizioni_blocca(); test_gate_assente_blocca()
    print("3 test COT section OK")
