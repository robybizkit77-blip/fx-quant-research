import unittest
from validation.visual28_schedule_watchdog_v1 import decision
class TestWatchdog(unittest.TestCase):
    def runrow(self,id=1,ts="2026-12-10T15:07:00Z",event="schedule",status="completed",conclusion="success"):
        return dict(id=id,created_at=ts,head_branch="main",event=event,status=status,conclusion=conclusion)
    def persist(self,_):return [{"name":"visual28_persist_checkpoint","status":"completed","conclusion":"success"}]
    def test_missing(self):self.assertEqual(decision(self.runrow(),[],self.persist),("RECOVERY_REQUIRED",None))
    def test_morning(self):self.assertEqual(decision(self.runrow(),[self.runrow(ts="2026-12-10T13:10:00Z",event="push")],self.persist),("RECOVERY_REQUIRED",None))
    def test_success(self):self.assertEqual(decision(self.runrow(),[self.runrow(ts="2026-12-10T14:15:00Z")],self.persist),("ALREADY_VERIFIED",1))
    def test_running(self):self.assertEqual(decision(self.runrow(),[self.runrow(status="in_progress",conclusion=None)],self.persist),("ACTIVE_ACQUISITION",1))
    def test_failed(self):self.assertEqual(decision(self.runrow(),[self.runrow(conclusion="failure")],self.persist),("RECOVERY_REQUIRED",None))
    def test_preflight_only(self):self.assertEqual(decision(self.runrow(),[self.runrow()],lambda _: [{"name":"visual28_public_preflight","status":"completed","conclusion":"success"}]),("RECOVERY_REQUIRED",None))
