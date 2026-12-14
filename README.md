# University Timetable Management System

A constraint-based university timetable management system using Django, PostgreSQL and OR-Tools CP-SAT, with institutional scheduling, conflict prevention and controlled approval workflows.

This repository contains the backend service for generating, reviewing, approving and publishing academic timetables. It is designed for institutions that need more than a simple room allocator: faculty ownership, cohorts, shared students, lecturer availability, venue exceptions, HOD review and an auditable publication process are all represented explicitly.

> The GitHub repository currently retains the technical slug `hungryman11/batmans-backend` while collaborators are working with it. “University Timetable Management System” is the product identity.

## Features

- Constraint-based timetable generation with OR-Tools CP-SAT.
- Fixed offering durations and required weekly session counts.
- Room capacity and room-type enforcement.
- Lecturer availability, lecturer overlap, room overlap, cohort overlap and shared-student conflict protection.
- Monday-Friday, 08:00-19:00 institutional operating policy with a protected lunch period.
- Faculty-owned venue restrictions with explicitly approved venue exceptions.
- HOD departmental review, administrator approval and controlled publication.
- Immutable published timetable versions and entries.
- Audit logging for workflow and administrative actions.
- JWT authentication, role-aware API permissions and OpenAPI documentation.
- Celery/Redis support for asynchronous timetable generation.

## Architecture

```mermaid
flowchart LR
    Client[Frontend or API client] --> API[Django REST Framework API]
    API --> Auth[JWT authentication and permissions]
    API --> Workflow[Approval, publication and venue-exception workflow]
    API --> Domain[Institutional domain models]
    Workflow --> Audit[AuditLog]
    Domain --> DB[(PostgreSQL)]
    Workflow --> DB
    API --> Queue[Celery task queue]
    Queue --> Redis[(Redis)]
    Queue --> Engine[OR-Tools CP-SAT engine]
    Engine --> Domain
    Engine --> DB
```

### Technology stack

- Python 3.10+
- Django and Django REST Framework
- PostgreSQL for deployment; SQLite is used by the CI test profile
- Redis-compatible broker and result backend
- Celery for asynchronous generation jobs
- OR-Tools CP-SAT for constraint solving
- Simple JWT for API authentication
- drf-spectacular for OpenAPI schema and Swagger UI

The scheduling engine is generic infrastructure. The institution-specific policy layer supplies rules such as operating hours, lunch exclusion, faculty venue ownership, cohorts and approved exceptions. Keep those concerns explicit: changing an institution’s policy should not require discarding the generic CP-SAT engine or weakening workflow controls.

## Local installation

The project does not require Docker for local development.

```bash
python -m venv venv
# Windows PowerShell
venv\Scripts\Activate.ps1
# macOS/Linux
source venv/bin/activate

python -m pip install --upgrade pip
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and set a long random `DJANGO_SECRET_KEY`. For a normal development run, configure PostgreSQL credentials and create the database named by `DB_NAME` (default: `timetable_db`). Configure `REDIS_URL` if Celery will be used.

```bash
# Windows
copy .env.example .env
# macOS/Linux
cp .env.example .env

python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Useful local URLs:

- Admin: <http://127.0.0.1:8000/admin/>
- API root: <http://127.0.0.1:8000/api/>
- Swagger UI: <http://127.0.0.1:8000/api/docs/>
- OpenAPI schema: <http://127.0.0.1:8000/api/schema/>

Start a worker after Redis is available:

```bash
celery -A timetable_backend worker --loglevel=info
```

On Windows, use `--pool=solo` when the default worker pool is unavailable.

## Institutional configuration

Before generating a timetable, configure the institution’s reference data through the admin interface or API:

1. Faculties and departments, including whether a department requires faculty-owned venues.
2. Rooms and special venues, with capacity, room type, owning faculty, active state and sharing status.
3. Cohorts and levels, plus shared-student groups for students who must not be scheduled simultaneously across departments.
4. Instructors and their availability rules.
5. Academic terms, courses and course offerings, including lecturer assignments, expected enrollment, duration, preferred room type and weekly session count.
6. Time slots that comply with the Monday-Friday, 08:00-19:00 policy and do not cross 12:00-13:00.

Venue exceptions must be approved through the workflow. An approved exception can bypass faculty ownership for its specific offering and timetable version; it does not bypass capacity, room type, availability or conflict constraints.

## API documentation

The frontend source of truth is [`docs/API_INTEGRATION.md`](docs/API_INTEGRATION.md), which covers authentication, roles, endpoint payloads, workflow transitions, venue exceptions, permissions and error conventions.

The endpoint-mapped frontend sequence is in [`docs/FRONTEND_IMPLEMENTATION_PLAN.md`](docs/FRONTEND_IMPLEMENTATION_PLAN.md). When the server is running, interactive documentation is available at `/api/docs/` and the machine-readable schema at `/api/schema/`.

## Testing and checks

The CI-compatible test profile uses SQLite and avoids requiring PostgreSQL or Redis:

```bash
DJANGO_TESTING=1 DJANGO_SECRET_KEY=ci-test-secret \\
  python manage.py check
DJANGO_TESTING=1 DJANGO_SECRET_KEY=ci-test-secret \\
  python manage.py makemigrations --check --dry-run
DJANGO_TESTING=1 DJANGO_SECRET_KEY=ci-test-secret \\
  python manage.py test
```

On Windows PowerShell, set the variables with `$env:DJANGO_TESTING = "1"` and `$env:DJANGO_SECRET_KEY = "ci-test-secret"` before running the commands. The test suite preserves model and workflow acceptance coverage and includes focused engine-policy tests. The outstanding engine regression matrix is tracked in [`docs/TEST_GAPS.md`](docs/TEST_GAPS.md).

## Workflow summary

- Administrators can generate an authoritative CP-SAT timetable version.
- HODs can submit departmental proposals, review their department’s generated entries and request venue exceptions.
- Relevant HOD approvals and final administrator approval are required before publication.
- Published timetable versions are immutable; material changes require a new version.
- Audit records capture important workflow and administrative actions.

## Roadmap

- **v0.1:** Existing backend documented and tested.
- **v0.2:** Institutional configuration and reusable deployment.
- **v0.3:** Complete API and frontend integration.
- **v0.4:** Multi-institution support and stronger operational controls.
- **v1.0:** Stable public release with deployment documentation.

## Contributing and project governance

Read [`CONTRIBUTING.md`](CONTRIBUTING.md) before opening a pull request and [`SECURITY.md`](SECURITY.md) for private vulnerability reporting. Release notes are tracked in [`CHANGELOG.md`](CHANGELOG.md).

No MIT, Apache or other open-source license has been added yet. Ownership, collaborator rights, Redeemer’s University contractual rights or restrictions, and authorization for public redistribution must be confirmed with the relevant rights holders before licensing or relicensing the repository.
