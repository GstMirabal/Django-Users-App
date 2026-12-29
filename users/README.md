# `users`

Identity and access management for Django: accounts, credentials, two-factor
authentication and encrypted personal data.

This file travels with the package. If you are reading it inside a vendored
copy, the full documentation lives at
[GstMirabal/Django-Users-App](https://github.com/GstMirabal/Django-Users-App).

## What is in here

| Module | Holds |
| :--- | :--- |
| `models/` | `User` (email login, UUID primary key), `UserProfile`, `UserSecret`, `UserSecretAudit` |
| `serializers/` | Request and response shapes for the nine endpoints |
| `views.py` | The viewset behind `users.urls` |
| `services.py` | Verification codes and TOTP enrolment |
| `encryption.py` | Fernet encryption and HMAC blind indexing |
| `step_up.py` | Re-authentication grants, held in the cache and the session |
| `permissions.py` | `IsVerified` and `RequiresStepUp` |
| `defaults.py` | Settings this app reads, and the fallbacks it applies |
| `events.py` | Signals the app emits for a host to act on |
| `lockout.py` | Tells `django-axes` which account a login names |
| `checks.py` | Startup checks for host configuration the app cannot supply |

## Installing it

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

> [!IMPORTANT]
> `AUTH_USER_MODEL` can only be set before a project's first migration, so this
> app goes into a **new** project. It cannot be added to one that already has
> auth data.

The project also has to supply a cache shared across workers and a receiver for
`verification_code_issued`. Each requirement is explained, with the reason it
cannot be defaulted, in [`USERS_CONTRACT.md`](https://github.com/GstMirabal/Django-Users-App/blob/main/docs/contracts/USERS_CONTRACT.md).
`manage.py check` does not report every omission: without `AXES_COOLOFF_TIME`,
for example, it says nothing.

## What the vault stores

`UserSecret` holds `dni`, `phone_number` and `date_of_birth`. They are encrypted
at rest with Fernet — symmetric AES-CBC with an HMAC, not a key pair — and
blind-indexed so exact-match lookup still works without decrypting a column.

Every field is **write-only through the API**: a stored value can be replaced
but never read back, and the response echoes nothing. Each write appends a
`UserSecretAudit` row carrying the client address. Writing requires a verified
account and a re-authentication within the step-up window.

## Security features

* **JWT authentication** — stateless sessions with rotating refresh tokens and
  a blacklist.
* **TOTP two-factor** — compatible with any authenticator app, with recovery
  codes issued once and anti-replay that holds across workers.
* **Step-up authentication** — sensitive writes and irreversible deletion
  require a recent password re-entry, for session and bearer-token clients.
* **Brute-force protection** — `django-axes` lockout covering `/me/reauth/` as
  well as login.
* **Role-based access** — `role` on the profile is read-only through the API, so
  an account cannot promote itself.
* **Restrained admin** — the inline for encrypted fields is an allow-list, so a
  new encrypted column is not exposed to the admin DOM by default.
* **GDPR anonymisation** — irreversible erasure layered on soft deletion.
  `restore()` refuses an anonymised row.
