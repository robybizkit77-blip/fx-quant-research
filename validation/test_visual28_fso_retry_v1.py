"""Offline regression checks for official source retry and error provenance."""
import unittest
from datetime import date
from unittest.mock import patch,MagicMock
from urllib.error import URLError,HTTPError
from validation import visual28_liquidity_batch_v1 as network
from validation import visual28_swiss_jobs_sdmx_v1 as jobs

URL="https://statistik.admin.ch/en/asset/37030901"
def response(url=URL):
    r=MagicMock()
    r.__enter__.return_value=r
    r.status=200;r.url=url;r.read.return_value=b"data"
    return r

class Retry(unittest.TestCase):
    def setUp(self):
        network._fso_retry_budget.clear()
        p=patch.object(network.time,"sleep")
        p.start();self.addCleanup(p.stop)
    def test_temporary_timeout_retries_once(self):
        with patch.object(network.urllib.request,"urlopen",side_effect=[URLError(TimeoutError("timeout")),response()]) as get:
            self.assertEqual(network.get(URL)[0],b"data")
            self.assertEqual(get.call_count,2)
    def test_persistent_timeout_keeps_failure_and_budget(self):
        with patch.object(network.urllib.request,"urlopen",side_effect=TimeoutError("timeout")) as get:
            for _ in range(3):
                with self.assertRaises(TimeoutError):network.get(URL)
            self.assertEqual(get.call_count,5)
    def test_non_fso_does_not_retry(self):
        with patch.object(network.urllib.request,"urlopen",side_effect=TimeoutError()) as get:
            with self.assertRaises(TimeoutError):network.get("https://www.rba.gov.au/")
            self.assertEqual(get.call_count,1)
    def test_forbidden_does_not_retry(self):
        with patch.object(network.urllib.request,"urlopen",side_effect=HTTPError(URL,403,"Forbidden",{},None)) as get:
            with self.assertRaises(HTTPError):network.get(URL)
            self.assertEqual(get.call_count,1)
    def test_redirect_identity_never_bypassed(self):
        with patch.object(network.urllib.request,"urlopen",return_value=response("https://example.com/")) as get:
            with self.assertRaises(Exception):network.get(URL)
            self.assertEqual(get.call_count,1)
    def test_swiss_error_keeps_endpoint_and_no_mutation(self):
        with patch.object(jobs,"pack",side_effect=TimeoutError("timed out")):
            ev=jobs.acquire(date(2026,12,17))
        self.assertIn("archive: timed out",ev["error"])
        data={}
        rows,receipt=jobs.promote(data,{},ev,set())
        self.assertEqual((rows,data,receipt["verified"]),([],{},0))
        self.assertIn("archive: timed out",receipt["rows"][0]["reason"])

if __name__=="__main__":
    unittest.main()
