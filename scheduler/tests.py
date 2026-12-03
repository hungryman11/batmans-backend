from datetime import time

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from rest_framework.test import APIClient

from .models import (
    AcademicTerm,
    Course,
    CourseOffering,
    Department,
    Faculty,
    Instructor,
    Room,
    TimeSlot,
    TimetableApproval,
    TimetableEntry,
    TimetableVersion,
    VenueException,
    intervals_overlap,
)
from .serializers import TimetableEntrySerializer
from .services import invalidate_version_approvals, publish_version

User = get_user_model()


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
        with self.assertRaises(ValidationError): slot.full_clean()

    def test_weekends_are_rejected(self):
        slot = TimeSlot(weekday=5, starts_at=time(8, 0), ends_at=time(10, 0))
        with self.assertRaises(ValidationError): slot.full_clean()

    def test_operating_hours_are_rejected(self):
        slot = TimeSlot(weekday=TimeSlot.Weekday.MONDAY, starts_at=time(7, 0), ends_at=time(9, 0))
        with self.assertRaises(ValidationError): slot.full_clean()

    def test_partial_intervals_overlap(self):
        self.assertTrue(intervals_overlap(time(9, 0), time(11, 0), time(10, 0), time(12, 0)))
        self.assertFalse(intervals_overlap(time(9, 0), time(11, 0), time(11, 0), time(12, 0)))


class WorkflowAcceptanceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.faculty = Faculty.objects.create(code="SCI", name="Science")
        cls.department = Department.objects.create(faculty=cls.faculty, code="CSC", name="Computer Science")
        cls.other_department = Department.objects.create(faculty=cls.faculty, code="MAT", name="Mathematics")
        cls.term = AcademicTerm.objects.create(name="First Semester", year=2026)
        cls.hod_user = User.objects.create_user(username="hod", password="password")
        from .models import UserProfile
        UserProfile.objects.create(user=cls.hod_user, role=UserProfile.Role.HOD, department=cls.department)
        cls.other_hod = User.objects.create_user(username="other-hod", password="password")
        UserProfile.objects.create(user=cls.other_hod, role=UserProfile.Role.HOD, department=cls.other_department)
        cls.admin = User.objects.create_user(username="admin", password="password", is_staff=True)
        cls.lecturer = Instructor.objects.create(staff_id="L-001", full_name="Lecturer One", department=cls.department)
        cls.course = Course.objects.create(code="CSC101", title="Algorithms", department=cls.department)
        cls.offering = CourseOffering.objects.create(course=cls.course, term=cls.term, expected_enrollment=30, duration_minutes=120)
        cls.offering.lecturers.add(cls.lecturer)
        cls.room = Room.objects.create(code="SCI-01", building="Science", faculty=cls.faculty, capacity=50, room_type=Room.RoomType.CLASSROOM)
        cls.alternative = Room.objects.create(code="MAT-01", building="Math", faculty=cls.faculty, capacity=50, room_type=Room.RoomType.CLASSROOM)
        cls.slot = TimeSlot.objects.create(weekday=TimeSlot.Weekday.MONDAY, starts_at=time(8, 0), ends_at=time(10, 0))
        cls.version = TimetableVersion.objects.create(term=cls.term, name="Generated", created_by=cls.admin, status=TimetableVersion.Status.PENDING_REVIEW)
        cls.entry = TimetableEntry.objects.create(version=cls.version, offering=cls.offering, room=cls.room, slot=cls.slot)

    def test_hod_cannot_approve_version_without_own_department_entries(self):
        client = APIClient()
        client.force_authenticate(self.other_hod)
        response = client.post(f"/api/timetables/{self.version.pk}/approve/", {}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_hod_can_request_exception_with_authenticated_identity(self):
        client = APIClient()
        client.force_authenticate(self.hod_user)
        response = client.post("/api/venue-exceptions/", {
            "course_offering": self.offering.pk,
            "original_department": self.department.pk,
            "preferred_venue": self.room.pk,
            "alternative_venue": self.alternative.pk,
            "reason": "Faculty venues are full.",
            "timetable_version": self.version.pk,
        }, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(VenueException.objects.get(pk=response.data["id"]).requested_by, self.hod_user)

    def test_publication_requires_hod_and_admin_approvals(self):
        with self.assertRaises(ValidationError): publish_version(self.version)
        TimetableApproval.objects.create(version=self.version, role=TimetableApproval.Role.HOD, department=self.department, status=TimetableApproval.Status.APPROVED, approver=self.hod_user)
        with self.assertRaises(ValidationError): publish_version(self.version)
        TimetableApproval.objects.create(version=self.version, role=TimetableApproval.Role.ADMIN, status=TimetableApproval.Status.APPROVED, approver=self.admin)
        publish_version(self.version)
        self.assertEqual(self.version.status, TimetableVersion.Status.PUBLISHED)

    def test_material_change_invalidates_approved_workflow(self):
        hod_approval = TimetableApproval.objects.create(version=self.version, role=TimetableApproval.Role.HOD, department=self.department, status=TimetableApproval.Status.APPROVED, approver=self.hod_user)
        self.version.status = TimetableVersion.Status.PENDING_REVIEW
        self.version.save(update_fields=["status"])
        invalidate_version_approvals(self.version, "Entry changed")
        hod_approval.refresh_from_db()
        self.version.refresh_from_db()
        self.assertEqual(hod_approval.status, TimetableApproval.Status.PENDING)
        self.assertEqual(self.version.status, TimetableVersion.Status.DRAFT)

    def test_published_entries_are_immutable_through_serializer(self):
        self.version.status = TimetableVersion.Status.PUBLISHED
        self.version.save(update_fields=["status"])
        serializer = TimetableEntrySerializer(self.entry, data={"version": self.version.pk, "offering": self.offering.pk, "room": self.room.pk, "slot": self.slot.pk}, partial=True)
        self.assertFalse(serializer.is_valid())
        self.assertIn("Published timetable versions are immutable.", str(serializer.errors))
