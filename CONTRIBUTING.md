# Contributing

Thank you for helping improve the University Timetable Management System. Keep scheduling correctness, workflow integrity and institutional policy explicit when making changes.

## Development setup

Create a virtual environment, install `requirements.txt`, copy `.env.example` to `.env`, configure a development database, and run `python manage.py migrate`. Docker is not required. Use `DJANGO_TESTING=1` with a test secret to run the SQLite test profile without PostgreSQL or Redis.

## Before opening a pull request

Run:

```bash
DJANGO_TESTING=1 DJANGO_SECRET_KEY=ci-test-secret python manage.py check
DJANGO_TESTING=1 DJANGO_SECRET_KEY=ci-test-secret python manage.py makemigrations --check --dry-run
DJANGO_TESTING=1 DJANGO_SECRET_KEY=ci-test-secret python manage.py test
git diff --check
```

If a schema change is necessary, create a forward migration. Never rewrite or delete an applied migration to make the diff appear cleaner. Preserve the CP-SAT engine, approval workflow, audit logging and institutional constraints unless the change has explicit maintainer approval and replacement tests.

## Branches and commits

Use short descriptive branches such as `feature/venue-exceptions`, `fix/hod-scope`, `test/engine-regressions` or `docs/api-contract`. Keep commits focused and use imperative conventional-style subjects, for example `Add venue exception validation` or `Test failed generation rollback`.

## Pull requests

A pull request should explain the problem, the proposed change and any migration or operational impact. Include tests for behavior changes, update API or workflow documentation when contracts change, and call out security, privacy, concurrency or performance considerations. Reviewers must be able to verify that published timetable immutability and approval/audit behavior remain intact.

Do not add an open-source license or change licensing headers without confirmed ownership and written authorization from the relevant rights holders.

## Bug reports

Use the issue tracker for reproducible bugs. Include the commit or release, environment, exact steps, expected behavior, observed behavior, relevant logs with secrets removed, and a minimal fixture or request payload where possible. Do not disclose security vulnerabilities in a public issue; follow [`SECURITY.md`](SECURITY.md) instead.
