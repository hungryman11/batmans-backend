from django.test import TestCase
from .models import Department, Instructor, Room, TimeSlot

class SchedulingModelTests(TestCase):
    def test_time_slot_string(self):
        slot = TimeSlot.objects.create(weekday=TimeSlot.Weekday.MONDAY, starts_at="08:00", ends_at="10:00")
        self.assertEqual(str(slot), "Monday 08:00-10:00")

    def test_department_string(self):
        self.assertEqual(str(Department.objects.create(code="CSC", name="Computer Science")), "CSC - Computer Science")
