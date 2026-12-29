# Skill Assignment — Sprint 005 (backend-users)

Source: `IMPLEMENTATION_PLAN.md`, Phase 4.2. Mode: **claude-code**, `delegation_mode: native`.

## 1. Priority ladder

| Rung | Source | Result | Evidence |
| :--- | :--- | :--- | :--- |
| P1 | `skills/manifest_skills.json` | Existing tools cover the sprint | Section 2 |
| P2 | Three-File Standard at Destination | not reached | n/a |

## 2. Per-unit tool resolution

| Unit | Skill / tool | Destination | P1–P2 trail |
| :--- | :--- | :--- | :--- |
| W1-W2 | `pip-audit` in a disposable environment | N/A | P1 |
| W3-W18 | `ruff`, `pytest`, `quality_audit.py`, `graph_query.py` | N/A | P1 |
| W19-W21 | ADR and contract templates of the framework | N/A | P1 |
| W22 | none | N/A | P1 |

## Candidates

| Candidate | Units | Criterion (a/b) | Evidence | Decision | Reason |
| :--- | :--- | :--- | :--- | :--- | :--- |
| None | n/a | n/a | `python3 .agents/scripts/capability_usage.py` reports no repeated skill use | none | No unit needs a packaged skill |

## 3. Skills used

None. The units use command-line tools.

## 4. Skills considered and rejected

| Candidate | Why rejected |
| :--- | :--- |
| `django-expert-3rd` | General guidance; the plan already fixes each decision |

## 5. Gaps

None
