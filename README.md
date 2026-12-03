# Auto Timetable Backend

A Docker-free Django + DRF backend foundation for generating and publishing conflict-aware academic timetables.

## Stack

- Python 3.10+
- Django and Django REST Framework
- PostgreSQL
- Redis-compatible broker (Redis, Memurai, or WSL Redis)
- Celery for asynchronous generation jobs
- JWT authentication
- OpenAPI documentation through drf-spectacular

## 1. Create the local environment

```bash
python -m venv venv
# Windows PowerShell
venv\Scripts\Activate.ps1
# macOS/Linux
source venv/bin/activate

python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env       # Windows
cp .env.example .env         # macOS/Linux
```

Set the PostgreSQL credentials in `.env`, then create the database `timetable_db`.

## 2. Run migrations and create an administrator

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

- Admin: http://127.0.0.1:8000/admin/
- API root: http://127.0.0.1:8000/api/
- Swagger UI: http://127.0.0.1:8000/api/docs/
- OpenAPI schema: http://127.0.0.1:8000/api/schema/

## 3. Start Celery

Run Redis/Memurai first, then in another terminal:

```bash
celery -A timetable_backend worker --loglevel=info
```

On Windows, use a compatible pool if needed:

```bash
celery -A timetable_backend worker --loglevel=info --pool=solo
```

## API basics

Obtain JWT tokens:

```http
POST /api/auth/token/
Content-Type: application/json

{"username": "admin", "password": "..."}
```

Use `Authorization: Bearer <access-token>` for protected endpoints. CRUD endpoints are available under `/api/scheduler/` for departments, courses, instructors, rooms, time slots, offerings, and timetable entries.

## Domain assumptions

The initial model supports Monday-Friday schedules, reusable rooms and time slots, course offerings by academic term, instructor assignment, room capacity/type constraints, and a database-level uniqueness guard preventing two published entries from occupying the same room or instructor in the same slot. The generation algorithm is intentionally isolated in `scheduler/services.py` so institution-specific rules can be added without rewriting the API layer. I don tire, send funds.
## Revised institutional policy model

The scheduler data model now represents the confirmed policy baseline:

- Monday-Friday scheduling only, between 08:00 and 19:00.
- The 12:00-13:00 lunch period is rejected by `TimeSlot.clean()`.
- Course offerings have fixed `duration_minutes` and HOD-estimated enrollment.
- Cohorts and shared cohort keys support department/level and shared-student conflict checks.
- Departments may require faculty-only venues; rooms carry an owning faculty or may be shared.
- `TimetableVersion` keeps draft, HOD-review, published, and archived timetable states.
- `VenueException` records the preferred venue, alternative venue, reason, requester, administrator decision, affected version, and HOD review.
- `AuditLog` records who performed an action and its entity/details.

New API resources are available under `/api/scheduler/`: `faculties`, `profiles`, `cohorts`, `timetable-versions`, `venue-exceptions`, and `audit-logs`, alongside the existing academic and venue resources. The scheduler engine must use approved venue exceptions only for the faculty-venue restriction; capacity, room availability, lecturer availability, and cohort conflicts remain hard constraints.

The generated migration is a clean initial migration for this revised schema. If the original scaffold migration has already been applied to a real database, take a database backup and create a forward migration instead of replacing the applied migration.


## Constraint engine

The scheduling engine is implemented in `scheduler/engine.py` with OR-Tools CP-SAT. It treats room capacity/type, faculty venue restrictions, approved venue exceptions, fixed duration, lecturer availability, room overlap, lecturer overlap, and shared-student/cohort overlap as hard constraints. Evening periods from 17:00 are softly penalized. Run it asynchronously with `generate_version_schedule.delay(version_id)` after creating a draft timetable version.

## Controlled timetable workflow

The workflow endpoints are available under `/api/timetables/`:

- `POST /generate/` — administrator-only authoritative CP-SAT generation.
- `POST /proposals/` — HOD-only provisional departmental proposal; proposals do not reserve institutional resources.
- `GET /{id}/department/` — administrator view or HOD department-scoped view.
- `POST /{id}/submit-review/` — administrator submits a version for HOD review.
- `POST /{id}/approve/` — relevant HOD approval or administrator approval (`{"role": "admin"}`).
- `POST /{id}/request-changes/` — relevant HOD returns a version to draft.
- `POST /{id}/publish/` — administrator-only publication after every relevant HOD and final administrator approval.

Venue decision endpoints are available under `/api/venue-exceptions/{id}/approve/` and `/reject/`. Approval identities are always derived from the authenticated request user. Published timetable versions and entries are immutable; changes require a new version.

## Security configuration

`DJANGO_SECRET_KEY` is required, and `DJANGO_DEBUG` defaults to `False`. Copy `.env.example` to `.env` and configure database credentials, allowed hosts, CORS/CSRF origins, and HTTPS settings before deployment.

Frontend integration contract: see [`docs/API_INTEGRATION.md`](docs/API_INTEGRATION.md) for auth, roles, workflow payloads, endpoint behavior, and error conventions.
Frontend build plan: see [`docs/FRONTEND_IMPLEMENTATION_PLAN.md`](docs/FRONTEND_IMPLEMENTATION_PLAN.md) for the endpoint-mapped implementation sequence and integration-test plan.
