# 📄 Contract: USERS
**File**: `docs/contracts/USERS_CONTRACT.md` (RA-06 Option B naming)
**Module**: USERS
**Last Audit Sprint**: #005
**Last Audit Date**: 2026-12-29

---

The REST surface this app exposes, mounted wherever the host project includes `users.urls` — `api/v1/users/` in the examples below. Reference material: shapes and status codes, no rationale. The reasoning behind each control lives in the ADRs linked from `docs/architecture/USERS_BLUEPRINT.md`.

Authentication is whatever the host project configures. Both session and bearer-token clients are supported on every authenticated endpoint, including the step-up gated ones ([ADR-0002](../decisions/ADR-0002-hybrid-step-up-authentication.md)).

## Permission vocabulary

| Gate | Meaning |
| :--- | :--- |
| `AllowAny` | No authentication. |
| `IsAuthenticated` | A valid session or bearer token. |
| `IsVerified` | The account completed email verification (`user.is_verified`). |
| `RequiresStepUp` | The caller re-entered their password within `STEP_UP_WINDOW_SECONDS` (default 300). |

`sensitive` throttle scope: 5 requests per minute, shared by every endpoint that declares it. Exceeding it answers `429`.

An endpoint that reads a body answers `400` when the body is not a JSON object, or when a text field holds a list or an object. A number is read as its text.

---

## `POST register/`

Creates an account and issues a verification code.

**Auth**: `AllowAny` · **Throttle**: `sensitive`

| Field | Type | Required |
| :--- | :--- | :--- |
| `email` | string | yes — unique, stored in lowercase, becomes the login identifier |
| `username` | string | yes — unique |
| `password` | string | yes — validated against the host's `AUTH_PASSWORD_VALIDATORS`. `UserAttributeSimilarityValidator` has no effect, because the check runs without the user's data |
| `password_confirm` | string | yes — must equal `password` |
| `language_code` | string | no — defaults to `en-us` |

| Status | Body |
| :--- | :--- |
| `201` | `{"detail": "...", "user_id": "<uuid>", "email": "..."}` |
| `400` | Field errors. `password_confirm` mismatch reports under that key. An email or username another account holds is refused, including soft-deleted accounts; an anonymised account releases both. |

Creating a user also provisions its `UserProfile` and `UserSecret` atomically, via a `post_save` receiver. A failure there rolls the user creation back.

The verification code is **announced, not delivered**: `verification_code_issued` fires with the plaintext, and the host sends it. See *Host requirements* below.

## `POST verify/`

Consumes a verification code.

**Auth**: `AllowAny` · **Throttle**: `sensitive`

| Field | Type |
| :--- | :--- |
| `email` | string |
| `code` | string |

| Status | Meaning |
| :--- | :--- |
| `200` | Verified. `is_verified` becomes true and both code columns are cleared. |
| `400` | Missing field, wrong code, or **expired** code — the response does not distinguish, deliberately. |
| `404` | No such user. The email is matched in any letter case. |

Codes expire after `VERIFICATION_OTP_TTL_MINUTES` (default 15). Comparison is constant-time. Success appends a `UserSecretAudit` row.

## `GET, PATCH me/`

Reads or updates the caller's own core record.

**Auth**: `IsAuthenticated`

Readable: `id`, `email`, `username`, `is_verified`, `profile`, `failed_login_attempts`, `date_joined`. Of those, `id`, `is_verified`, `failed_login_attempts` and `date_joined` are read-only.

Changing `email` requires a step-up grant. It resets `is_verified` to false and issues a verification code for the new address through `verification_code_issued`. Changing only the letter case is not a change.

| Status | Body |
| :--- | :--- |
| `200` | The serialized user. |
| `400` | Validation errors on `PATCH`, including an email or username another account holds. |
| `403` | A different `email` without a valid step-up. |

## `PATCH me/profile/`

Updates preferences and presentation data.

**Auth**: `IsAuthenticated`

Writable: `timezone`, `preferred_currency`, `language_code`, `avatar`, `bio`, `email_notifications_enabled`. `role` is exposed read-only — a user cannot promote themselves.

## `POST me/reauth/`

Proves password possession and opens the step-up window.

**Auth**: `IsAuthenticated` · **Throttle**: `sensitive`

| Field | Type |
| :--- | :--- |
| `password` | string |

| Status | Meaning |
| :--- | :--- |
| `200` | Step-up granted for `STEP_UP_WINDOW_SECONDS`. |
| `400` | No password supplied — a client error, not a failed credential. |
| `403` | Wrong password, or an account locked by `django-axes`. |

Re-authentication goes through the host's authentication backend, so a lockout backend such as `django-axes` counts failed attempts here as it does on login.

## `PATCH me/secrets/`

Writes identity data into the encrypted vault.

**Auth**: `IsAuthenticated` + `IsVerified` + `RequiresStepUp`

| Field | Type | Notes |
| :--- | :--- | :--- |
| `dni` | string | Encrypted, blind-indexed, unique |
| `phone_number` | string | Encrypted, blind-indexed |
| `date_of_birth` | date (`YYYY-MM-DD`) | Encrypted |

At least one field is required. **Every field is write-only**: a stored value can be overwritten but never read back through the API, and the response echoes nothing. Each written field appends a `UserSecretAudit` row carrying the client IP.

| Status | Meaning |
| :--- | :--- |
| `200` | `{"detail": "Sensitive data stored, encrypted at rest."}` |
| `400` | No known field supplied, or a `dni` another account already stored. |
| `403` | Not verified, or no valid step-up. |

## `POST me/2fa/setup/`

Begins TOTP enrolment.

**Auth**: `IsAuthenticated` · **Throttle**: `sensitive`

| Status | Body |
| :--- | :--- |
| `200` | `{"detail": "...", "otp_uri": "otpauth://...", "secret": "...", "recovery_codes": [8 strings]}` |
| `400` | Two-factor is already active — deactivate before reconfiguring. |

The recovery codes are returned **once**. They are stored encrypted, and no endpoint returns them again. `VerificationService.consume_recovery_code(user, code)` redeems each one once ([ADR-0006](../decisions/ADR-0006-encrypted-two-factor-material.md)).

## `POST me/2fa/activate/`

Confirms enrolment with a live token.

**Auth**: `IsAuthenticated` · **Throttle**: `sensitive`

| Field | Type |
| :--- | :--- |
| `token` | string — 6 digits |

| Status | Meaning |
| :--- | :--- |
| `200` | `two_factor_enabled` becomes true. |
| `400` | Missing, invalid, expired, or **already used** token. |

Accepts a ±1 time-step drift. A token is accepted once and refused for the rest of its 90-second life, which requires a cache shared across workers — see *Host requirements*.

## `POST me/anonymize/`

Irreversibly anonymises the account.

**Auth**: `IsAuthenticated` + `IsVerified` + `RequiresStepUp`

| Field | Type |
| :--- | :--- |
| `confirmation` | string — must equal `delete <the caller's email>` |

| Status | Meaning |
| :--- | :--- |
| `200` | Identity rewritten, every encrypted column nulled, profile metadata, last IP and suspension reason cleared, avatar file deleted, row soft-deleted. |
| `400` | `confirmation` is a list or an object. |
| `403` | Confirmation string did not match, or no valid step-up. |

**This cannot be undone.** `restore()` explicitly refuses anonymised rows.

Postal addresses are deleted unless another row references them, in this app or in the host. `UserSecretAudit` rows keep their source IP, as the security trail of sensitive writes: a host with a stricter retention policy has to purge them itself.

Accounts anonymised before Sprint #005 can still hold an IP, a suspension reason and postal addresses. `User.audit_objects.filter(is_anonymized=True).anonymize()` clears them, and is safe to repeat. The avatar files of those accounts stay in storage, because the row no longer names them.

---

## Host requirements

The app is not self-contained. A host project must provide:

| Requirement | Why |
| :--- | :--- |
| `AUTH_USER_MODEL = "users.User"` | The app ships a custom user model, so it cannot be added to a project with existing auth data. |
| `MASTER_KEY`, `ENCRYPTION_PEPPER` | Fernet encryption and blind indexing of every stored secret. |
| **A cache shared across workers** | TOTP anti-replay and step-up grants. On a per-process backend both silently fail under more than one worker — the request lands on a worker that never saw the earlier state. |
| `users.urls` included | Nothing is routed otherwise. |
| `axes.backends.AxesStandaloneBackend` first in `AUTHENTICATION_BACKENDS` | Without it, `django-axes` records the failed logins and never refuses one. `manage.py check` reports `axes.W003`. |
| `axes.middleware.AxesMiddleware` last in `MIDDLEWARE` | Without it, a locked login form shows its normal error page instead of answering `429`. `manage.py check` reports `axes.W002`. |
| `AXES_LOCKOUT_PARAMETERS = [["username", "ip_address"]]` | The default of `django-axes` is `["ip_address"]`: one user who fails too often locks out everyone behind the same IP. A host that wants that sets the value itself. |
| `AXES_COOLOFF_TIME` | The default of `django-axes` is `None`: a lockout never expires. A successful token login does not clear the count either, so a few mistakes made months apart would lock an account until an administrator runs `axes_reset`. `manage.py check` does not report its absence. An attempt during the lockout starts the period again, even with the right password. |
| `AXES_FAILURE_LIMIT` | The default is 3. The value of the block is a suggestion. |
| `AXES_USERNAME_CALLABLE = "users.lockout.account_name"` | Django's login form (`/admin/login/`, `LoginView`) sends the address as `username`, and simplejwt sends it as `email`. Without this, the logins that `django-axes` can name depend on its version and on `AXES_USERNAME_FORM_FIELD`. The failures of the others are stored as `username=None`, so either no account is locked or all those behind one IP are. Each spelling of an address is also counted apart. No exception is raised. |
| **A receiver for `verification_code_issued`** | The app issues verification codes and does not deliver them. Without a receiver, registration succeeds and the account can never be verified: the stored column is encrypted and never read back, so the signal carries the only readable copy. |
| `REST_FRAMEWORK["DEFAULT_AUTHENTICATION_CLASSES"]` including `JWTAuthentication` | DRF's own default is session and basic authentication. A bearer token is simply not recognised without it, so every authenticated endpoint answers a token client `403` — including `me/reauth/`, which makes the step-up gated endpoints unreachable for exactly the clients ADR-0002 exists to serve. |
| `ROTATE_REFRESH_TOKENS` and `BLACKLIST_AFTER_ROTATION` in `SIMPLE_JWT` | Both are off in simplejwt. Without them, a refresh token stays valid until it expires, also after it has been used. |

These two blocks cover the table, except the cache and the receiver. The test suite runs a new project with exactly these blocks and the receiver of *Delivering the verification code*:

```python
# settings.py, after the settings that `startproject` writes
import os
from datetime import timedelta

INSTALLED_APPS += [
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "axes",
    "users",
]
MIDDLEWARE += ["axes.middleware.AxesMiddleware"]  # has to be the last one
AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",  # has to be the first one
    "django.contrib.auth.backends.ModelBackend",
]
AUTH_USER_MODEL = "users.User"

MASTER_KEY = os.environ["MASTER_KEY"]
ENCRYPTION_PEPPER = os.environ["ENCRYPTION_PEPPER"]

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework.authentication.SessionAuthentication",
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
}
SIMPLE_JWT = {
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
}
AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = timedelta(hours=1)
AXES_LOCKOUT_PARAMETERS = [["username", "ip_address"]]
AXES_USERNAME_CALLABLE = "users.lockout.account_name"
```

```python
# urls.py, instead of what `startproject` writes
from django.contrib import admin
from django.urls import include, path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/users/", include("users.urls")),
    path("api/v1/token/", TokenObtainPairView.as_view()),
    path("api/v1/token/refresh/", TokenRefreshView.as_view()),
]
```

The `sensitive` throttle rate is **not** on this list. The app supplies its own
default of 5 requests a minute, and a host that sets
`DEFAULT_THROTTLE_RATES["sensitive"]` overrides it. That was a host requirement
until Sprint #004, when vendoring the app into a real project returned `500`
from registration, verification and re-authentication: DRF's `ScopedRateThrottle`
raises `ImproperlyConfigured` for an unknown scope, and a reusable app should
not fail that way because a host has not read a table.

The receiver, `AXES_USERNAME_CALLABLE` and `AXES_LOCKOUT_PARAMETERS` are checked at startup, because none of them raises an exception on its own. `manage.py check` reports `users.W001` for the receiver, `users.W002` for `AXES_USERNAME_CALLABLE` and `users.W003` for `AXES_LOCKOUT_PARAMETERS`.

### Two-factor authentication at login

This app enrols a second factor and verifies it. **It does not ask for it at login**, because the host owns the login endpoint. Until the host adds that step, `two_factor_enabled` protects nothing. A login that honours it calls, after checking the password:

| Call | Accepts |
| :--- | :--- |
| `VerificationService.verify_2fa(user, token)` | The six-digit token of the authenticator |
| `VerificationService.consume_recovery_code(user, code)` | One of the eight recovery codes, once |

Neither method limits attempts. The login endpoint needs its own throttle.

### Suspending an account

Saving a user with `is_suspended` set also clears `is_active`, which Django and simplejwt already enforce ([ADR-0007](../decisions/ADR-0007-suspension-through-is-active.md)). `user.reinstate()` reverses it. `QuerySet.update()` does not call `save()`, so a bulk suspension has to set both fields.

### Upgrading from 2.x

| Migration | Effect |
| :--- | :--- |
| `0010` | Encrypts the stored TOTP secrets. `MASTER_KEY` has to be configured when it runs. |
| `0011` | Deactivates the accounts already marked as suspended. |
| `0012` | Lowercases the stored emails. It stops without changing any when two accounts differ only in letter case, and names both primary keys of each pair. |

After `0012`, an account that was stored with capitals logs in with its address in lowercase. Tell those users before upgrading: on a database that compares text exactly, such as PostgreSQL or SQLite, the old spelling is refused and counts as a failed attempt. A host that prefers to accept any spelling has to lowercase the submitted address before authentication, and needs `AXES_USERNAME_CALLABLE` as *Host requirements* says. Without it, each spelling that the host accepts has its own allowance of attempts.

A host that had pinned `AXES_USERNAME_FORM_FIELD` can leave it, and adds the other axes settings of *Host requirements*. `users.W002` and `users.W003` report only `AXES_USERNAME_CALLABLE` and `AXES_LOCKOUT_PARAMETERS`.

Recovery codes issued by 2.x were never stored and cannot be redeemed. Those users have to enrol again.

### Logging

The app writes to loggers named after its modules (`users.views`, `users.services`, and so on) and configures nothing. Under Django's defaults those records reach no handler, so a host that registers neither a `users` logger nor a root handler discards all of the following:

| Record | Level | Meaning |
| :--- | :--- | :--- |
| Decryption failed — possible `MASTER_KEY` mismatch | `critical` | Stored personal data has become unreadable. The single most important alarm this app raises. |
| Invalid recovery code | `warning` | Guessing against the second factor. |
| TOTP replay attempt | `warning` | A one-time code was presented twice — an active attack indicator. |
| Failed step-up re-authentication | `warning` | Password guessing against an authenticated session. |
| Irreversible anonymisation started | `warning` | The audit trail for an action that cannot be undone. |
| Invalid or expired verification code | `warning` / `info` | Registration-flow abuse. |

```python
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {"users": {"handlers": ["console"], "level": "INFO"}},
}
```

This is not enforced by a system check. A host may route these through the root logger instead, and a warning that fires on a correct configuration teaches people to ignore warnings.

### Delivering the verification code

Put the receiver in an app of the project, called `accounts` in this example, and
import it when the app loads. A receiver in a file that nothing imports is never
connected.

```python
# accounts/receivers.py
from django.core.mail import send_mail
from django.dispatch import receiver

from users.events import verification_code_issued


@receiver(verification_code_issued)
def deliver_verification_code(sender, user, code, expires_at, **kwargs):
    send_mail(
        subject="Verify your account",
        message=f"Your code is {code}. It expires at {expires_at:%H:%M UTC}.",
        from_email=None,
        recipient_list=[user.email],
    )
```

```python
# accounts/apps.py
from django.apps import AppConfig


class AccountsConfig(AppConfig):
    name = "accounts"

    def ready(self):
        from . import receivers  # noqa: F401
```

Add `"accounts"` to `INSTALLED_APPS`, and configure how the project sends mail.
An error raised by the receiver makes registration answer `500` and stores no
user. A new Django 5.2 project tries a mail server on `localhost`; for
development, `EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"`
prints the message instead.

Email is one option. The signal exists because this app cannot know whether a
given project reaches its users by mail, SMS, push or a provider API, and
picking one would impose a template, a subject line and a set of `EMAIL_*`
settings on every consumer.

Optional, with defaults: `STEP_UP_WINDOW_SECONDS` (300), `VERIFICATION_OTP_TTL_MINUTES` (15).

### Strongly recommended

| Setting | Why |
| :--- | :--- |
| `SIMPLE_JWT["SIGNING_KEY"]` set to a value of its own, not `SECRET_KEY` | HS256 is symmetric, so the verification key and the signing key are the same bytes: disclosure of `SECRET_KEY` becomes the ability to mint a token for any user id. The two also rotate differently — rotating `SECRET_KEY` drops sessions and reset links, rotating the JWT key drops every outstanding token for every API client. Sharing one value forces both consequences whenever either is needed. Full reasoning in [ADR-0003](../decisions/ADR-0003-separate-jwt-signing-key.md). |

### Generating the required keys

`MASTER_KEY` must be a valid Fernet key and `ENCRYPTION_PEPPER` a high-entropy
value; neither is something to invent by hand.

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"   # MASTER_KEY
python -c "import secrets; print(secrets.token_hex(32))"                                    # ENCRYPTION_PEPPER
python -c "import secrets; print(secrets.token_urlsafe(64))"                                # SIMPLE_JWT signing key
```

**Rotating `MASTER_KEY` or `ENCRYPTION_PEPPER` after data exists makes the
stored secrets unreadable.** Ciphertext is decryptable only with the key that
wrote it, and a blind index is only searchable under the pepper that built it.
Neither is re-derivable from the stored value, so rotation means re-encrypting
and re-indexing every row while the old values are still available.
