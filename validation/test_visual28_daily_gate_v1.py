import unittest
from datetime import date
from validation.visual28_daily_gate_v1 import previous_success
class TestDaily(unittest.TestCase):
    def runrow(self,id=1,conclusion="success",ts="2026-12-09T14:15:00Z"):
        return dict(id=id,head_branch="main",created_at=ts,status="completed",conclusion=conclusion)
    def job(self,conclusion="success",name="visual28_persist_checkpoint"):
        return dict(name=name,status="completed",conclusion=conclusion)
    def find(self,runs,jobs):
        return previous_success(runs,lambda _:jobs,date(2026,12,9),99)
    def test_completed(self):self.assertEqual(self.find([self.runrow()],[self.job()]),1)
    def test_preflight_not_persist(self):self.assertIsNone(self.find([self.runrow()],[self.job(name="visual28_public_preflight")]))
    def test_failed_or_skipped(self):
        for state in ("failure","skipped"):
            self.assertIsNone(self.find([self.runrow()],[self.job(state)]))
    def test_prior_date(self):self.assertIsNone(self.find([self.runrow(ts="2026-12-08T22:59:00Z")],[self.job()]))
    def test_rome_midnight(self):self.assertEqual(self.find([self.runrow(ts="2026-12-08T23:05:00Z")],[self.job()]),1)
    def test_self(self):self.assertIsNone(self.find([self.runrow(id=99)],[self.job()]))

    def test_morning_push_does_not_suppress_afternoon(self):
        r=self.runrow(ts="2026-12-09T12:15:00Z")
        self.assertIsNone(previous_success([r],lambda _:[self.job()],date(2026,12,9),99,afternoon_only=True))
    def test_afternoon_persist_suppresses_duplicate(self):
        r=self.runrow()
        self.assertEqual(previous_success([r],lambda _:[self.job()],date(2026,12,9),99,afternoon_only=True),1)
    def test_early_schedule_does_not_acquire(self):
        from validation.visual28_daily_gate_v1 import scheduled_decision
        r=self.runrow(ts="2026-12-09T05:03:00Z")
        self.assertEqual(scheduled_decision(r,[],lambda _:[],99),(False,None,"OUTSIDE_AFTERNOON_WINDOW"))
    def test_dst_afternoon(self):
        from validation.visual28_daily_gate_v1 import scheduled_decision
        r=self.runrow(ts="2026-07-08T13:15:00Z")
        self.assertEqual(scheduled_decision(r,[],lambda _:[],99),(True,None,"ACQUIRE"))
