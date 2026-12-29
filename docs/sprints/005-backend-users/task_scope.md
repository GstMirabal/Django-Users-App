# Task Scope — Sprint 005 (backend-users)

Source: `IMPLEMENTATION_PLAN.md` (`## Work`), base `882b896`. Phase 4.3.
Model and Effort record the session that executes the units: Claude Opus 5.6 in the main session.
`Est. cost` comes from `config/unit_cost_estimates.json` by operation, file type and risk.

## Work

| # | File | Operation | Risk | Assignee | Model | Effort | Est. cost | Suspend after | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| W1 | `requirements.txt` | modify | medium | `implementer_agent` | opus | medium | 10101 | | ✅ `c1ad808` |
| W2 | `requirements-dev.txt` | modify | low | `implementer_agent` | opus | medium | 4613 | | ✅ `ed70c4f` |
| W3 | `ruff.toml` | modify | low | `implementer_agent` | opus | medium | 4613 | | ✅ `a1a75ea` |
| W4 | `users/` y `tests_harness/` | modify | low | `implementer_agent` | opus | medium | 4717 | | ✅ `9c1221e` |
| W5 | `users/models/secrets.py` | modify | high | `implementer_agent` | opus | medium | 66204 | | ✅ `b95b404` |
| W6 | `users/services.py` | modify | medium | `implementer_agent` | opus | medium | 10101 | | ✅ `518c51e`, `3f5ef0d`, `b1334c1` |
| W7 | `users/models/user.py` | modify | high | `implementer_agent` | opus | medium | 66204 | | ✅ `0bbe58b`, `00123f7`, `3325257` |
| W8 | `users/managers.py` | modify | high | `implementer_agent` | opus | medium | 66204 | yes | ✅ `8d64968` |
| W9 | `users/serializers/registration.py` | modify | medium | `implementer_agent` | opus | medium | 10101 | | ✅ `de38470` |
| W10 | `users/serializers/user.py` | modify | medium | `implementer_agent` | opus | medium | 10101 | | ✅ `0404b52` |
| W11 | `users/serializers/secrets.py` | modify | medium | `implementer_agent` | opus | medium | 10101 | | ✅ `2d4a7da` |
| W12 | `users/views.py` | modify | medium | `implementer_agent` | opus | medium | 10101 | | ✅ `0bfbf92` |
| W13 | `users/views.py` | modify | high | `implementer_agent` | opus | medium | 66204 | | ✅ `a8bc3ae` |
| W14 | `users/views.py` | modify | low | `implementer_agent` | opus | medium | 4717 | | ✅ `ea7da05` |
| W15 | `users/signals.py` | modify | low | `implementer_agent` | opus | medium | 4717 | | ✅ `ceb2582` |
| W16 | `users/tests/test_api.py` | modify | low | `implementer_agent` | opus | medium | 4717 | | ✅ `78db540` |
| W17 | `pyproject.toml` | modify | low | `implementer_agent` | opus | medium | 4613 | | ✅ `5e23406` |
| W18 | `users/urls.py` | modify | low | `implementer_agent` | opus | medium | 4717 | yes | ✅ `4e8d8c4` |
| W19 | `docs/decisions/ADR-0006-encrypted-two-factor-material.md` | create | low | `doc_orchestrator` | opus | medium | 115354 | | ✅ `989b3b3` |
| W20 | `docs/decisions/ADR-0007-suspension-through-is-active.md` | create | low | `doc_orchestrator` | opus | medium | 115354 | | ✅ `bef1b31` |
| W21 | `docs/contracts/USERS_CONTRACT.md` | modify | medium | `doc_orchestrator` | opus | medium | 3753 | | ✅ `c2c7fbd` |
| W22 | `.github/workflows/ci.yml` | modify | low | `implementer_agent` | opus | medium | 4613 | yes | ✅ `58baf06` |
| W23 | `users/migrations/0012_lowercase_stored_emails.py` | create | high | `implementer_agent` | opus | medium | 54797 | | ✅ `f81f83e`, `6746c8a` |
| W24 | `users/services.py` | modify | medium | `implementer_agent` | opus | medium | 10101 | | ✅ `734b90d` |
| W25 | `users/managers.py` | modify | medium | `implementer_agent` | opus | medium | 10101 | | ✅ `c2d9714` |
| W26 | `users/serializers/secrets.py` | modify | medium | `implementer_agent` | opus | medium | 10101 | | ✅ `43e870c` |
| W27 | `users/admin.py` | modify | medium | `implementer_agent` | opus | medium | 10101 | | ✅ `8340a71` |
| W28 | `docs/contracts/USERS_CONTRACT.md` | modify | low | `doc_orchestrator` | opus | medium | 2798 | | ✅ `d6503c0`, `583d2dd`, `85eb0a0`, `41875c5` |

Total estimate: 601920 `fresh` tokens.

`Suspend after: yes` marks a planned pause. At each one the session runs `python3 .agents/scripts/session_cost.py --bound` and suspends when it reports `SOFT` or `HARD`; on `OK` it continues, because the estimates come from another repository.

## Rule audit — round 1

| Rule | Result |
| :--- | :--- |
| `jurisdictional_lock` | One subject per unit. W12, W13 and W14 share `users/views.py` and run in series. |
| `rules/code_craft.md` section 6 | Each `fix(` unit carries its test and a `Repro:` trailer. |
| `rules/django_backend_standard.md` section 2 | W15 also moves the model imports of `users/signals.py` into the receiver (`RA-02`). |
| `rules/django_backend_standard.md` section 3 | Traceability metadata in every response is not present today and not planned. Carried as S3. |

**Round result**: opened R1-1 (S3); highest S3; next human approval
**Human decision**: 2026-12-29; approval

## Re-plan 1

W23 to W28 answer QA round 1. The A-1 warning stays in the range by decision of the repository owner.

**Human decision**: 2026-12-29; re-plan
