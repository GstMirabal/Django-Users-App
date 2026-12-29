"""Runs a new project configured with the settings that the documents give.

The harness configures itself, so it cannot show that a document leaves out a
requirement. These tests take the settings from the document instead.
"""

import os
import re
import secrets
import subprocess
import sys
from pathlib import Path

import pytest
from cryptography.fernet import Fernet

ROOT = Path(__file__).resolve().parent.parent
CONTRACT = "docs/contracts/USERS_CONTRACT.md"

URLS = """
from django.contrib import admin
from django.urls import include, path
from rest_framework_simplejwt.views import TokenObtainPairView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("token/", TokenObtainPairView.as_view()),
    path("api/v1/users/", include("users.urls")),
]
"""

SCENARIO = """
import django
django.setup()
from django.conf import settings
from django.core.checks import run_checks
from django.core.management import call_command
from django.test import Client
from users.models import User

settings.ALLOWED_HOSTS = ["testserver"]
settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
call_command("migrate", verbosity=0)
for name in ("ana", "bob", "eve"):
    user = User(email=f"{name}@example.test", username=name, is_staff=True)
    user.set_password("Right-pass-1")
    user.save()

def form(name, password):
    data = {"username": f"{name}@example.test", "password": password}
    return Client().post("/admin/login/", data).status_code

def token(name, password):
    data = {"email": f"{name}@example.test", "password": password}
    return Client().post("/token/", data, content_type="application/json")

print("checks", sorted(m.id for m in run_checks()))
for _ in range(5):
    form("ana", "wrong")
    token("eve", "wrong")
print("locked", form("ana", "Right-pass-1"), token("eve", "Right-pass-1").status_code)
login = token("bob", "Right-pass-1")
bearer = {"HTTP_AUTHORIZATION": "Bearer " + login.json()["access"]}
print("others", form("bob", "Right-pass-1"), login.status_code)
print("bearer", Client().get("/api/v1/users/me/", **bearer).status_code)
"""


def _documented_settings(document: str) -> str:
    """Returns the settings block of a document."""
    blocks = re.findall(r"```python\n(.*?)```", (ROOT / document).read_text(), re.DOTALL)
    return next(block for block in blocks if "INSTALLED_APPS" in block)


@pytest.mark.parametrize("document", ["README.md", "users/README.md"])
def test_every_document_gives_the_same_settings(document: str) -> None:
    """Only the block of the contract runs, so the others have to be equal."""
    assert _documented_settings(document) == _documented_settings(CONTRACT)


def test_a_project_with_the_documented_settings_is_protected(tmp_path: Path) -> None:
    """Failed logins lock their own account, at both logins, and nobody else's."""
    env = {k: v for k, v in os.environ.items() if k != "DJANGO_SETTINGS_MODULE"} | {
        "MASTER_KEY": Fernet.generate_key().decode(),
        "ENCRYPTION_PEPPER": secrets.token_hex(32),
        "PYTHONPATH": os.pathsep.join([str(tmp_path), str(ROOT)]),
    }

    def run(*args: str) -> str:
        result = subprocess.run(
            [sys.executable, *args],
            cwd=tmp_path,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr
        return result.stdout

    run("-m", "django", "startproject", "host", ".")
    with (tmp_path / "host/settings.py").open("a") as settings:
        settings.write(_documented_settings(CONTRACT))
    (tmp_path / "host/urls.py").write_text(URLS)
    env["DJANGO_SETTINGS_MODULE"] = "host.settings"

    # W001 is right: the receiver is code that each project writes.
    assert run("-c", SCENARIO).splitlines() == [
        "checks ['users.W001']",
        "locked 429 401",
        "others 302 200",
        "bearer 200",
    ]
