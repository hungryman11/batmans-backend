from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .workflow import TimetableWorkflowViewSet, VenueExceptionWorkflowViewSet
router = DefaultRouter()
router.register("timetables", TimetableWorkflowViewSet, basename="timetable-workflow")
router.register("venue-exceptions", VenueExceptionWorkflowViewSet, basename="venue-exception-workflow")
urlpatterns = [path("", include(router.urls))]
