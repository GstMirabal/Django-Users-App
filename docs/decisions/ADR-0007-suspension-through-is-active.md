# 📜 ADR-0007: Suspension takes effect through `is_active`
**Status**: `Accepted`
**Date**: 2026-12-29
**Triggers**: 2, 3 (`rules/documentation_standard.md §3.1`)

---

## 1. Context

`User.is_suspended` was shown in the admin site and nothing read it. An administrator could suspend an account, and its owner kept logging in and using tokens already issued.

This app does not own the login. The host chooses the authentication backends and the token library, so a check written here only covers the endpoints of this app.

Django's `ModelBackend` and `simplejwt` both refuse a user whose `is_active` is false. They check it at login and again on every request.

## 2. Decision

- `User.save()` sets `is_active` to false whenever `is_suspended` is true.
- `User.reinstate()` clears the suspension and its reason, and sets `is_active` to true.
- Migration `0011` deactivates the accounts that were already suspended.

`is_suspended` keeps its meaning as the reason why an account is inactive.

## 3. Consequences

**Easier.** A suspension works in every host with no configuration, and it stops open sessions and issued tokens on their next request.

**Harder.** Clearing `is_suspended` alone does not restore access, because the model cannot know whether the account was already inactive for another reason. The admin form says so, and `reinstate()` does both steps.

`QuerySet.update(is_suspended=True)` does not call `save()`, so it does not deactivate anyone. A host that suspends in bulk has to set both fields.

Accounts already marked as suspended lose access when `0011` runs. Reversing the migration does not reactivate them.

## 4. Deciders

Repository owner, by approving the Sprint #005 plan.

## 5. Considered Options

| Option | Pros | Cons |
| :--- | :--- | :--- |
| **Tie the flag to `is_active`** (chosen) | Enforced by code every host already runs; covers sessions and tokens | Two flags to clear on reinstatement; `update()` bypasses it |
| A permission class on this app's endpoints | Small change | The rest of the host stays open to a suspended user |
| An authentication backend shipped by the app | Explicit | Each host has to install it, and token authentication does not go through it |
| Remove `is_suspended` | One flag | Loses the distinction between a closed account and a suspended one, and its reason |

---
*Immutable once Accepted — a changed decision gets a new ADR that supersedes this one, never an in-place edit (`rules/documentation_standard.md §3`).*
