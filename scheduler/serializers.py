from rest_framework import serializers
from .models import (AcademicTerm, AuditLog, Cohort, Course, CourseOffering, Department,
                     Faculty, Instructor, InstructorAvailability, Room, SharedStudentGroup,
                     TimeSlot, TimetableApproval, TimetableEntry, TimetableVersion,
                     UserProfile, VenueException)

class FacultySerializer(serializers.ModelSerializer):
    class Meta: model = Faculty; fields = ["id", "name", "code"]
class DepartmentSerializer(serializers.ModelSerializer):
    class Meta: model = Department; fields = ["id", "faculty", "name", "code", "requires_faculty_venues"]
class UserProfileSerializer(serializers.ModelSerializer):
    class Meta: model = UserProfile; fields = ["id", "user", "role", "department"]
class CourseSerializer(serializers.ModelSerializer):
    class Meta: model = Course; fields = ["id", "code", "title", "department", "credit_units", "level"]
class InstructorSerializer(serializers.ModelSerializer):
    class Meta: model = Instructor; fields = ["id", "staff_id", "full_name", "email", "department", "active"]
class RoomSerializer(serializers.ModelSerializer):
    class Meta: model = Room; fields = ["id", "code", "name", "building", "faculty", "capacity", "room_type", "active", "is_shared"]
class TimeSlotSerializer(serializers.ModelSerializer):
    class Meta: model = TimeSlot; fields = ["id", "weekday", "starts_at", "ends_at"]
    def validate(self, attrs):
        instance = self.instance or TimeSlot(**attrs)
        for key, value in attrs.items(): setattr(instance, key, value)
        instance.clean()
        return attrs
class AcademicTermSerializer(serializers.ModelSerializer):
    class Meta: model = AcademicTerm; fields = ["id", "name", "year", "is_current"]
class CohortSerializer(serializers.ModelSerializer):
    class Meta: model = Cohort; fields = ["id", "department", "name", "level", "size", "shared_key"]
class SharedStudentGroupSerializer(serializers.ModelSerializer):
    class Meta: model = SharedStudentGroup; fields = ["id", "name", "cohorts"]
class InstructorAvailabilitySerializer(serializers.ModelSerializer):
    class Meta: model = InstructorAvailability; fields = ["id", "instructor", "weekday", "starts_at", "ends_at", "is_available"]
class CourseOfferingSerializer(serializers.ModelSerializer):
    class Meta:
        model = CourseOffering
        fields = ["id", "course", "term", "lecturers", "cohorts", "expected_enrollment", "sessions_per_week", "duration_minutes", "preferred_room_type"]
    def validate_lecturers(self, lecturers):
        if not lecturers or any(not lecturer.active for lecturer in lecturers):
            raise serializers.ValidationError("Every offering must have at least one active lecturer.")
        return lecturers
    def validate(self, attrs):
        course = attrs.get("course", getattr(self.instance, "course", None))
        cohorts = attrs.get("cohorts")
        if course and cohorts and any(cohort.department_id != course.department_id for cohort in cohorts):
            raise serializers.ValidationError("Offering cohorts must belong to the course department.")
        return attrs
class TimetableVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = TimetableVersion
        fields = ["id", "term", "name", "status", "created_by", "created_at", "published_at"]
        read_only_fields = ["status", "created_by", "created_at", "published_at"]
class TimetableEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = TimetableEntry
        fields = ["id", "version", "offering", "room", "slot", "notes"]
    def validate(self, attrs):
        offering = attrs.get("offering", getattr(self.instance, "offering", None))
        room = attrs.get("room", getattr(self.instance, "room", None))
        version = attrs.get("version", getattr(self.instance, "version", None))
        if version and version.status == TimetableVersion.Status.PUBLISHED:
            raise serializers.ValidationError("Published timetable versions are immutable.")
        if offering and room:
            if room.capacity < offering.expected_enrollment or room.room_type != offering.preferred_room_type:
                raise serializers.ValidationError("Room does not satisfy capacity and room-type requirements.")
        return attrs
class TimetableApprovalSerializer(serializers.ModelSerializer):
    class Meta:
        model = TimetableApproval
        fields = ["id", "version", "role", "department", "approver", "status", "comments", "decided_at"]
        read_only_fields = ["approver", "status", "decided_at"]
class VenueExceptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = VenueException
        fields = ["id", "course_offering", "original_department", "preferred_venue", "alternative_venue", "reason", "requested_by", "approved_by", "timetable_version", "status", "created_at", "decided_at", "hod_reviewed_by", "hod_reviewed_at"]
        read_only_fields = ["requested_by", "approved_by", "status", "created_at", "decided_at", "hod_reviewed_by", "hod_reviewed_at"]
    def validate(self, attrs):
        preferred = attrs.get("preferred_venue")
        alternative = attrs.get("alternative_venue")
        offering = attrs.get("course_offering")
        if preferred and alternative and preferred.pk == alternative.pk:
            raise serializers.ValidationError("The alternative venue must differ from the preferred venue.")
        if offering and alternative and (not alternative.active or alternative.capacity < offering.expected_enrollment or alternative.room_type != offering.preferred_room_type):
            raise serializers.ValidationError("Alternative venue fails active, capacity, or room-type requirements.")
        department = attrs.get("original_department")
        version = attrs.get("timetable_version")
        if offering and department and offering.course.department_id != department.pk:
            raise serializers.ValidationError("Exception department must match the course department.")
        if offering and version and offering.term_id != version.term_id:
            raise serializers.ValidationError("Exception version must belong to the offering's academic term.")
        return attrs
class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = ["id", "actor", "action", "entity_type", "entity_id", "details", "created_at"]
        read_only_fields = fields
