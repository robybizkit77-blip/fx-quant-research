import json,sys
from datetime import date
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools/control_section"))
from check_control_section import check
def _fx(tmp_path):
    (tmp_path/"tools").mkdir(parents=True); (tmp_path/"validation").mkdir()
    (tmp_path/"tools/visual28_editorial_edition_v1.json").write_text(json.dumps(
      {"as_of":"2026-12-31","snapshot_sha256":"h","scope":{"control":{"title":"Titolo"}}}))
    (tmp_path/"validation/visual28_checkpoint_lock_v1.json").write_text(
      json.dumps({"run":1,"release_tag":"t","html_sha256":"h"}))
    return tmp_path
def _snap():
    return {"edition":{"as_of":"2026-12-31","archive_as_of":"2026-12-31",
      "declared_stale":False,"title":"Titolo",
      "hashes":{k:"h" for k in ("snapshot","pricing","curve","cot","calendar")}},
     "proofs":[{"section":"forex","as_of":"2026-12-31","text":"prova"}],
     "sections":[{"name":"forex","as_of":"2026-12-31","semaphore":"verde"}],
     "duplicates":[]}
def test_fresh_edition_dated_proofs_ok(tmp_path):
    p,lines,_=check(_fx(tmp_path),date(2026,12,31),_snap())
    assert p==[] and any("edizione as_of=2026-12-31" in l for l in lines)
def test_old_edition_undeclared_blocks(tmp_path):
    s=_snap(); s["edition"]["as_of"]="2026-12-20"
    p,_,_=check(_fx(tmp_path),date(2026,12,31),s)
    assert any("non dichiarata" in x for x in p)
def test_proof_without_date_blocks(tmp_path):
    s=_snap(); s["proofs"][0]["as_of"]=None
    p,_,_=check(_fx(tmp_path),date(2026,12,31),s)
    assert any("senza data" in x for x in p)
def test_duplication_blocks(tmp_path):
    s=_snap(); s["duplicates"]=["pricing riunioni"]
    p,_,_=check(_fx(tmp_path),date(2026,12,31),s)
    assert any("duplicazione" in x for x in p)
def test_missing_hash_blocks(tmp_path):
    s=_snap(); s["edition"]["hashes"]["cot"]=None
    p,_,_=check(_fx(tmp_path),date(2026,12,31),s)
    assert any("hash cot" in x for x in p)
