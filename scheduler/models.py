from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q

class Faculty(models.Model):
    name = models.CharField(max_length=160)
    code = models.CharField(max_length=20, unique=True)
    def __str__(self): return f"{self.code} - {self.name}"

class Department(models.Model):
    faculty = models.ForeignKey(Faculty, on_delete=models.PROTECT, related_name="departments")
    name = models.CharField(max_length=160)
    code = models.CharField(max_length=20, unique=True)
    requires_faculty_venues = models.BooleanField(default=False)
    def __str__(self): return f"{self.code} - {self.name}"

class UserProfile(models.Model):
    class Role(models.TextChoices):
        ADMIN = "admin", "Administrator"
        HOD = "hod", "Head of Department"
        STAFF = "staff", "Staff"
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.STAFF)
    department = models.ForeignKey(Department, on_delete=models.PROTECT, null=True, blank=True, related_name="users")
    def clean(self):
        if self.role == self.Role.HOD and not self.department_id:
            raise ValidationError({"department": "An HOD must be assigned to a department."})
    def __str__(self): return f"{self.user.get_username()} ({self.get_role_display()})"

class Course(models.Model):
    code = models.CharField(max_length=30, unique=True)
    title = models.CharField(max_length=200)
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="courses")
    credit_units = models.PositiveSmallIntegerField(default=3, validators=[MinValueValidator(1)])
    level = models.PositiveSmallIntegerField(default=100)
    def __str__(self): return f"{self.code} - {self.title}"

class Instructor(models.Model):
    staff_id = models.CharField(max_length=40, unique=True)
    full_name = models.CharField(max_length=160)
    email = models.EmailField(blank=True)
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="instructors")
    active = models.BooleanField(default=True)
    def __str__(self): return f"{self.staff_id} - {self.full_name}"

class Room(models.Model):
    class RoomType(models.TextChoices):
        CLASSROOM = "classroom", "Classroom"
        LAB = "lab", "Laboratory"
        THEATRE = "theatre", "Theatre"
        AUDITORIUM = "auditorium", "Auditorium"
        EVENT_CENTRE = "event_centre", "Event Centre"
    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=160, blank=True)
    building = models.CharField(max_length=120)
    faculty = models.ForeignKey(Faculty, on_delete=models.PROTECT, null=True, blank=True, related_name="rooms")
    capacity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    room_type = models.CharField(max_length=20, choices=RoomType.choices, default=RoomType.CLASSROOM)
    active = models.BooleanField(default=True)
    is_shared = models.BooleanField(default=True)
    def __str__(self): return f"{self.code} ({self.building})"

class TimeSlot(models.Model):
    class Weekday(models.IntegerChoices):
        MONDAY=0,"Monday"; TUESDAY=1,"Tuesday"; WEDNESDAY=2,"Wednesday"; THURSDAY=3,"Thursday"; FRIDAY=4,"Friday"
    weekday = models.PositiveSmallIntegerField(choices=Weekday.choices)
    starts_at = models.TimeField()
    ends_at = models.TimeField()
    class Meta:
        ordering = ["weekday", "starts_at"]
        constraints = [models.CheckConstraint(condition=Q(ends_at__gt=models.F("starts_at")), name="slot_end_after_start")]
    def clean(self):
        from datetime import time
        if self.weekday > 4: raise ValidationError("Scheduling is restricted to Monday through Friday.")
        if self.starts_at < time(8) or self.ends_at > time(19): raise ValidationError("Time slots must fall between 08:00 and 19:00.")
        if self.starts_at < time(13) and self.ends_at > time(12): raise ValidationError("The 12:00-13:00 lunch period cannot contain classes.")
    def __str__(self): return f"{self.get_weekday_display()} {self.starts_at:%H:%M}-{self.ends_at:%H:%M}"

class AcademicTerm(models.Model):
    name = models.CharField(max_length=80)
    year = models.PositiveIntegerField()
    is_current = models.BooleanField(default=False)
    class Meta: constraints = [models.UniqueConstraint(fields=["name", "year"], name="unique_term_year")]
    def __str__(self): return f"{self.name} {self.year}"

class Cohort(models.Model):
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="cohorts")
    name = models.CharField(max_length=120)
    level = models.PositiveSmallIntegerField(default=100)
    size = models.PositiveIntegerField(default=1)
    shared_key = models.CharField(max_length=80, blank=True)
    class Meta: constraints = [models.UniqueConstraint(fields=["department", "name"], name="unique_department_cohort")]
    def __str__(self): return f"{self.department.code} - {self.name}"

class CourseOffering(models.Model):
    course = models.ForeignKey(Course, on_delete=models.PROTECT, related_name="offerings")
    term = models.ForeignKey(AcademicTerm, on_delete=models.PROTECT, related_name="offerings")
    lecturers = models.ManyToManyField(Instructor, related_name="offerings")
    cohorts = models.ManyToManyField(Cohort, blank=True, related_name="offerings")
    expected_enrollment = models.PositiveIntegerField(default=1)
    sessions_per_week = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1)])
    duration_minutes = models.PositiveSmallIntegerField(default=120, validators=[MinValueValidator(1)])
    preferred_room_type = models.CharField(max_length=20, choices=Room.RoomType.choices, default=Room.RoomType.CLASSROOM)
    class Meta: constraints = [models.UniqueConstraint(fields=["course", "term"], name="one_offering_per_course_term")]
    def __str__(self): return f"{self.course.code} - {self.term}"

class SharedStudentGroup(models.Model):
    name = models.CharField(max_length=120, unique=True)
    cohorts = models.ManyToManyField(Cohort, related_name="shared_student_groups")
    def __str__(self): return self.name

class InstructorAvailability(models.Model):
    instructor = models.ForeignKey(Instructor, on_delete=models.CASCADE, related_name="availability")
    weekday = models.PositiveSmallIntegerField(choices=TimeSlot.Weekday.choices)
    starts_at = models.TimeField()
    ends_at = models.TimeField()
    is_available = models.BooleanField(default=True)
    class Meta:
        constraints = [models.CheckConstraint(condition=Q(ends_at__gt=models.F("starts_at")), name="availability_end_after_start")]
    def __str__(self): return f"{self.instructor} {self.weekday} {self.starts_at}-{self.ends_at}"

class TimetableVersion(models.Model):
    class Status(models.TextChoices):
        DRAFT="draft","Draft"; PENDING_REVIEW="pending_review","Pending HOD Review"; PUBLISHED="published","Published"; ARCHIVED="archived","Archived"
    term = models.ForeignKey(AcademicTerm, on_delete=models.PROTECT, related_name="timetable_versions")
    name = models.CharField(max_length=160)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_timetable_versions")
    created_at = models.DateTimeField(auto_now_add=True)
    published_at = models.DateTimeField(null=True, blank=True)
    def __str__(self): return f"{self.name} ({self.get_status_display()})"

class TimetableEntry(models.Model):
    version = models.ForeignKey(TimetableVersion, on_delete=models.CASCADE, related_name="entries")
    offering = models.ForeignKey(CourseOffering, on_delete=models.CASCADE, related_name="entries")
    room = models.ForeignKey(Room, on_delete=models.PROTECT, related_name="entries")
    slot = models.ForeignKey(TimeSlot, on_delete=models.PROTECT, related_name="entries")
    notes = models.TextField(blank=True)
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["version", "offering", "slot"], name="version_offering_slot_unique"),
            models.UniqueConstraint(fields=["version", "room", "slot"], name="version_room_slot_unique"),
        ]
    def __str__(self): return f"{self.offering} - {self.slot}"

class TimetableApproval(models.Model):
    class Role(models.TextChoices): HOD = "hod", "HOD"; ADMIN = "admin", "Administrator"
    class Status(models.TextChoices): PENDING = "pending", "Pending"; APPROVED = "approved", "Approved"; REJECTED = "rejected", "Rejected"
    version = models.ForeignKey(TimetableVersion, on_delete=models.CASCADE, related_name="approvals")
    role = models.CharField(max_length=10, choices=Role.choices)
    department = models.ForeignKey(Department, on_delete=models.PROTECT, null=True, blank=True, related_name="timetable_approvals")
    approver = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="timetable_approvals")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    comments = models.TextField(blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["version", "role", "department"], name="unique_version_approval_scope")]

class VenueException(models.Model):
    class Status(models.TextChoices):
        PENDING="pending","Pending"; APPROVED="approved","Approved"; REJECTED="rejected","Rejected"; WITHDRAWN="withdrawn","Withdrawn"
    course_offering = models.ForeignKey(CourseOffering, on_delete=models.PROTECT, related_name="venue_exceptions")
    original_department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="venue_exceptions")
    preferred_venue = models.ForeignKey(Room, on_delete=models.PROTECT, related_name="preferred_exceptions")
    alternative_venue = models.ForeignKey(Room, on_delete=models.PROTECT, related_name="alternative_exceptions")
    reason = models.TextField()
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="requested_venue_exceptions")
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="approved_venue_exceptions")
    timetable_version = models.ForeignKey(TimetableVersion, on_delete=models.PROTECT, related_name="venue_exceptions")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    hod_reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="reviewed_venue_exceptions")
    hod_reviewed_at = models.DateTimeField(null=True, blank=True)
    def clean(self):
        if self.preferred_venue_id == self.alternative_venue_id: raise ValidationError("The alternative venue must differ from the preferred venue.")
        if self.status == self.Status.APPROVED and not self.approved_by_id: raise ValidationError("An approved exception must record the approving administrator.")

class AuditLog(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="audit_events")
    action = models.CharField(max_length=80)
    entity_type = models.CharField(max_length=80)
    entity_id = models.CharField(max_length=64)
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ["-created_at"]
    def __str__(self): return f"{self.action} {self.entity_type}:{self.entity_id}"


def intervals_overlap(start_a, end_a, start_b, end_b):
    return start_a < end_b and start_b < end_a

def validate_entry_conflicts(entry, *, exclude_pk=None):
    from django.core.exceptions import ValidationError
    from .models import TimetableEntry
    for other in TimetableEntry.objects.filter(version=entry.version, slot__weekday=entry.slot.weekday).exclude(pk=exclude_pk):
        if not intervals_overlap(entry.slot.starts_at, entry.slot.ends_at, other.slot.starts_at, other.slot.ends_at):
            continue
        if entry.room_id == other.room_id:
            raise ValidationError("Room is occupied by an overlapping timetable entry.")
        if set(entry.offering.lecturers.values_list("id", flat=True)) & set(other.offering.lecturers.values_list("id", flat=True)):
            raise ValidationError("A lecturer is assigned to overlapping timetable entries.")
        entry_groups = set(entry.offering.cohorts.values_list("id", flat=True))
        other_groups = set(other.offering.cohorts.values_list("id", flat=True))
        shared = set(SharedStudentGroup.objects.filter(cohorts__in=entry_groups).values_list("id", flat=True)) & set(SharedStudentGroup.objects.filter(cohorts__in=other_groups).values_list("id", flat=True))
        if entry_groups & other_groups or shared:
            raise ValidationError("Student cohorts or shared-student groups have an overlapping class.")
