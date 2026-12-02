import copy,json,unittest
from audit_upstream import audit,DIRECT,DERIVED
from sync_guard import sha
COMMIT="a"*40
class TestAudit(unittest.TestCase):
 def setUp(self):
  self.files={k+".json":json.dumps({"test":k}).encode() for k in DIRECT|DERIVED}
  self.manifest={"schema":"GMFQ_LIVE_DATA_MANIFEST_V2","status":"PASS","failures":[],"direct_section_count":len(DIRECT),"derived_section_count":len(DERIVED),"sections":[{"key":k,"file":k+".json","mode":"DIRECT_SINGLE_PART" if k in DIRECT else "DERIVED_BUILDER_REQUIRED","direct_update_allowed":k in DIRECT,"bytes":len(self.files[k+".json"]),"sha256":sha(self.files[k+".json"])} for k in sorted(DIRECT|DERIVED)]}
 def fetch(self,url):
  self.assertIn(COMMIT,url)
  name=url.rsplit("/",1)[-1]
  return json.dumps(self.manifest).encode() if name=="manifest.v2.json" else self.files[name]
 def test_all_files(self):
  rows,payloads=audit(self.fetch,COMMIT);self.assertEqual(len(rows),14);self.assertEqual(set(payloads),DIRECT|DERIVED);self.assertTrue(all(not r["automatic_publication"] for r in rows))
 def test_changed_bytes(self):
  self.files["D.json"]=b"{}"
  with self.assertRaisesRegex(ValueError,"checksum"):audit(self.fetch,COMMIT)
 def test_derived_write_denied(self):
  next(e for e in self.manifest["sections"] if e["key"] in DERIVED)["direct_update_allowed"]=True
  with self.assertRaisesRegex(ValueError,"policy"):audit(self.fetch,COMMIT)
 def test_missing_section(self):
  self.manifest["sections"].pop()
  with self.assertRaisesRegex(ValueError,"section set"):audit(self.fetch,COMMIT)
 def test_bad_path(self):
  self.manifest["sections"][0]["file"]="../bad.json"
  with self.assertRaisesRegex(ValueError,"path"):audit(self.fetch,COMMIT)
 def test_failed_manifest(self):
  self.manifest["status"]="FAIL"
  with self.assertRaisesRegex(ValueError,"manifest not passed"):audit(self.fetch,COMMIT)
 def test_bad_commit(self):
  with self.assertRaisesRegex(ValueError,"invalid commit"):audit(self.fetch,"main")
if __name__=="__main__":unittest.main()
