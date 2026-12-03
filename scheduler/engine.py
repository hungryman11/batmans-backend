from datetime import time
from django.core.exceptions import ValidationError
from django.db import transaction
from ortools.sat.python import cp_model
from .models import (CourseOffering, InstructorAvailability, Room, SharedStudentGroup,
                     TimeSlot, TimetableEntry, TimetableVersion, VenueException,
                     intervals_overlap)

OPEN = time(8, 0)
LUNCH_START = time(12, 0)
LUNCH_END = time(13, 0)
CLOSE = time(19, 0)


def policy_valid(slot):
    return (0 <= slot.weekday <= 4 and OPEN <= slot.starts_at < slot.ends_at <= CLOSE
            and not intervals_overlap(slot.starts_at, slot.ends_at, LUNCH_START, LUNCH_END))


def slot_minutes(slot):
    return (slot.ends_at.hour * 60 + slot.ends_at.minute) - (slot.starts_at.hour * 60 + slot.starts_at.minute)


def evening_minutes(slot):
    start = max(slot.starts_at.hour * 60 + slot.starts_at.minute, 17 * 60)
    end = slot.ends_at.hour * 60 + slot.ends_at.minute
    return max(0, end - start)


def allowed_rooms(offering, version):
    base = Room.objects.filter(active=True, capacity__gte=offering.expected_enrollment,
                               room_type=offering.preferred_room_type)
    department = offering.course.department
    approved_ids = VenueException.objects.filter(
        course_offering=offering, timetable_version=version,
        status=VenueException.Status.APPROVED,
    ).values_list("alternative_venue_id", flat=True)
    # Exceptions bypass ownership only; all other room requirements remain applied.
    ownership = base.filter(faculty=department.faculty) if department.requires_faculty_venues else base
    if department.requires_faculty_venues:
        approved = base.filter(pk__in=approved_ids)
        return (ownership | approved).distinct()
    return base


def lecturer_slot_allowed(offering, slot):
    for lecturer in offering.lecturers.all():
        rules = InstructorAvailability.objects.filter(instructor=lecturer, weekday=slot.weekday)
        if rules.exists() and not any(r.is_available and r.starts_at <= slot.starts_at and r.ends_at >= slot.ends_at for r in rules):
            return False
        if any(not r.is_available and intervals_overlap(r.starts_at, r.ends_at, slot.starts_at, slot.ends_at) for r in rules):
            return False
    return True


def shared_conflict(left, right):
    left_cohorts = set(left.cohorts.values_list("id", flat=True))
    right_cohorts = set(right.cohorts.values_list("id", flat=True))
    if left_cohorts & right_cohorts:
        return True
    left_groups = set(SharedStudentGroup.objects.filter(cohorts__in=left_cohorts).values_list("id", flat=True))
    right_groups = set(SharedStudentGroup.objects.filter(cohorts__in=right_cohorts).values_list("id", flat=True))
    return bool(left_groups & right_groups)


def validate_assignments(assignments):
    for i, left in enumerate(assignments):
        if not policy_valid(left["slot"]):
            raise ValidationError("Generated assignment violates the Monday-Friday, 08:00-19:00 or lunch policy.")
        if slot_minutes(left["slot"]) != left["offering"].duration_minutes:
            raise ValidationError("Generated assignment does not match the offering duration.")
        for right in assignments[i + 1:]:
            if left["slot"].weekday != right["slot"].weekday or not intervals_overlap(left["slot"].starts_at, left["slot"].ends_at, right["slot"].starts_at, right["slot"].ends_at):
                continue
            if left["offering"].id == right["offering"].id or left["room"].id == right["room"].id:
                raise ValidationError("Generated assignments contain an offering or room overlap.")
            left_lecturers = set(left["offering"].lecturers.values_list("id", flat=True))
            right_lecturers = set(right["offering"].lecturers.values_list("id", flat=True))
            if left_lecturers & right_lecturers or shared_conflict(left["offering"], right["offering"]):
                raise ValidationError("Generated assignments contain a lecturer or student conflict.")


@transaction.atomic
def generate_timetable(version_id):
    version = TimetableVersion.objects.select_related("term").get(pk=version_id)
    if version.status == TimetableVersion.Status.PUBLISHED:
        raise ValidationError("Published timetable versions are immutable.")
    offerings = list(CourseOffering.objects.filter(term=version.term).select_related("course__department__faculty").prefetch_related("lecturers", "cohorts"))
    slots = [s for s in TimeSlot.objects.all() if policy_valid(s)]
    slot_by_id = {s.id: s for s in slots}
    model, variables, candidates = cp_model.CpModel(), {}, {}
    for offering in offerings:
        candidates[offering.id] = []
        for slot in slots:
            if slot_minutes(slot) != offering.duration_minutes or not lecturer_slot_allowed(offering, slot):
                continue
            for room in allowed_rooms(offering, version):
                key = (offering.id, slot.id, room.id)
                variables[key] = model.NewBoolVar(f"o{offering.id}_s{slot.id}_r{room.id}")
                candidates[offering.id].append(key)
        if len(candidates[offering.id]) < offering.sessions_per_week:
            raise ValidationError(f"No feasible candidates for {offering.course.code}.")
        model.Add(sum(variables[k] for k in candidates[offering.id]) == offering.sessions_per_week)

    for i, left in enumerate(offerings):
        for right in offerings[i:]:
            same_lecturer = bool(set(left.lecturers.values_list("id", flat=True)) & set(right.lecturers.values_list("id", flat=True)))
            same_students = left.id == right.id or shared_conflict(left, right)
            left_keys = candidates[left.id]
            right_keys = candidates[right.id] if right.id != left.id else left_keys
            for a_index, lk in enumerate(left_keys):
                for rk in right_keys:
                    if left.id == right.id and lk >= rk:
                        continue
                    ls, rs = slot_by_id[lk[1]], slot_by_id[rk[1]]
                    overlap = ls.weekday == rs.weekday and intervals_overlap(ls.starts_at, ls.ends_at, rs.starts_at, rs.ends_at)
                    if overlap and (lk[2] == rk[2] or same_lecturer or same_students):
                        model.Add(variables[lk] + variables[rk] <= 1)

    model.Minimize(sum(evening_minutes(slot_by_id[k[1]]) * var for k, var in variables.items()))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 60
    solver.parameters.num_search_workers = 8
    result = solver.Solve(model)
    if result not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise ValidationError("No feasible timetable satisfies the hard constraints.")

    selected = []
    for key, variable in variables.items():
        if solver.Value(variable):
            offering_id, slot_id, room_id = key
            offering = next(o for o in offerings if o.id == offering_id)
            room = next(r for r in allowed_rooms(offering, version) if r.id == room_id)
            selected.append({"offering": offering, "slot": slot_by_id[slot_id], "room": room})
    validate_assignments(selected)

    # Only replace existing entries after the complete new result passes validation.
    version.entries.all().delete()
    TimetableEntry.objects.bulk_create([
        TimetableEntry(version=version, offering=x["offering"], slot=x["slot"], room=x["room"]) for x in selected
    ])
    return {"version_id": version_id, "entries_created": len(selected), "status": solver.StatusName(result)}
