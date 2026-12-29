# Structural Audit Report: Sprint 005

| Field | Value |
| :--- | :--- |
| **Date** | 2026-12-29 |
| **Audited commit** | `565db17` on `ai-sprint/005` |
| **Protocol** | `.agents/workflows/audit_workflow.md`, host mode |
| **Executed by** | The main session, on the owner's request. It also wrote the sprint, so this is not an independent review |
| **Verdict** | No structural violation in the repository. Four observations |

## Reason for the audit

`docs-freshness-check` blocked the close: the graph grew from 3,926 to 18,902 nodes since Sprint 004. Of these, 14,495 belong to the `.agents` submodule and 602 to `users/`.

## Checks

| Step | Command or method | Result |
| :--- | :--- | :--- |
| Rule index | Each file of `.agents/rules/` looked up in `agents.md` | 11 of 11 indexed |
| Rule references | `verify_references.py` | exit 0 |
| Rule contradictions | Not read line by line | Not covered beyond the script above |
| Skill standard | `legacy_app_auditor.py`, run inside `.agents` | exit 0 |
| Framework pin | `git -C .agents describe --exact-match --tags` | `v4.46.0`, exit 0 |
| Bridge lock | `.agents/.bridge_claude.lock` against the submodule HEAD | Equal, `d8feaa6` |
| Bridge links | Links under `.claude/`, and the scripts its hooks name | 0 broken links, 8 of 8 scripts present |
| Submodule purity | `git -C .agents status --porcelain` | Empty. Ignored files not listed |
| Document names | Tracked files under `docs/` outside `docs/sprints/` | No rename candidate |
| Empty and `archive/` folders | `find` | None |
| Command references | `verify_commands.py`, run inside `.agents` | exit 0, 13 commands |
| Internal links | 37 relative links in 31 tracked Markdown files | 0 broken |
| Declared paths | 60 paths in documents outside the historical ones | 0 missing |
| Retired names | `otp_secret_key` and `otp_recovery_codes` in current documents | None |
| Rules consistency pass | SkillOpt | Skipped: it needs its own authorization, which was not requested |

## Observations

| ID | Observation | Disposition |
| :--- | :--- | :--- |
| A5-1 | `last_audit_sprint` was edited by hand at `4fb09ed`, which cleared the freshness gate without an audit | Reverted at `565db17`. This report is the basis for the field from now on |
| A5-2 | `CODE_OF_CONDUCT.md` does not exist, and the close protocol asks for it | Owner's decision |
| A5-3 | C4 Level 3 is not drawn for `users` | Advisory warning of the gate |
| A5-4 | `bridge_state.py` reports the Cursor bridge as stale and exits 2 | No action: the repository has no `.cursor/` folder and uses Claude Code |

`branch_sovereignty.py audit` belongs to the close protocol, not to this audit. The session's permissions denied it, so it was not run.
