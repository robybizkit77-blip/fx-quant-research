"""Offline regression tests for the editorial edition integration."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from tools.visual28_editorial_v1 import ANCHOR, MARKER, SNAP, integrate_editorial, validate_edition

ROOT=Path(__file__).resolve().parents[1]/'tools'
def fixture(snapshot):
    return b'<html><head><style>.hero{background:url(data:image/png;base64,abc)}</style></head><body><script id="snapshot" type="application/json">'+snapshot+b'</script><script>void 0;'+ANCHOR+b'\n</script></body></html>'

class EditorialTests(unittest.TestCase):
    def stage(self, directory, snapshot):
        root=Path(directory)
        edition=json.loads((ROOT/'visual28_editorial_edition_v1.json').read_text())
        edition['snapshot_sha256']=hashlib.sha256(snapshot).hexdigest()
        (root/'visual28_editorial_edition_v1.json').write_text(json.dumps(edition))
        (root/'visual28_editorial_typography_v1.css').write_bytes((ROOT/'visual28_editorial_typography_v1.css').read_bytes())
        return root
    def test_exact_snapshot(self):
        src=fixture(b'{"macro":{}}')
        with tempfile.TemporaryDirectory() as d:
            root=self.stage(d,SNAP.search(src)[1])
            out,receipt=integrate_editorial(src,root)
            self.assertTrue(receipt['archive_match'])
            self.assertEqual(SNAP.search(src)[1],SNAP.search(out)[1])
            self.assertIn(b'.hero{background:url(data:image/png;base64,abc)}',out)
            self.assertIn(MARKER,out)
            self.assertIn(b'"archive_match": true',out)
            with self.assertRaises(ValueError):integrate_editorial(out,root)
    def test_new_snapshot_never_claims_fresh_edition(self):
        src=fixture(b'{"macro":{"USD":[]}}')
        with tempfile.TemporaryDirectory() as d:
            root=self.stage(d,b'{"macro":{}}')
            out,receipt=integrate_editorial(src,root)
            self.assertFalse(receipt['archive_match'])
            self.assertEqual(receipt['as_of'],'2026-12-16')
            self.assertIn(b'"archive_match": false',out)
            self.assertIn(b'in attesa di revisione del desk',out)
            self.assertEqual(SNAP.search(src)[1],SNAP.search(out)[1])
    def test_machine_language_not_accepted(self):
        edition=json.loads((ROOT/'visual28_editorial_edition_v1.json').read_text())
        edition['scope']['USD']['macro']='La velocità normalizzata sale a 12.'
        with self.assertRaises(ValueError):validate_edition(edition)
    def test_missing_anchor_fails(self):
        with tempfile.TemporaryDirectory() as d:
            root=self.stage(d,b'{"macro":{}}')
            with self.assertRaises(ValueError):integrate_editorial(fixture(b'{"macro":{}}').replace(ANCHOR,b''),root)
if __name__=='__main__':unittest.main()
