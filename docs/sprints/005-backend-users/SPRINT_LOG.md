# 📝 Sprint Log: #005 — Backend / Users

| Parameter | Value |
| :--- | :--- |
| **Active Layer** | backend |
| **Strategic Goal** | Dependency floors free of patchable advisories; fourteen identity defects fixed |
| **Branch** | `ai-sprint/005`, base `882b896` |
| **Opened** | 2026-12-29 |

## 🚦 Quality Gate

| Gate | Round | Verdict | Class | Severity | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| QA Agent (Gate 1) | 1 | REJECTED | charter | S1 | Range `882b896..252d32a`. `check_fix_reproduces.py` exit 0, `check_remediation_chain.py` exit 2 (2 chains, A-1 stop), `ruff` exit 0, 117 tests pass. Findings Q1-1 to Q1-8. Severity assigned without reading the scale, which the gate could not open. |
| QA Agent (Gate 1) | 2 | REJECTED | charter | S2 | remediation-regression: both S2 come from W23. Range `882b896..9b7bd04`. Q1-1 to Q1-8 resolved. `check_fix_reproduces.py` exit 0 (16 fixes), 128 tests pass, chain check exit 2 as approved. New: Q2-1, Q2-2, Q2-3. |
| QA Agent (Gate 1) | 3 | RECORD | testifying | S3 | Range `882b896..e2a9f5a`. Q2-1 to Q2-3 resolved. `check_fix_reproduces.py` exit 0 (17 fixes), 129 tests pass, chain check exit 2 (3 chains). Three S3 notes, Q3-1 to Q3-3, none needs a patch. |

### Gate findings

Every S1-S2 row was reproduced again by the main session with a throwaway test.

| Round | ID | Severity | File:line | Check |
| :--- | :--- | :--- | :--- | :--- |
| 1 | Q1-1 | S1 | `users/serializers/inputs.py:26` | Store `Legacy@example.test` with `update()`, then `POST verify/` with that address → 404 (200 at base) |
| 1 | Q1-2 | S2 | `users/serializers/identity.py:57` | Same row, then register `legacy@example.test` → 201 instead of 400 |
| 1 | Q1-3 | S2 | `users/services.py:186` | `verify_2fa` accepts a used token again when written in full-width digits |
| 1 | Q1-4 | S2 | `users/managers.py:177` | `anonymize()` on a row already anonymised leaves `last_ip_address` in place |
| 1 | Q1-5 | S3 | `users/serializers/secrets.py:98` | Saving a vault loaded before a recovery code was spent restores the code |
| 1 | Q1-6 | S3 | `users/admin.py` | The change form validates with the email of a soft-deleted account |
| 1 | Q1-7 | S3 | `docs/contracts/USERS_CONTRACT.md` | `POST me/2fa/setup/` with body `[1]` → 200; the contract says 400 |
| 1 | Q1-8 | S3 | `users/defaults.py` | Stale text, by reading; also `docs/active_state.json` and the customization guide |
| 2 | Q2-1 | S2 | `users/migrations/0012_lowercase_stored_emails.py` | After `0012`, a login typed with the original capitals is refused and the upgrade notes do not say so |
| 2 | Q2-2 | S2 | `users/migrations/0012_lowercase_stored_emails.py:21` | On a case-insensitive email column, one mixed-case account collides with itself and `migrate` stops |
| 2 | Q2-3 | S3 | `users/migrations/0012_lowercase_stored_emails.py:22` | The collision message names one primary key of each pair |

Q2-1 is closed by documentation, not by a case-insensitive login. A throwaway test showed why: with that lookup, ten failures spread over spellings of one address left the account open, because `django-axes` counts each spelling apart.

### A-1 stop

`check_remediation_chain.py` links `b95b404` to `8d64968` and `de38470` to `a8bc3ae`. Each pair is two planned units (W5 and W8, W9 and W13), not a repair of a failed fix. The owner approved the re-plan (W23 to W28) and continuing despite the warning on 2026-12-29. Exit 2 of that check is expected for this range.

After round 2 the check reports a third chain, `f81f83e` to `6746c8a`. This one is a repair of a failed fix: migration `0012` had a defect that QA found. The owner's approval of 2026-12-29 described the first two chains only, so it does not cover this one. The repair was committed before the check was run again. No further `fix(` patch is written in this sprint without a new decision by the owner.

On 2026-12-29 the owner accepted `6746c8a` as it stands. The acceptance covers that commit, not later patches.

### Notes from QA round 3 (S3, recorded only)

| ID | File:line | Note |
| :--- | :--- | :--- |
| Q3-1 | `users/migrations/0012_lowercase_stored_emails.py:23` | With three accounts on one address, two of the three pairs are listed, so resolving them can take a second run |
| Q3-2 | `docs/contracts/USERS_CONTRACT.md:242` | The lockout warning holds when the `django-axes` key includes the username, a condition the text omits |
| Q3-3 | `users/migrations/0012_lowercase_stored_emails.py:29` | A named account can be soft-deleted, and the message does not say to look it up with `User.audit_objects` |

### Remediation notes

| Gate | Round | Command | Exit |
| :--- | :--- | :--- | :--- |
| QA Agent (Gate 1) | 1 | `python3 .agents/scripts/check_fix_reproduces.py --range 882b896..HEAD --python venv/bin/python` | 0 |
| QA Agent (Gate 1) | 1 | `python3 .agents/scripts/check_remediation_chain.py --range 882b896..HEAD` | 2 |
| QA Agent (Gate 1) | 1 | `venv/bin/ruff check .` | 0 |
| QA Agent (Gate 1) | 1 | `venv/bin/ruff format --check .` | 0 |
| QA Agent (Gate 1) | 1 | `python3 .agents/scripts/quality_audit.py users` | 0 |
| QA Agent (Gate 1) | 1 | `venv/bin/python -m pytest -q` | 0 |
| QA Agent (Gate 1) | 2 | `python3 .agents/scripts/check_fix_reproduces.py --range 882b896..HEAD --python venv/bin/python` | 0 |
| QA Agent (Gate 1) | 2 | `python3 .agents/scripts/check_remediation_chain.py --range 882b896..HEAD` | 2 |
| QA Agent (Gate 1) | 2 | `venv/bin/ruff check .` | 0 |
| QA Agent (Gate 1) | 2 | `venv/bin/ruff format --check .` | 0 |
| QA Agent (Gate 1) | 2 | `python3 .agents/scripts/quality_audit.py users` | 0 |
| QA Agent (Gate 1) | 2 | `venv/bin/python -m pytest -q` | 0 |

## 🛑 Abort Criteria

| Criterion | Command | Exit | Observation |
| :--- | :--- | :--- | :--- |

## ✅ Plan Results

| Section | Row | Check | Result |
| :--- | :--- | :--- | :--- |
