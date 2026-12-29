# Agent Assignment — Sprint 005 (backend-users)

Source: `IMPLEMENTATION_PLAN.md` (`## Work`), Phase 4.1.

Mode: **claude-code**, `delegation_mode: native`. The main session writes every unit under the ruleset of the named profile, because the units share files and run in series. QA and Tester run as subagents in fresh context.

## Staffing

| # | Target | Operation | Mode | Assignee | Destination | Ruleset file |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| W1 | `requirements.txt` | modify | ruleset | `implementer_agent` | N/A | `agents/implementer_agent.md` |
| W2 | `requirements-dev.txt` | modify | ruleset | `implementer_agent` | N/A | `agents/implementer_agent.md` |
| W3 | `ruff.toml` | modify | ruleset | `implementer_agent` | N/A | `agents/implementer_agent.md` |
| W4 | `users/` y `tests_harness/` | modify | ruleset | `implementer_agent` | N/A | `agents/implementer_agent.md` |
| W5 | `users/models/secrets.py` | modify | ruleset | `implementer_agent` | N/A | `agents/implementer_agent.md` |
| W6 | `users/services.py` | modify | ruleset | `implementer_agent` | N/A | `agents/implementer_agent.md` |
| W7 | `users/models/user.py` | modify | ruleset | `implementer_agent` | N/A | `agents/implementer_agent.md` |
| W8 | `users/managers.py` | modify | ruleset | `implementer_agent` | N/A | `agents/implementer_agent.md` |
| W9 | `users/serializers/registration.py` | modify | ruleset | `implementer_agent` | N/A | `agents/implementer_agent.md` |
| W10 | `users/serializers/user.py` | modify | ruleset | `implementer_agent` | N/A | `agents/implementer_agent.md` |
| W11 | `users/serializers/secrets.py` | modify | ruleset | `implementer_agent` | N/A | `agents/implementer_agent.md` |
| W12 | `users/views.py` | modify | ruleset | `implementer_agent` | N/A | `agents/implementer_agent.md` |
| W13 | `users/views.py` | modify | ruleset | `implementer_agent` | N/A | `agents/implementer_agent.md` |
| W14 | `users/views.py` | modify | ruleset | `implementer_agent` | N/A | `agents/implementer_agent.md` |
| W15 | `users/signals.py` | modify | ruleset | `implementer_agent` | N/A | `agents/implementer_agent.md` |
| W16 | `users/tests/test_api.py` | modify | ruleset | `implementer_agent` | N/A | `agents/implementer_agent.md` |
| W17 | `pyproject.toml` | modify | ruleset | `implementer_agent` | N/A | `agents/implementer_agent.md` |
| W18 | `users/urls.py` | modify | ruleset | `implementer_agent` | N/A | `agents/implementer_agent.md` |
| W19 | `docs/decisions/ADR-0006-encrypted-two-factor-material.md` | create | ruleset | `doc_orchestrator` | N/A | `agents/doc_orchestrator.md` |
| W20 | `docs/decisions/ADR-0007-suspension-through-is-active.md` | create | ruleset | `doc_orchestrator` | N/A | `agents/doc_orchestrator.md` |
| W21 | `docs/contracts/USERS_CONTRACT.md` | modify | ruleset | `doc_orchestrator` | N/A | `agents/doc_orchestrator.md` |
| W22 | `.github/workflows/ci.yml` | modify | ruleset | `implementer_agent` | N/A | `agents/implementer_agent.md` |
| W23 | `users/migrations/0012_lowercase_stored_emails.py` | create | ruleset | `implementer_agent` | N/A | `agents/implementer_agent.md` |
| W24 | `users/services.py` | modify | ruleset | `implementer_agent` | N/A | `agents/implementer_agent.md` |
| W25 | `users/managers.py` | modify | ruleset | `implementer_agent` | N/A | `agents/implementer_agent.md` |
| W26 | `users/serializers/secrets.py` | modify | ruleset | `implementer_agent` | N/A | `agents/implementer_agent.md` |
| W27 | `users/admin.py` | modify | ruleset | `implementer_agent` | N/A | `agents/implementer_agent.md` |
| W28 | `docs/contracts/USERS_CONTRACT.md` | modify | ruleset | `doc_orchestrator` | N/A | `agents/doc_orchestrator.md` |

## Candidates

| Candidate | Units | Criterion (a/b) | Evidence | Decision | Reason |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Django implementer | W5-W16 | a | `grep -c "users/" docs/sprints/005-backend-users/IMPLEMENTATION_PLAN.md` | reuse | `implementer_agent` with `rules/django_backend_standard.md` covers the units; no A/B shows a saving |

## Disagreements with the plan

None
