from datetime import time

from django.core.exceptions import ValidationError
from django.test import TestCase

from scheduler.models import Department, Faculty, TimeSlot, intervals_overlap


class SchedulingModelTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.faculty = Faculty.objects.create(code="SCI", name="Science")

    def test_time_slot_string(self):
        slot = TimeSlot.objects.create(weekday=TimeSlot.Weekday.MONDAY, starts_at=time(8, 0), ends_at=time(10, 0))
        self.assertEqual(str(slot), "Monday 08:00-10:00")

    def test_department_string(self):
        department = Department.objects.create(faculty=self.faculty, code="CSC", name="Computer Science")
        self.assertEqual(str(department), "CSC - Computer Science")

    def test_lunch_period_is_rejected(self):
        slot = TimeSlot(weekday=TimeSlot.Weekday.MONDAY, starts_at=time(11, 0), ends_at=time(13, 0))
        with self.assertRaises(ValidationError):
            slot.full_clean()

    def test_weekends_are_rejected(self):
        slot = TimeSlot(weekday=5, starts_at=time(8, 0), ends_at=time(10, 0))
        with self.assertRaises(ValidationError):
            slot.full_clean()

    def test_operating_hours_are_rejected(self):
        slot = TimeSlot(weekday=TimeSlot.Weekday.MONDAY, starts_at=time(7, 0), ends_at=time(9, 0))
        with self.assertRaises(ValidationError):
            slot.full_clean()

    def test_partial_intervals_overlap(self):
        self.assertTrue(intervals_overlap(time(9, 0), time(11, 0), time(10, 0), time(12, 0)))
        self.assertFalse(intervals_overlap(time(9, 0), time(11, 0), time(11, 0), time(12, 0)))
