# Changelog

Meaningful changes to the University Timetable Management System are recorded here. The project is pre-1.0 and release dates will be added when versions are formally tagged.

## [Unreleased]

- Reframed repository documentation around the University Timetable Management System product identity.
- Added contributor, security, CI and scheduling-engine test-gap documentation.
- Preserved the existing CP-SAT scheduling, approval/publication workflow, audit logging and migration history.

## [0.1.0] - Planned

The documented and tested backend baseline:

- Django REST Framework API with JWT authentication and OpenAPI documentation.
- Institutional academic, venue, cohort and timetable models.
- OR-Tools CP-SAT generation with hard conflict and policy constraints.
- HOD review, administrator approval, publication and audit records.
- Venue-exception workflow and published-version immutability.

## Planned roadmap

- **0.2:** Institutional configuration and reusable deployment.
- **0.3:** Complete API and frontend integration.
- **0.4:** Multi-institution support and stronger operational controls.
- **1.0:** Stable public release with deployment documentation.

### API compatibility

No intentional breaking API change is introduced by the documentation and CI work recorded in Unreleased. Future breaking changes must be called out explicitly with migration guidance.
