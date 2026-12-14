from datetime import time
from types import SimpleNamespace

from django.test import SimpleTestCase

from scheduler.engine import evening_minutes, policy_valid, slot_minutes


class EnginePolicyTests(SimpleTestCase):
    def make_slot(self, *, weekday=0, starts_at=time(8, 0), ends_at=time(10, 0)):
        return SimpleNamespace(weekday=weekday, starts_at=starts_at, ends_at=ends_at)

    def test_valid_slot_uses_institutional_operating_window(self):
        self.assertTrue(policy_valid(self.make_slot()))
        self.assertFalse(policy_valid(self.make_slot(weekday=5)))
        self.assertFalse(policy_valid(self.make_slot(starts_at=time(7, 0))))
        self.assertFalse(policy_valid(self.make_slot(starts_at=time(11, 0), ends_at=time(13, 0))))

    def test_slot_minutes_matches_fixed_duration_calculation(self):
        self.assertEqual(slot_minutes(self.make_slot(starts_at=time(8, 0), ends_at=time(11, 0))), 180)

    def test_evening_minutes_only_counts_time_from_17_00(self):
        self.assertEqual(evening_minutes(self.make_slot(starts_at=time(16, 0), ends_at=time(18, 0))), 60)
        self.assertEqual(evening_minutes(self.make_slot(starts_at=time(8, 0), ends_at=time(10, 0))), 0)
