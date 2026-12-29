# Hotfix: H-001-TOKEN_LOGIN_LOCKOUT

**File**: `docs/hotfixes/H-001-TOKEN_LOGIN_LOCKOUT.md` (RA-03)
**Severity**: `HIGH`
**Detected**: 2026-12-29 · **Resolved**: 2026-12-29

---

## 1. Symptom

In a host that uses `django-axes` 8 and is configured as the contract asked, failed logins through the simplejwt token endpoint are stored by `django-axes` with `username=None`. All accounts then share one counter per IP. Reproduced with the app installed in `Django-Pro-Template`: after six wrong passwords for one account, a second account was refused from the same IP with its right password. Anyone behind a shared address can lock out every other user there for the cool-off period.

## 2. Root Cause

`AXES_USERNAME_FORM_FIELD` names a single key. Django's login form sends the address as `username`, and simplejwt sends it as `email`, the model's `USERNAME_FIELD`. The contract asked for `"username"`, which covers only the form. The check `users.W002` accepted that value, and the test suite covered only `/admin/login/`.

`django-axes` 9.0.0 and later fall back to `USERNAME_FIELD`, so with `"username"` pinned they name the account, but they count each spelling of an address apart. With neither that setting nor a callable, both versions store the failures of the login form as `None`, and a lockout that counts by username never applies to them.

The first independent review found two more causes. The contract never asked for `AXES_LOCKOUT_PARAMETERS`, whose default locks by IP alone, so a host that followed it kept the symptom. And `django-axes` looks the account up under the key named by `AXES_USERNAME_FORM_FIELD`: the first version of the fix ignored that key, so with a value other than `username` or `email` a lockout that counts by username never applied to the login form.

The second review found the last one. No document asked for `AxesStandaloneBackend` or `AxesMiddleware`. A project that followed them recorded the failed logins and never refused one; only the axes checks `axes.W003` and `axes.W002` said so. The harness had both settings, so no test could show it.

The third review found that asking for the backend turned on a lockout that never expires, because `AXES_COOLOFF_TIME` is `None` by default. Three mistakes in total would have locked an account until an administrator reset it. It also found setup steps that failed when followed literally. `149b62f` corrects both.

The app supports 8.3 and later, and the template pins 8.3.1. The defect predates Sprint 005.

## 3. Fix Applied

| File | Change |
| :--- | :--- |
| `users/lockout.py` | New `account_name`: the lowercase address of any login, cut to the 255 characters of the axes column. It also reads the key named by `AXES_USERNAME_FORM_FIELD` |
| `users/checks.py` | `users.W002` asks for `AXES_USERNAME_CALLABLE`. New `users.W003` asks for `AXES_LOCKOUT_PARAMETERS` |
| `tests_harness/settings.py` | Uses the new requirement |
| `docs/contracts/USERS_CONTRACT.md`, `README.md`, `users/README.md` | One settings block and one URL block with what the app needs, equal in the three documents |
| `tests_harness/test_documented_host.py` | Builds a new project from the contract alone. Checks lockout and its expiry at both logins, code delivery, step-up and token rotation |

Branch/commit: `hotfix/H-001` → `8716760`, and `91445c3` after the review.

## 4. Verification

| Check | Result |
| :--- | :--- |
| `pytest -q` on Django 6.1.4 with axes 9.1.1, and on the exact minimums with axes 8.3.0 | 156 passed on each |
| `test_token_login_failures_lock_only_their_own_account` on the code of `782d460` | Fails with axes 8.3.0, passes with 9.1.1 |
| `test_both_logins_and_every_spelling_share_one_allowance` on the code of `782d460` | Fails with both |
| `test_lockout_holds_for_any_axes_form_field` on the code of `600e68b` | Fails with both for the value `login` |
| `test_documented_host.py` with one of 12 pieces of the contract removed each time | Fails in the 12 cases. It does not detect a missing `AXES_FAILURE_LIMIT`, whose value is a suggestion, nor the order of the axes middleware |
| Suite inside `Django-Pro-Template` 0.2.1, Django 6.0.11, axes 8.3.1 | 172 passed, 21 of them from the template |
| Six failures on one account, then a login of another from the same IP, in the template | Refused before the fix, accepted after it |

Not verified: PostgreSQL, Redis, a mail server and a web server over the network.

The fourth review found no blocking defect. Its sentences to correct are corrected in the documents. Its three findings about code and older documents are P2-18 to P2-20 in the global roadmap.

## 5. Rule Amendment Check

- [x] Systemic: yes. The harness hid three host requirements in a row. `test_documented_host.py` now runs what the contract says, so no new rule is proposed.
- [x] ADR: not applicable.
- [x] Master Ledger entry added under `[Unreleased]`.
