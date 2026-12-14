# University Timetable Management System API Integration Contract

Base URL: `/api/`

All protected endpoints require:

```http
Authorization: Bearer <access-token>
Content-Type: application/json
```

## Authentication

```http
POST /auth/token/
{"username": "...", "password": "..."}
```

Response:

```json
{"access": "...", "refresh": "..."}
```

Refresh access tokens with `POST /auth/token/refresh/` and `{"refresh": "..."}`.

## Roles

- **Administrator**: institutional CRUD access, global generation, exception decisions, final approval, and publication.
- **HOD**: read/write access limited to the assigned department; can submit departmental proposals, approve/request changes for that department, and request venue exceptions.
- **Staff/Lecturer**: authenticated read access only until lecturer-specific profile mapping is introduced.
- **Unauthenticated**: no access to protected resources.

The server derives requester, approver, creator, and audit actor identities from the authenticated token. Clients must not send these as authority claims.

## Authoritative timetable workflow

### Generate

```http
POST /timetables/generate/
{"term": 1, "name": "2026 First Semester Timetable"}
```

Administrator only. The CP-SAT engine creates a version, allocates all offerings, validates the complete result, and places the version in `pending_review`.

### Submit for review

```http
POST /timetables/{version_id}/submit-review/
{}
```

Administrator only. Seeds version-specific HOD approvals for every department represented in the timetable and one final administrator approval.

### Department view

```http
GET /timetables/{version_id}/department/
```

Administrators receive all entries. HODs receive only entries belonging to their department.

### HOD approval

```http
POST /timetables/{version_id}/approve/
{"comments": "Reviewed and accepted."}
```

The authenticated HOD identity and department are used. A HOD cannot approve a version that has no entry for their department.

### Administrative approval

```http
POST /timetables/{version_id}/approve/
{"role": "admin", "comments": "Institutional review complete."}
```

Administrator only.

### Request changes

```http
POST /timetables/{version_id}/request-changes/
{"comments": "Move CSC101 to a larger room."}
```

Relevant HOD only. The version returns to `draft` and approved records are no longer sufficient for publication.

### Publish

```http
POST /timetables/{version_id}/publish/
{}
```

Administrator only. Publication succeeds only when every represented department has an approved HOD record and the final administrator approval exists. Published versions and entries are immutable.

## Venue exceptions

### Request

```http
POST /venue-exceptions/
{
  "course_offering": 12,
  "original_department": 3,
  "preferred_venue": 7,
  "alternative_venue": 18,
  "reason": "Permitted faculty venues are full.",
  "timetable_version": 4
}
```

HODs may request exceptions for their own department. The server validates department/offering consistency, academic term/version consistency, distinct venues, active alternative venue, capacity, and room type.

### Decide

```http
POST /venue-exceptions/{exception_id}/approve/
{}
POST /venue-exceptions/{exception_id}/reject/
{"reason": "Alternative venue is not suitable."}
```

Administrator only. Approval bypasses faculty ownership only; it never bypasses room availability, capacity, room type, lecturer availability, or cohort conflicts.

## Academic CRUD resources

The existing resource API is under `/api/scheduler/`:

`faculties`, `departments`, `profiles`, `courses`, `instructors`, `rooms`, `time-slots`, `terms`, `cohorts`, `shared-student-groups`, `instructor-availability`, `offerings`, `timetable-versions`, `entries`, `approvals`, `venue-exceptions`, and `audit-logs`.

Clients should use the workflow endpoints for generation, approvals, publication, and exception decisions rather than directly mutating workflow-managed fields.

## Error conventions

Validation failures return HTTP `400` with a `detail` string or field-keyed error object. Authentication failures return `401`; authenticated users without the required role or department scope receive `403`; missing resources return `404`; immutable published resources return `400`.
