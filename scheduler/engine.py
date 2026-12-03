from collections import defaultdict
from datetime import time
from ortools.sat.python import cp_model
from django.db import transaction
from django.core.exceptions import ValidationError
from .models import CourseOffering, InstructorAvailability, Room, TimeSlot, TimetableEntry, TimetableVersion, VenueException, intervals_overlap


def _allowed_rooms(offering, version):
    department = offering.course.department
    rooms = Room.objects.filter(active=True, capacity__gte=offering.expected_enrollment, room_type=offering.preferred_room_type)
    approved = VenueException.objects.filter(course_offering=offering, timetable_version=version, status=VenueException.Status.APPROVED)
    exception_rooms = set(approved.values_list("alternative_venue_id", flat=True))
    if department.requires_faculty_venues:
        rooms = rooms.filter(faculty=department.faculty) | Room.objects.filter(pk__in=exception_rooms)
    return rooms.distinct()


def _slot_allowed_for_lecturers(offering, slot):
    lecturers = list(offering.lecturers.all())
    for lecturer in lecturers:
        rules = InstructorAvailability.objects.filter(instructor=lecturer, weekday=slot.weekday)
        if rules.exists():
            if not any(rule.is_available and rule.starts_at <= slot.starts_at and rule.ends_at >= slot.ends_at for rule in rules):
                return False
            if any(not rule.is_available and intervals_overlap(rule.starts_at, rule.ends_at, slot.starts_at, slot.ends_at) for rule in rules):
                return False
    return True


def _cohort_conflict(a, b):
    a_ids = set(a.cohorts.values_list("id", flat=True))
    b_ids = set(b.cohorts.values_list("id", flat=True))
    if a_ids & b_ids:
        return True
    from .models import SharedStudentGroup
    a_groups = set(SharedStudentGroup.objects.filter(cohorts__in=a_ids).values_list("id", flat=True))
    b_groups = set(SharedStudentGroup.objects.filter(cohorts__in=b_ids).values_list("id", flat=True))
    return bool(a_groups & b_groups)


@transaction.atomic
def generate_timetable(version_id):
    version = TimetableVersion.objects.select_related("term").get(pk=version_id)
    offerings = list(CourseOffering.objects.filter(term=version.term).prefetch_related("lecturers", "cohorts", "course__department__faculty"))
    model = cp_model.CpModel()
    variables = {}
    candidates = {}
    slots = list(TimeSlot.objects.all())
    for offering in offerings:
        candidates[offering.id] = []
        for slot in slots:
            if slot.ends_at.hour * 60 + slot.ends_at.minute - (slot.starts_at.hour * 60 + slot.starts_at.minute) != offering.duration_minutes:
                continue
            if not _slot_allowed_for_lecturers(offering, slot):
                continue
            for room in _allowed_rooms(offering, version):
                key = (offering.id, slot.id, room.id)
                variables[key] = model.NewBoolVar(f"o{offering.id}_s{slot.id}_r{room.id}")
                candidates[offering.id].append(key)
        if len(candidates[offering.id]) < offering.sessions_per_week:
            raise ValidationError(f"No feasible candidates for {offering.course.code}; need {offering.sessions_per_week} session(s), found {len(candidates[offering.id])}.")
        model.Add(sum(variables[k] for k in candidates[offering.id]) == offering.sessions_per_week)

    for i, left in enumerate(offerings):
        for right in offerings[i + 1:]:
            same_lecturer = bool(set(left.lecturers.values_list("id", flat=True)) & set(right.lecturers.values_list("id", flat=True)))
            same_cohort = _cohort_conflict(left, right)
            for lk in candidates[left.id]:
                for rk in candidates[right.id]:
                    _, lslot, lroom = lk; _, rslot, rroom = rk
                    ls = next(s for s in slots if s.id == lslot); rs = next(s for s in slots if s.id == rslot)
                    overlap = ls.weekday == rs.weekday and intervals_overlap(ls.starts_at, ls.ends_at, rs.starts_at, rs.ends_at)
                    if overlap and (lroom == rroom or same_lecturer or same_cohort):
                        model.Add(variables[lk] + variables[rk] <= 1)

    evening_penalties = []
    for key, var in variables.items():
        slot = next(s for s in slots if s.id == key[1])
        if slot.starts_at >= time(17, 0): evening_penalties.append(var)
    model.Minimize(sum(evening_penalties))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 60
    solver.parameters.num_search_workers = 8
    result = solver.Solve(model)
    if result not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise ValidationError("No feasible timetable satisfies the hard constraints.")
    version.entries.all().delete()
    created = 0
    for key, var in variables.items():
        if solver.Value(var):
            offering_id, slot_id, room_id = key
            TimetableEntry.objects.create(version=version, offering_id=offering_id, slot_id=slot_id, room_id=room_id)
            created += 1
    return {"version_id": version_id, "entries_created": created, "status": solver.StatusName(result)}
