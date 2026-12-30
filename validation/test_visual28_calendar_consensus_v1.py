import json, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.visual28_calendar_consensus_v1 import enrich, english

RECEIPT = {"schema":1,"as_of":"2026-12-30",
 "source":"ForexFactory/FairEconomy (fonte secondaria dichiarata)",
 "matched":{"2026-12-31|USD|Unemployment Claims":
   {"consensus":"188K","previous":"181K","feed_title":"Unemployment Claims"}}}
ROW = ["2026-12-31","14:30","USD","Richieste iniziali di sussidio","settimanale",
       "cal20_dol",False,None,None,None,"lavoro","","Data ufficiale"]
NV = ["2026-12-30","20:00","USD","Verbali FOMC","dicembre","cal20_fed",True,
      None,None,None,"comunicazione","","Data ufficiale"]

class Consensus(unittest.TestCase):
    def test_english_names(self):
        self.assertEqual(english("Richieste iniziali di sussidio")[0],"Unemployment Claims")
        self.assertEqual(english("Verbali FOMC")[0],"FOMC Meeting Minutes")
    def test_matched_fills_consensus_with_source(self):
        r = enrich([ROW], RECEIPT)[0]
        self.assertEqual((r[3],r[7],r[8]),("Unemployment Claims","188K","181K"))
        self.assertEqual(r[9], "faireconomy"); self.assertIn("secondaria", r[12]); self.assertIn("2026-12-30", r[12])
    def test_unmatched_stays_nv(self):
        r = enrich([NV], RECEIPT)[0]
        self.assertEqual(r[3],"FOMC Meeting Minutes")
        self.assertEqual(r[7:10],[None,None,None])
    def test_receipt_file_valid(self):
        p = Path(__file__).resolve().parents[1]/"tools/visual28_calendar_consensus_v1.json"
        rec = json.loads(p.read_text())
        self.assertTrue(all(h["consensus"] for h in rec["matched"].values()))
if __name__ == "__main__":
    unittest.main()
