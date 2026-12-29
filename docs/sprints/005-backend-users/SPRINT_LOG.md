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

### A-1 stop

`check_remediation_chain.py` links `b95b404` to `8d64968` and `de38470` to `a8bc3ae`. Each pair is two planned units (W5 and W8, W9 and W13), not a repair of a failed fix. The owner approved the re-plan (W23 to W28) and continuing despite the warning on 2026-12-29. Exit 2 of that check is expected for this range.

### Remediation notes

| Gate | Round | Command | Exit |
| :--- | :--- | :--- | :--- |
| QA Agent (Gate 1) | 1 | `python3 .agents/scripts/check_fix_reproduces.py --range 882b896..HEAD --python venv/bin/python` | 0 |
| QA Agent (Gate 1) | 1 | `python3 .agents/scripts/check_remediation_chain.py --range 882b896..HEAD` | 2 |
| QA Agent (Gate 1) | 1 | `venv/bin/ruff check .` | 0 |
| QA Agent (Gate 1) | 1 | `venv/bin/ruff format --check .` | 0 |
| QA Agent (Gate 1) | 1 | `python3 .agents/scripts/quality_audit.py users` | 0 |
| QA Agent (Gate 1) | 1 | `venv/bin/python -m pytest -q` | 0 |

## 🛑 Abort Criteria

| Criterion | Command | Exit | Observation |
| :--- | :--- | :--- | :--- |

## ✅ Plan Results

| Section | Row | Check | Result |
| :--- | :--- | :--- | :--- |
