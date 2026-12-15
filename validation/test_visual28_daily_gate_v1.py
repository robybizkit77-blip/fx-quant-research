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

    def test_native_rome_slots_winter_and_summer(self):
        from validation.visual28_daily_gate_v1 import scheduled_decision
        for ts in ("2026-12-15T14:15:00Z", "2026-12-15T14:47:00Z",
                   "2026-07-14T13:15:00Z", "2026-07-14T13:47:00Z"):
            with self.subTest(ts=ts):
                self.assertEqual(scheduled_decision(self.runrow(ts=ts),[],lambda _:[],99),
                                 (True,None,"ACQUIRE"))

    def test_early_scheduler_does_not_override_real_rome_clock(self):
        from validation.visual28_daily_gate_v1 import scheduled_decision
        for ts in ("2026-12-15T11:43:00Z","2026-12-15T14:14:59Z",
                   "2026-07-14T13:14:59Z","2026-12-19T14:15:00Z"):
            with self.subTest(ts=ts):
                self.assertEqual(scheduled_decision(self.runrow(ts=ts),[],lambda _:[],99),
                                 (False,None,"OUTSIDE_AFTERNOON_WINDOW"))

    def test_late_recovery_deduplicates_verified_primary(self):
        from validation.visual28_daily_gate_v1 import scheduled_decision
        for first, later in (
            ("2026-12-15T14:15:00Z","2026-12-15T19:17:00Z"),
            ("2026-07-14T13:15:00Z","2026-07-14T18:17:00Z")):
            with self.subTest(first=first,later=later):
                self.assertEqual(
                    scheduled_decision(self.runrow(id=99,ts=later),[self.runrow(ts=first)],
                                       lambda _:[self.job()],99),
                    (False,1,"AFTERNOON_ALREADY_VERIFIED"))
