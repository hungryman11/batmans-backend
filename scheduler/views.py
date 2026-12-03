from rest_framework import viewsets
from .models import *
from .permissions import ScopedAcademicPermission, AdminOnly
from .serializers import *

class BaseViewSet(viewsets.ModelViewSet):
    permission_classes = [ScopedAcademicPermission]
    def get_queryset(self):
        qs = super().get_queryset()
        profile = getattr(self.request.user, "profile", None)
        if getattr(profile, "role", None) != "hod": return qs
        dept = profile.department_id
        model = qs.model.__name__
        filters = {
            "Department": {"pk": dept}, "Course": {"department_id": dept}, "Instructor": {"department_id": dept},
            "Cohort": {"department_id": dept}, "CourseOffering": {"course__department_id": dept},
            "TimetableEntry": {"offering__course__department_id": dept}, "VenueException": {"original_department_id": dept},
            "TimetableApproval": {"department_id": dept}, "TimetableVersion": {"entries__offering__course__department_id": dept},
        }
        return qs.filter(**filters[model]).distinct() if model in filters else qs
    def _department_id(self, data):
        value = data.get("department")
        if value is not None: return value.pk
        value = data.get("original_department")
        if value is not None: return value.pk
        value = data.get("course")
        if value is not None: return value.department_id
        value = data.get("offering") or data.get("course_offering")
        if value is not None: return value.course.department_id
        return None
    def _assert_hod_scope(self, data):
        profile = getattr(self.request.user, "profile", None)
        if getattr(profile, "role", None) == "hod" and self._department_id(data) not in (None, profile.department_id):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("HOD access is restricted to the assigned department.")
    def perform_create(self, serializer):
        self._assert_hod_scope(serializer.validated_data)
        serializer.save()
    def perform_update(self, serializer):
        self._assert_hod_scope(serializer.validated_data)
        serializer.save()

class FacultyViewSet(BaseViewSet): queryset=Faculty.objects.all(); serializer_class=FacultySerializer
class DepartmentViewSet(BaseViewSet): queryset=Department.objects.all(); serializer_class=DepartmentSerializer
class UserProfileViewSet(BaseViewSet): queryset=UserProfile.objects.all(); serializer_class=UserProfileSerializer; permission_classes=[AdminOnly]
class CourseViewSet(BaseViewSet): queryset=Course.objects.select_related("department"); serializer_class=CourseSerializer
class InstructorViewSet(BaseViewSet): queryset=Instructor.objects.all(); serializer_class=InstructorSerializer
class RoomViewSet(BaseViewSet): queryset=Room.objects.all(); serializer_class=RoomSerializer
class TimeSlotViewSet(BaseViewSet): queryset=TimeSlot.objects.all(); serializer_class=TimeSlotSerializer
class AcademicTermViewSet(BaseViewSet): queryset=AcademicTerm.objects.all(); serializer_class=AcademicTermSerializer
class CohortViewSet(BaseViewSet): queryset=Cohort.objects.all(); serializer_class=CohortSerializer
class SharedStudentGroupViewSet(BaseViewSet): queryset=SharedStudentGroup.objects.all(); serializer_class=SharedStudentGroupSerializer
class InstructorAvailabilityViewSet(BaseViewSet): queryset=InstructorAvailability.objects.all(); serializer_class=InstructorAvailabilitySerializer
class CourseOfferingViewSet(BaseViewSet): queryset=CourseOffering.objects.all(); serializer_class=CourseOfferingSerializer
class TimetableVersionViewSet(BaseViewSet):
    queryset=TimetableVersion.objects.all(); serializer_class=TimetableVersionSerializer
    def perform_create(self, serializer): serializer.save(created_by=self.request.user)
    def perform_update(self, serializer):
        if serializer.instance.status == TimetableVersion.Status.PUBLISHED: raise serializers.ValidationError("Published timetable versions are immutable.")
        serializer.save()
class TimetableEntryViewSet(BaseViewSet):
    queryset=TimetableEntry.objects.all(); serializer_class=TimetableEntrySerializer
    def perform_update(self, serializer):
        if serializer.instance.version.status == TimetableVersion.Status.PUBLISHED: raise serializers.ValidationError("Published timetable entries are immutable.")
        serializer.save()
    def perform_destroy(self, instance):
        if instance.version.status == TimetableVersion.Status.PUBLISHED: raise serializers.ValidationError("Published timetable entries are immutable.")
        instance.delete()
class TimetableApprovalViewSet(viewsets.ReadOnlyModelViewSet): queryset=TimetableApproval.objects.all(); serializer_class=TimetableApprovalSerializer; permission_classes=[ScopedAcademicPermission]
class VenueExceptionViewSet(BaseViewSet):
    queryset=VenueException.objects.all(); serializer_class=VenueExceptionSerializer
    def perform_create(self, serializer):
        self._assert_hod_scope(serializer.validated_data)
        serializer.save(requested_by=self.request.user)
class AuditLogViewSet(viewsets.ReadOnlyModelViewSet): queryset=AuditLog.objects.all(); serializer_class=AuditLogSerializer; permission_classes=[AdminOnly]
