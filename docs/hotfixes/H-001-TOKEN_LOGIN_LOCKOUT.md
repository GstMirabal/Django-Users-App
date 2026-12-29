# Hotfix: H-001-TOKEN_LOGIN_LOCKOUT

**File**: `docs/hotfixes/H-001-TOKEN_LOGIN_LOCKOUT.md` (RA-03)
**Severity**: `HIGH`
**Detected**: 2026-12-29 · **Resolved**: pending

---

## 1. Symptom

In a host configured as the contract asks, failed logins through the simplejwt token endpoint are stored by `django-axes` with `username=None`. All accounts then share one counter per IP. Reproduced with the app installed in `Django-Pro-Template`: after six wrong passwords for one account, a second account was refused from the same IP with its right password. Anyone behind a shared address can lock out every other user there for the cool-off period.

## 2. Root Cause

`AXES_USERNAME_FORM_FIELD` names a single key. Django's login form sends the address as `username`, and simplejwt sends it as `email`, the model's `USERNAME_FIELD`. The contract asked for `"username"`, which covers only the form. The check `users.W002` accepted that value, and the test suite covered only `/admin/login/`.

The defect predates Sprint 005.

## 3. Fix Applied

Pending.

## 4. Verification

Pending.
