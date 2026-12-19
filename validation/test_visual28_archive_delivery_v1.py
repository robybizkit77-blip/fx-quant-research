"""Regression guard for canonical archive-only delivery; pilot still opt-in."""
import hashlib
import unittest
from tools.visual28_checkpoint_view import archive_status
from tools.visual28_live_build_v1 import build, SNAP, BOOT

class ArchiveDeliveryTests(unittest.TestCase):
    def test_pilot_unchanged_unless_boot_explicit(self):
        raw=b'<body><script id="snapshot" type="application/json">'+b'{"macro":{"USD":['+b','.join([b'{}']*1240)+b']}}</script></body>'
        pin=hashlib.sha256(raw).hexdigest()
        pilot=build(raw,[],b'',approved=pin)
        canonical=build(raw,[],b'',approved=pin,boot='')
        self.assertIn(BOOT.encode(),pilot)
        self.assertNotIn(b'Visual28LivePilot.refresh(D,verifiedSharedSeries)',canonical)
        self.assertEqual(SNAP.search(raw)[1],SNAP.search(canonical)[1])

    def test_date_follows_checkpoint_not_today_or_previous_edition(self):
        src=b'<div class="railfoot">Anteprima privata</div>\nconst r02Section=section;\nsection=function(id){const html=r02Section(id);return html+panel("Coerenza e aggiornamento", "6 dicembre");};\n'
        for stamp in ('18/12/2026','21/12/2026'):
            out=archive_status(src,stamp,'Archivio GitHub verificato '+stamp+' · 566.706 osservazioni')
            self.assertIn(('Archivio '+stamp).encode(),out)
            self.assertIn(('Archivio verificato · '+stamp).encode(),out)
            self.assertNotIn(b'6 dicembre',out)
            self.assertNotIn(b'Anteprima privata',out)
            self.assertIn(b'role="status"',out)

if __name__=='__main__':unittest.main()
