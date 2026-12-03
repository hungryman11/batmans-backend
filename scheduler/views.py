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
class TimetableVersionViewSet(BaseViewSet): queryset=TimetableVersion.objects.all(); serializer_class=TimetableVersionSerializer
class TimetableEntryViewSet(BaseViewSet): queryset=TimetableEntry.objects.all(); serializer_class=TimetableEntrySerializer
class TimetableApprovalViewSet(BaseViewSet): queryset=TimetableApproval.objects.all(); serializer_class=TimetableApprovalSerializer
class VenueExceptionViewSet(BaseViewSet): queryset=VenueException.objects.all(); serializer_class=VenueExceptionSerializer
class AuditLogViewSet(viewsets.ReadOnlyModelViewSet): queryset=AuditLog.objects.all(); serializer_class=AuditLogSerializer; permission_classes=[AdminOnly]
