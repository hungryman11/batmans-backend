from rest_framework import serializers
from .models import *

class ModelSerializer(serializers.ModelSerializer):
    class Meta: fields = "__all__"
for name, model in [(n, globals()[n]) for n in ["Faculty","Department","UserProfile","Course","Instructor","Room","TimeSlot","AcademicTerm","Cohort","SharedStudentGroup","InstructorAvailability","CourseOffering","TimetableVersion","TimetableEntry","TimetableApproval","VenueException","AuditLog"]]:
    globals()[name+"Serializer"] = type(name+"Serializer", (ModelSerializer,), {"Meta": type("Meta", (), {"model": model, "fields": "__all__"})})

class TimeSlotSerializer(globals()["TimeSlotSerializer"]):
    def validate(self, attrs):
        instance = self.instance or TimeSlot(**attrs)
        for key, value in attrs.items(): setattr(instance, key, value)
        instance.clean()
        return attrs

class TimetableEntrySerializer(globals()["TimetableEntrySerializer"]):
    def validate(self, attrs):
        from .models import Room
        offering = attrs.get("offering", getattr(self.instance, "offering", None))
        room = attrs.get("room", getattr(self.instance, "room", None))
        if offering and room and room.capacity < offering.expected_enrollment:
            raise serializers.ValidationError("Room capacity is below expected enrollment.")
        if offering and room and room.room_type != offering.preferred_room_type:
            raise serializers.ValidationError("Room type does not satisfy the offering requirement.")
        return attrs

class TimetableApprovalSerializer(globals()["TimetableApprovalSerializer"]):
    def validate(self, attrs):
        request = self.context.get("request")
        profile = getattr(getattr(request, "user", None), "profile", None)
        is_admin = bool(request and (request.user.is_staff or getattr(profile, "role", None) == "admin"))
        role = attrs.get("role", getattr(self.instance, "role", None))
        status = attrs.get("status", getattr(self.instance, "status", "pending"))
        if role == "admin" and not is_admin:
            raise serializers.ValidationError("Only administrators may create administrator approvals.")
        if status in ("approved", "rejected") and not is_admin and role != "hod":
            raise serializers.ValidationError("Only an administrator or the relevant HOD may decide an approval.")
        if role == "hod" and not is_admin:
            department = attrs.get("department", getattr(self.instance, "department", None))
            if not department or department.pk != getattr(profile, "department_id", None):
                raise serializers.ValidationError("An HOD may only approve their own department.")
        return attrs

class VenueExceptionSerializer(globals()["VenueExceptionSerializer"]):
    def validate(self, attrs):
        request = self.context.get("request")
        status = attrs.get("status", getattr(self.instance, "status", "pending"))
        is_admin = bool(request and (request.user.is_staff or getattr(getattr(request.user, "profile", None), "role", None) == "admin"))
        if status in ("approved", "rejected") and not is_admin:
            raise serializers.ValidationError("Only administrators may approve or reject venue exceptions.")
        if attrs.get("alternative_venue") and attrs.get("preferred_venue") and attrs["alternative_venue"].pk == attrs["preferred_venue"].pk:
            raise serializers.ValidationError("The alternative venue must differ from the preferred venue.")
        if attrs.get("alternative_venue") and attrs.get("course_offering") and attrs["alternative_venue"].capacity < attrs["course_offering"].expected_enrollment:
            raise serializers.ValidationError("Alternative venue does not meet enrollment capacity.")
        return attrs
