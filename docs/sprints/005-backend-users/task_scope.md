# Task Scope — Sprint 005 (backend-users)

Source: `IMPLEMENTATION_PLAN.md` (`## Work`), base `882b896`. Phase 4.3.
Model and Effort record the session that executes the units: Claude Opus 5.6 in the main session.
`Est. cost` comes from `config/unit_cost_estimates.json` by operation, file type and risk.

## Work

| # | File | Operation | Risk | Assignee | Model | Effort | Est. cost | Suspend after | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| W1 | `requirements.txt` | modify | medium | `implementer_agent` | opus | medium | 10101 | | ⏳ |
| W2 | `requirements-dev.txt` | modify | low | `implementer_agent` | opus | medium | 4613 | | ⏳ |
| W3 | `ruff.toml` | modify | low | `implementer_agent` | opus | medium | 4613 | | ⏳ |
| W4 | `users/` y `tests_harness/` | modify | low | `implementer_agent` | opus | medium | 4717 | | ⏳ |
| W5 | `users/models/secrets.py` | modify | high | `implementer_agent` | opus | medium | 66204 | | ⏳ |
| W6 | `users/services.py` | modify | medium | `implementer_agent` | opus | medium | 10101 | | ⏳ |
| W7 | `users/models/user.py` | modify | high | `implementer_agent` | opus | medium | 66204 | | ⏳ |
| W8 | `users/managers.py` | modify | high | `implementer_agent` | opus | medium | 66204 | yes | ⏳ |
| W9 | `users/serializers/registration.py` | modify | medium | `implementer_agent` | opus | medium | 10101 | | ⏳ |
| W10 | `users/serializers/user.py` | modify | medium | `implementer_agent` | opus | medium | 10101 | | ⏳ |
| W11 | `users/serializers/secrets.py` | modify | medium | `implementer_agent` | opus | medium | 10101 | | ⏳ |
| W12 | `users/views.py` | modify | medium | `implementer_agent` | opus | medium | 10101 | | ⏳ |
| W13 | `users/views.py` | modify | high | `implementer_agent` | opus | medium | 66204 | | ⏳ |
| W14 | `users/views.py` | modify | low | `implementer_agent` | opus | medium | 4717 | | ⏳ |
| W15 | `users/signals.py` | modify | low | `implementer_agent` | opus | medium | 4717 | | ⏳ |
| W16 | `users/tests/test_api.py` | modify | low | `implementer_agent` | opus | medium | 4717 | | ⏳ |
| W17 | `pyproject.toml` | modify | low | `implementer_agent` | opus | medium | 4613 | | ⏳ |
| W18 | `users/urls.py` | modify | low | `implementer_agent` | opus | medium | 4717 | yes | ⏳ |
| W19 | `docs/decisions/ADR-0006-encrypted-two-factor-material.md` | create | low | `doc_orchestrator` | opus | medium | 115354 | | ⏳ |
| W20 | `docs/decisions/ADR-0007-suspension-through-is-active.md` | create | low | `doc_orchestrator` | opus | medium | 115354 | | ⏳ |
| W21 | `docs/contracts/USERS_CONTRACT.md` | modify | medium | `doc_orchestrator` | opus | medium | 3753 | | ⏳ |
| W22 | `.github/workflows/ci.yml` | modify | low | `implementer_agent` | opus | medium | 4613 | | ⏳ |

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
