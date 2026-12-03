from django.urls import include, path
from rest_framework.routers import DefaultRouter
from . import views
router=DefaultRouter()
for prefix, cls in [("faculties",views.FacultyViewSet),("departments",views.DepartmentViewSet),("profiles",views.UserProfileViewSet),("courses",views.CourseViewSet),("instructors",views.InstructorViewSet),("rooms",views.RoomViewSet),("time-slots",views.TimeSlotViewSet),("terms",views.AcademicTermViewSet),("cohorts",views.CohortViewSet),("shared-student-groups",views.SharedStudentGroupViewSet),("instructor-availability",views.InstructorAvailabilityViewSet),("offerings",views.CourseOfferingViewSet),("timetable-versions",views.TimetableVersionViewSet),("entries",views.TimetableEntryViewSet),("approvals",views.TimetableApprovalViewSet),("venue-exceptions",views.VenueExceptionViewSet),("audit-logs",views.AuditLogViewSet)]: router.register(prefix, cls)
urlpatterns=[path("",include(router.urls))]
