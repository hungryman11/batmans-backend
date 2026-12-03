from django.core.exceptions import ValidationError
from django.db import transaction
from .engine import generate_timetable
from .models import TimetableApproval, TimetableEntry, TimetableVersion, validate_entry_conflicts

@transaction.atomic
def validate_and_save_entry(entry):
    validate_entry_conflicts(entry, exclude_pk=entry.pk)
    entry.full_clean()
    entry.save()
    return entry

@transaction.atomic
def invalidate_version_approvals(version: TimetableVersion, reason="Material timetable change"):
    if version.status == TimetableVersion.Status.PUBLISHED:
        raise ValidationError("Published timetable versions are immutable.")
    version.approvals.filter(status=TimetableApproval.Status.APPROVED).update(status=TimetableApproval.Status.PENDING, approver=None, decided_at=None, comments=reason)
    if version.status != TimetableVersion.Status.DRAFT:
        version.status = TimetableVersion.Status.DRAFT
        version.save(update_fields=["status"])


def approvals_complete(version: TimetableVersion):
    departments = set(version.entries.values_list("offering__course__department_id", flat=True))
    admin_ok = version.approvals.filter(role=TimetableApproval.Role.ADMIN, status=TimetableApproval.Status.APPROVED).exists()
    hod_ok = set(version.approvals.filter(role=TimetableApproval.Role.HOD, status=TimetableApproval.Status.APPROVED, department_id__in=departments).values_list("department_id", flat=True))
    return admin_ok and departments.issubset(hod_ok)

@transaction.atomic
def publish_version(version: TimetableVersion):
    if not approvals_complete(version):
        raise ValidationError("Every department must approve and an administrator must approve before publication.")
    version.status = TimetableVersion.Status.PUBLISHED
    version.save(update_fields=["status"])
    return version

# The CP-SAT engine is the only allocation path.
def generate_version(version_id):
    return generate_timetable(version_id)
