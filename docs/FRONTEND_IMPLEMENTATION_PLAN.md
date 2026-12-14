# University Timetable Management System Frontend Implementation Plan

This plan treats the backend as the authority for identity, permissions, validation, scheduling, approvals, and publication. The frontend is responsible for navigation, data entry, optimistic UI only where safe, status display, and presenting backend errors.

## 1. Application shell and role routing

Implement a single authenticated application shell with route guards driven by the authenticated profile returned from `/api/scheduler/profiles/` or the user-session endpoint selected by the frontend team.

| Role | Primary routes | Backend authority |
|---|---|---|
| Administrator | `/admin`, `/admin/data`, `/admin/timetables`, `/admin/exceptions`, `/admin/audit` | Full institutional access, generation, final approval, publication, exception decisions |
| HOD | `/department`, `/department/proposals`, `/department/review`, `/department/exceptions` | Own-department data, proposals, HOD review, own-department approval, exception requests |
| Lecturer/Staff | `/lecturer` | Read-only authorized information until lecturer-to-user mapping is added |

The router must hide unavailable navigation, but every page must still handle a backend `403`. Hidden UI is not a security control.

## 2. Shared API client

Create one HTTP client module with:

- Base URL from environment configuration.
- Access-token injection through an authorization interceptor.
- Refresh-token retry on `401` using `POST /api/auth/token/refresh/`.
- Logout and route reset when refresh fails.
- Standard error normalization:
  - `400`: field errors or `detail` shown beside the form/action.
  - `401`: refresh or redirect to login.
  - `403`: show an authorization message and refetch the current resource if appropriate.
  - `404`: show not-found state.
  - `5xx`: show retryable server-error state.
- No client-supplied `requested_by`, `approved_by`, `approver`, `created_by`, `actor`, or role-authority fields.

Use a server-state library such as TanStack Query/SWR for caching and invalidation. Do not duplicate timetable workflow state in a global client store.

## 3. Authentication flow

### Login screen

Call:

```http
POST /api/auth/token/
{"username": "...", "password": "..."}
```

Store tokens using the project’s approved secure strategy. Prefer an HttpOnly-cookie/BFF arrangement for production; if the frontend directly holds JWTs, keep access-token lifetime short and never persist access tokens in unsecured long-term storage.

After login, load the authenticated user profile and route by role. On logout, clear cached protected data before redirecting.

### Session bootstrap

At application startup:

1. Check for a refresh-capable session.
2. Load the profile.
3. Resolve role and department.
4. Route to the correct dashboard.
5. Clear the session on failed refresh.

## 4. Administrator data-management screens

Build reusable list/detail/form components for the resources under `/api/scheduler/`:

1. Faculties and departments
2. Instructors and instructor availability
3. Rooms/venues and room types
4. Cohorts and shared-student groups
5. Academic terms
6. Courses and course offerings
7. Timetable versions and entries

Every form should use explicit field metadata and backend validation responses. Do not allow client forms to edit workflow-managed fields such as status, approval identity, timestamps, or audit actor.

Recommended filters: term, faculty, department, level, active status, room type, capacity, and workflow status.

## 5. HOD departmental workspace

### Department dashboard

Display the signed-in HOD’s department, current term, pending approvals, proposal drafts, venue exceptions, and the latest timetable section. The backend-filtered response remains authoritative; do not infer cross-department visibility client-side.

### Departmental proposal

Call:

```http
POST /api/timetables/proposals/
{"term": <term_id>, "name": "<proposal name>"}
```

Show the proposal as provisional. Clearly label that it does not reserve rooms, lecturers, or shared institutional resources. HOD proposals must not be displayed as the authoritative timetable.

### HOD review

Load:

```http
GET /api/timetables/{version_id}/department/
```

Provide two actions:

```http
POST /api/timetables/{version_id}/approve/
{"comments": "..."}
```

```http
POST /api/timetables/{version_id}/request-changes/
{"comments": "..."}
```

Disable actions while the request is pending, and refetch the version/approval state after completion. A request-changes response moves the version back to `draft`.

## 6. Administrator timetable workflow

### Generation

Provide a term selector and name field, then call:

```http
POST /api/timetables/generate/
{"term": <term_id>, "name": "<name>"}
```

Show a generation-in-progress state and prevent duplicate submissions. On success, display the returned version ID, entry count, and pending-review state. On failure, preserve the previous timetable in the UI and show the backend’s infeasibility message.

### Review and approval

Administrator submits a draft/generated version:

```http
POST /api/timetables/{version_id}/submit-review/
{}
```

Then monitor department approvals through the version/approval resources. The final administrator approval uses:

```http
POST /api/timetables/{version_id}/approve/
{"role": "admin", "comments": "..."}
```

The UI should show a readiness checklist:

- All represented departments have HOD approval.
- Final administrator approval exists.
- No approval was invalidated by a material change.
- Version is not already published.

### Publication

Enable publish only when the backend is expected to accept it, but still handle a backend rejection:

```http
POST /api/timetables/{version_id}/publish/
{}
```

After success, invalidate all timetable/approval caches and render the version read-only with its publication timestamp.

## 7. Venue exception workflow

### HOD request form

Use:

```http
POST /api/venue-exceptions/
```

Fields:

- Course offering
- Original department
- Preferred venue
- Alternative venue
- Timetable version
- Reason

The UI should filter choices to the HOD’s department and current term, but the backend remains responsible for validating them.

### Administrator decision panel

Show pending exceptions with capacity, room type, active status, faculty ownership, offering term, and reason. Actions:

```http
POST /api/venue-exceptions/{id}/approve/
{}
```

```http
POST /api/venue-exceptions/{id}/reject/
{"reason": "..."}
```

After approval or rejection, refetch the exception and affected timetable version. Explain that an approved exception bypasses faculty ownership only; it does not bypass conflicts or capacity requirements.

## 8. Timetable presentation

Provide:

- Grid by weekday and time.
- Filters for term, department, level, cohort, instructor, room, and version.
- Department view for HODs.
- Institution-wide view for administrators.
- Conflict/error banner when backend generation fails.
- Published badge and immutable/read-only presentation.
- Export integration only after the API response shape is stable.

For time rendering, use the backend `slot` values and the user’s configured timezone consistently. Do not recalculate class duration from credit units.

## 9. Cache and mutation rules

Invalidate or refetch after:

- Course/offering/room/cohort changes: affected lists, timetable versions, and approval state.
- Generation: timetable version, entries, approvals, and department views.
- HOD approval/request-changes: version approvals and readiness state.
- Venue exception decision: exception list, affected version, and generation readiness.
- Publication: all editable version queries; published view becomes read-only.

Never use optimistic updates for generation, approvals, exception decisions, or publication. These are transactional backend operations.

## 10. Integration-test plan

Run against a real backend test database with seeded administrator, two HODs in different departments, lecturers, rooms, cohorts, offerings, slots, and two timetable versions.

### Authentication and permissions

- Unauthenticated requests return `401`.
- HOD A cannot list, retrieve, create, update, or delete HOD B’s departmental records.
- HOD A cannot approve or request changes for a version with no HOD A department entries.
- Administrator can access institution-wide resources.
- Client-supplied approver/requester/creator fields are ignored or rejected.

### Scheduling and workflow

- Generation returns exact weekly session counts.
- Generated entries never overlap rooms, lecturers, cohorts, or shared-student groups.
- Lunch/weekend/out-of-hours slots are never selected.
- Failed generation leaves the prior valid version entries unchanged.
- Material changes reset affected approvals.
- Publication fails with missing HOD or administrator approval.
- Successful publication sets `published_at` and makes the version/entries read-only.

### Venue exceptions

- HOD can request only for their own department.
- Wrong offering/department/version combinations are rejected.
- Inactive, undersized, or wrong-type alternatives are rejected.
- HOD cannot approve or reject.
- Administrator approval records the authenticated administrator and timestamp.

## 11. Delivery sequence

1. Build API client and authentication/session bootstrap.
2. Implement role routing and shared error/loading components.
3. Implement administrator reference-data screens.
4. Implement HOD workspace and departmental proposal/review.
5. Implement administrator generation, approval, and publication.
6. Implement venue-exception request/decision screens.
7. Add timetable grid and filtering.
8. Run the integration-test plan against a seeded PostgreSQL/Redis environment.
9. Resolve contract mismatches before adding exports or visual polish.
