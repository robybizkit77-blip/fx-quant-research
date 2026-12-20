import hashlib,io,unittest
from datetime import date
from validation.visual28_pages_delivery_v1 import verify
from validation.visual28_daily_gate_v1 import scheduled_decision
class Response(io.BytesIO):
    status=200
    def __init__(self,body,url):super().__init__(body);self.url=url
    def geturl(self):return self.url

class DeliveryTests(unittest.TestCase):
    def test_exact_bytes(self):
        raw=b"canonical"
        self.assertEqual(verify(hashlib.sha256(raw).hexdigest(),open_url=lambda req,**kw:Response(raw,req.full_url))["status"],"PUBLIC_BYTES_VERIFIED")
    def test_old_200_fails(self):
        with self.assertRaisesRegex(RuntimeError,"HASH_MISMATCH"):
            verify(hashlib.sha256(b"new").hexdigest(),attempts=2,open_url=lambda req,**kw:Response(b"old",req.full_url),sleep=lambda _:None)
    def test_cache_retry(self):
        raws=iter([b"old",b"new"])
        self.assertEqual(verify(hashlib.sha256(b"new").hexdigest(),attempts=2,open_url=lambda req,**kw:Response(next(raws),req.full_url),sleep=lambda _:None)["attempt"],2)
    def test_redirect_rejected(self):
        with self.assertRaisesRegex(RuntimeError,"Unexpected Pages HTTP response"):
            verify(hashlib.sha256(b"new").hexdigest(),attempts=1,open_url=lambda req,**kw:Response(b"new","https://example.com/"))
    def test_recover_only_publication(self):
        current=dict(id=9,head_branch="main",created_at="2026-12-21T14:47:00Z",status="in_progress")
        old=dict(id=1,head_branch="main",created_at="2026-12-21T14:15:00Z",status="completed",conclusion="failure")
        persisted=[dict(name="visual28_persist_checkpoint",status="completed",conclusion="success"),dict(name="visual28_request_pages",status="completed",conclusion="failure")]
        self.assertEqual(scheduled_decision(current,[old],lambda _:persisted,9),(False,1,"RECOVER_PUBLICATION"))
        self.assertEqual(scheduled_decision(current,[old],lambda _:[],9),(True,None,"ACQUIRE"))
    def test_recovery_success_deduplicates(self):
        current=dict(id=9,head_branch="main",created_at="2026-07-08T14:47:00Z",status="in_progress")
        old=dict(id=1,head_branch="main",created_at="2026-07-08T13:15:00Z",status="completed",conclusion="failure")
        recovery=dict(id=2,head_branch="main",created_at="2026-07-08T13:47:00Z",status="completed",conclusion="success")
        jobs={1:[dict(name="visual28_persist_checkpoint",status="completed",conclusion="success")],2:[dict(name="visual28_request_pages",status="completed",conclusion="success")]}
        self.assertEqual(scheduled_decision(current,[old,recovery],lambda n:jobs[n],9),(False,2,"AFTERNOON_ALREADY_VERIFIED"))
if __name__=="__main__":unittest.main()
