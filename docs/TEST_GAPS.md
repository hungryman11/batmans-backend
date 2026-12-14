# Scheduling engine test gaps

The acceptance suite currently covers time-slot policy, core model validation, HOD scoping, venue-exception requests, approval prerequisites, publication, approval invalidation and published-entry immutability. Focused tests in `scheduler/tests/test_engine.py` cover the reusable policy helpers.

The following regression cases remain the next engine-test milestone. They should be implemented against small multi-department fixtures without weakening production constraints:

- overlapping room assignments are rejected;
- a lecturer cannot teach simultaneous classes;
- cohorts cannot have overlapping classes;
- shared students across departments cannot be scheduled simultaneously;
- room capacity is enforced;
- only an approved venue exception bypasses faculty ownership;
- offering duration is respected by candidate generation and validation;
- an infeasible generation leaves a previous valid schedule untouched;
- required weekly session counts are satisfied; and
- institution-specific rules do not leak into another institution’s data.

These tests should exercise both `generate_timetable()` and the database-level validation path where appropriate. They must not replace or simplify the approval workflow, audit logging, migration history or institutional constraints.
