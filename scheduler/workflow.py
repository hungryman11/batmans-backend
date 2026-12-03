from django.db import transaction
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from .engine import generate_timetable
from .models import AuditLog, CourseOffering, Department, TimetableApproval, TimetableVersion, VenueException
from .permissions import AdminOnly, ScopedAcademicPermission
from .serializers import TimetableVersionSerializer, VenueExceptionSerializer
from .services import invalidate_version_approvals, publish_version


def is_admin(user):
    return user.is_staff or getattr(getattr(user, "profile", None), "role", None) == "admin"


def audit(user, action_name, entity, details=None):
    return AuditLog.objects.create(actor=user, action=action_name, entity_type=entity.__class__.__name__, entity_id=str(entity.pk), details=details or {})


class TimetableWorkflowViewSet(viewsets.ViewSet):
    queryset = TimetableVersion.objects.all()
    serializer_class = TimetableVersionSerializer
    permission_classes = [IsAuthenticated]

    @action(detail=False, methods=["post"], permission_classes=[AdminOnly])
    @transaction.atomic
    def generate(self, request):
        term_id = request.data.get("term")
        name = request.data.get("name", "Generated timetable")
        if not term_id:
            return Response({"detail": "term is required."}, status=status.HTTP_400_BAD_REQUEST)
        version = TimetableVersion.objects.create(term_id=term_id, name=name, created_by=request.user)
        result = generate_timetable(version.id)
        version.status = TimetableVersion.Status.PENDING_REVIEW
        version.save(update_fields=["status"])
        self._seed_approvals(version)
        audit(request.user, "generated", version, result)
        return Response({"version_id": version.id, **result}, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["post"], permission_classes=[ScopedAcademicPermission])
    @transaction.atomic
    def proposals(self, request):
        profile = getattr(request.user, "profile", None)
        if getattr(profile, "role", None) != "hod":
            return Response({"detail": "Only an HOD may create a departmental proposal."}, status=status.HTTP_403_FORBIDDEN)
        version = TimetableVersion.objects.create(term_id=request.data.get("term"), name=request.data.get("name", "Departmental proposal"), created_by=request.user)
        audit(request.user, "proposal_created", version, {"department_id": profile.department_id})
        return Response({"version_id": version.id, "status": version.status}, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"])
    def department(self, request, pk=None):
        version = TimetableVersion.objects.get(pk=pk)
        entries = version.entries.select_related("offering__course", "room", "slot")
        profile = getattr(request.user, "profile", None)
        if not is_admin(request.user):
            if getattr(profile, "role", None) != "hod": return Response({"detail": "Forbidden."}, status=403)
            entries = entries.filter(offering__course__department_id=profile.department_id)
        return Response({"version_id": version.id, "entries": [{"id": e.id, "course": e.offering.course.code, "room": e.room.code, "slot": str(e.slot)} for e in entries]})

    @action(detail=True, methods=["post"], permission_classes=[AdminOnly])
    @transaction.atomic
    def submit_review(self, request, pk=None):
        version = TimetableVersion.objects.select_for_update().get(pk=pk)
        self._seed_approvals(version)
        version.status = TimetableVersion.Status.PENDING_REVIEW
        version.save(update_fields=["status"])
        audit(request.user, "submitted_for_review", version)
        return Response({"version_id": version.id, "status": version.status})

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def approve(self, request, pk=None):
        version = TimetableVersion.objects.select_for_update().get(pk=pk)
        profile = getattr(request.user, "profile", None)
        requested_role = request.data.get("role")
        if requested_role == "admin":
            if not is_admin(request.user): return Response({"detail": "Only administrators may approve globally."}, status=403)
            department = None
        else:
            if is_admin(request.user):
                return Response({"detail": "Administrators must use role=admin."}, status=400)
            if getattr(profile, "role", None) != "hod": return Response({"detail": "Only the relevant HOD may approve."}, status=403)
            if version.status != TimetableVersion.Status.PENDING_REVIEW or not version.entries.filter(offering__course__department_id=profile.department_id).exists():
                return Response({"detail": "This version is not awaiting approval for your department."}, status=403)
            requested_role, department = TimetableApproval.Role.HOD, profile.department
        approval, _ = TimetableApproval.objects.update_or_create(version=version, role=requested_role, department=department, defaults={"status": TimetableApproval.Status.APPROVED, "approver": request.user, "decided_at": timezone.now(), "comments": request.data.get("comments", "")})
        audit(request.user, "approval_granted", approval, {"version_id": version.id, "role": requested_role})
        return Response({"approval_id": approval.id, "status": approval.status})

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def request_changes(self, request, pk=None):
        version = TimetableVersion.objects.select_for_update().get(pk=pk)
        profile = getattr(request.user, "profile", None)
        if is_admin(request.user) or getattr(profile, "role", None) != "hod": return Response({"detail": "Only the relevant HOD may request changes."}, status=403)
        if version.status != TimetableVersion.Status.PENDING_REVIEW or not version.entries.filter(offering__course__department_id=profile.department_id).exists():
            return Response({"detail": "This version is not awaiting review for your department."}, status=403)
        approval, _ = TimetableApproval.objects.update_or_create(version=version, role=TimetableApproval.Role.HOD, department=profile.department, defaults={"status": TimetableApproval.Status.REJECTED, "approver": request.user, "decided_at": timezone.now(), "comments": request.data.get("comments", "")})
        version.status = TimetableVersion.Status.DRAFT
        version.save(update_fields=["status"])
        audit(request.user, "changes_requested", approval)
        return Response({"version_id": version.id, "status": version.status})

    @action(detail=True, methods=["post"], permission_classes=[AdminOnly])
    @transaction.atomic
    def publish(self, request, pk=None):
        version = TimetableVersion.objects.select_for_update().get(pk=pk)
        publish_version(version)
        version.published_at = timezone.now()
        version.save(update_fields=["published_at"])
        audit(request.user, "published", version)
        return Response({"version_id": version.id, "status": version.status, "published_at": version.published_at})

    @staticmethod
    def _seed_approvals(version):
        departments = Department.objects.filter(courses__offerings__term=version.term).distinct()
        for department in departments:
            TimetableApproval.objects.get_or_create(version=version, role=TimetableApproval.Role.HOD, department=department)
        TimetableApproval.objects.get_or_create(version=version, role=TimetableApproval.Role.ADMIN, department=None)


class VenueExceptionWorkflowViewSet(viewsets.ViewSet):
    queryset = VenueException.objects.all()
    serializer_class = VenueExceptionSerializer
    permission_classes = [IsAuthenticated]

    def create(self, request):
        profile = getattr(request.user, "profile", None)
        if not is_admin(request.user) and getattr(profile, "role", None) != "hod":
            return Response({"detail": "Only an HOD or administrator may request a venue exception."}, status=403)
        serializer = VenueExceptionSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        if not is_admin(request.user) and serializer.validated_data["original_department"].pk != profile.department_id:
            return Response({"detail": "HOD access is restricted to the assigned department."}, status=403)
        exception = serializer.save(requested_by=request.user)
        audit(request.user, "venue_exception_requested", exception)
        return Response(VenueExceptionSerializer(exception).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], permission_classes=[AdminOnly])
    @transaction.atomic
    def approve(self, request, pk=None):
        exception = VenueException.objects.select_for_update().select_related("course_offering", "alternative_venue").get(pk=pk)
        if not exception.alternative_venue.active or exception.alternative_venue.capacity < exception.course_offering.expected_enrollment or exception.alternative_venue.room_type != exception.course_offering.preferred_room_type:
            return Response({"detail": "Alternative venue fails active, capacity, or room-type validation."}, status=400)
        exception.status = VenueException.Status.APPROVED
        exception.approved_by = request.user
        exception.decided_at = timezone.now()
        exception.save(update_fields=["status", "approved_by", "decided_at"])
        audit(request.user, "venue_exception_approved", exception)
        return Response({"id": exception.id, "status": exception.status})

    @action(detail=True, methods=["post"], permission_classes=[AdminOnly])
    @transaction.atomic
    def reject(self, request, pk=None):
        exception = VenueException.objects.select_for_update().get(pk=pk)
        exception.status = VenueException.Status.REJECTED
        exception.approved_by = request.user
        exception.decided_at = timezone.now()
        exception.save(update_fields=["status", "approved_by", "decided_at"])
        audit(request.user, "venue_exception_rejected", exception, {"reason": request.data.get("reason", "")})
        return Response({"id": exception.id, "status": exception.status})
