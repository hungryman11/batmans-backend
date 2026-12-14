# Security policy

## Reporting a vulnerability

Please do not open a public issue for a suspected vulnerability. Report it privately to the repository maintainers through the GitHub repository’s private vulnerability reporting or security-advisory channel. If that channel is unavailable, contact the designated project owner privately and include `University Timetable Management System security report` in the subject.

Include the affected version or commit, a concise description, reproduction steps or a proof of concept, impact assessment, and any suggested mitigation. Remove credentials, tokens, student records and other personal or institutional data from the report.

## Handling security issues

Maintainers will acknowledge a report privately, restrict access to the report, reproduce and assess the issue, coordinate a fix and communicate a remediation timeline with the reporter where possible. Do not publicly disclose details until a fix or mitigation is available and the maintainers agree on a disclosure date. Rotate any credentials exposed in a report immediately.

Security fixes must include regression coverage where practical, must not expose private timetable or audit data, and must preserve authorization boundaries between administrators, HODs and other users.

## Supported versions

The `main` branch is the active development line and receives security fixes. Tagged releases will document their support status in `CHANGELOG.md`. Until the first stable release, older commits and untagged snapshots are not guaranteed to receive security updates; deployers should track the latest reviewed release or commit.
