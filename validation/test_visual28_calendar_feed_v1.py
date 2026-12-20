import datetime as dt
import json
import unittest
from tools.visual28_calendar_feed_v1 import parse_bea, parse_bls, BEA_KEYS

class TestOfficialFeeds(unittest.TestCase):
    def test_bea_dedup_and_rome_dst(self):
        raw=json.dumps({k:{"release_dates":["2027-01-07T13:30:00+00:00","2027-01-07T13:30:00+00:00","2027-07-07T12:30:00+00:00"]} for k in BEA_KEYS}).encode()
        rows=parse_bea(raw)
        self.assertEqual(len(rows),6)
        self.assertEqual({r["row"][1] for r in rows},{"14:30"})
        self.assertTrue(all(r["row"][7:10]==[None,None,None] for r in rows))
    def test_bea_reject_naive(self):
        with self.assertRaises(ValueError):
            parse_bea(json.dumps({k:{"release_dates":["2027-01-07T13:30:00"]} for k in BEA_KEYS}).encode())
    def test_bls_eastern_time(self):
        raw=b"BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nSUMMARY:Consumer Price Index for December 2026\r\nDTSTART;TZID=America/New_York:20270113T083000\r\nEND:VEVENT\r\nEND:VCALENDAR"
        self.assertEqual(parse_bls(raw)[0]["row"][:4],["2027-01-13","14:30","USD","CPI · inflazione al consumo"])
    def test_bls_reject_unknown_time(self):
        raw=b"BEGIN:VCALENDAR\nBEGIN:VEVENT\nSUMMARY:Consumer Price Index\nDTSTART:20270113T083000\nEND:VEVENT\nEND:VCALENDAR"
        with self.assertRaises(ValueError): parse_bls(raw)
    def test_bls_reject_html(self):
        with self.assertRaises(ValueError): parse_bls(b"<html>Forbidden</html>")
