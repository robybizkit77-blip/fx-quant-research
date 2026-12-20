"""Calendar review invariants without access to the network."""
import unittest
from tools.visual28_calendar_review_v1 import apply_review

class TestCalendarReview(unittest.TestCase):
    def test_new_archive_is_left_unchanged(self):
        blob=b'const calendarEvents=[["2027-01-06","11:00","EUR"]];const calendarCoverage={"verified":"2027-01-05"};const calendarSources={};'
        self.assertEqual(apply_review(blob),blob)

    def test_missing_marker_is_not_silently_ignored(self):
        with self.assertRaises(ValueError):apply_review(b'const calendarEvents=[];')
