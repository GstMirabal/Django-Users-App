"""Runs a new project configured with the settings that the documents give.

The harness configures itself, so it cannot show that a document leaves out a
requirement. These tests take the settings from the document instead.
"""

import os
import re
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from cryptography.fernet import Fernet

ROOT = Path(__file__).resolve().parent.parent
CONTRACT = "docs/contracts/USERS_CONTRACT.md"

# One line of output for each promise of the documents.
SCENARIO = """
import re
from datetime import timedelta
import django
django.setup()
from axes.models import AccessAttempt
from django.conf import settings
from django.core import mail
from django.core.checks import run_checks
from django.core.management import call_command
from django.test import Client
from django.test.utils import setup_test_environment
from django.utils import timezone
from users.models import User

settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
print("checks", [m.id for m in run_checks()])
call_command("migrate", verbosity=0)
setup_test_environment()
for name in ("ana", "bob", "eve"):
    user = User(email=f"{name}@example.test", username=name, is_staff=True)
    user.set_password("Right-pass-1")
    user.save()

def call(method, path, data, access=None):
    headers = {"HTTP_AUTHORIZATION": f"Bearer {access}"} if access else {}
    return getattr(Client(), method)("/api/v1/" + path, data, "application/json", **headers)

def form(name, password):
    data = {"username": f"{name}@example.test", "password": password}
    return Client().post("/admin/login/", data).status_code

def token(name, password):
    return call("post", "token/", {"email": f"{name}@example.test", "password": password})

for _ in range(5):
    form("ana", "wrong")
    token("eve", "wrong")
print("locked", form("ana", "Right-pass-1"), token("eve", "Right-pass-1").status_code)
print("others", form("bob", "Right-pass-1"), token("bob", "Right-pass-1").status_code)
AccessAttempt.objects.update(attempt_time=timezone.now() - timedelta(hours=2))
print("later", form("ana", "Right-pass-1"), token("eve", "Right-pass-1").status_code)

new = {"email": "new@example.test", "username": "new", "password": "Right-pass-1"}
new["password_confirm"] = new["password"]
print("register", call("post", "users/register/", new).status_code)
code = re.search(r"code is (\\w+)", mail.outbox[0].body)[1]
data = {"email": new["email"], "code": code}
print("verify", call("post", "users/verify/", data).status_code)

pair = token("new", "Right-pass-1").json()
secret = ("patch", "users/me/secrets/", {"phone_number": "+34600000000"}, pair["access"])
before = call(*secret).status_code
call("post", "users/me/reauth/", {"password": "Right-pass-1"}, pair["access"])
print("step-up", before, call(*secret).status_code)
used = {"refresh": pair["refresh"]}
rotated = call("post", "token/refresh/", used)
print("rotation", "refresh" in rotated.json(), call("post", "token/refresh/", used).status_code)
"""


def _block(document: str, filename: str) -> str:
    """Returns the code that a document gives for a file."""
    text = (ROOT / document).read_text(encoding="utf-8")
    blocks = re.findall(r"```python\n(.*?)```", text, re.DOTALL)
    return next(block for block in blocks if block.startswith(f"# {filename}"))


@pytest.mark.parametrize("filename", ["settings.py", "urls.py"])
@pytest.mark.parametrize("document", ["README.md", "users/README.md"])
def test_every_document_gives_the_same_code(document: str, filename: str) -> None:
    """Only the blocks of the contract run, so the others have to be equal."""
    assert _block(document, filename) == _block(CONTRACT, filename)


def test_a_project_built_from_the_contract_keeps_its_promises(tmp_path: Path) -> None:
    """Lockout, delivery, step-up and token rotation, with nothing added."""
    env = {k: v for k, v in os.environ.items() if k != "DJANGO_SETTINGS_MODULE"} | {
        "MASTER_KEY": Fernet.generate_key().decode(),
        "ENCRYPTION_PEPPER": secrets.token_hex(32),
        "PYTHONPATH": str(tmp_path),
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
    run("manage.py", "startapp", "accounts")
    shutil.copytree(ROOT / "users", tmp_path / "users")
    with (tmp_path / "host/settings.py").open("a", encoding="utf-8") as settings:
        settings.write(_block(CONTRACT, "settings.py") + 'INSTALLED_APPS += ["accounts"]\n')
    (tmp_path / "host/urls.py").write_text(_block(CONTRACT, "urls.py"), encoding="utf-8")
    for name in ("accounts/receivers.py", "accounts/apps.py"):
        (tmp_path / name).write_text(_block(CONTRACT, name), encoding="utf-8")
    env["DJANGO_SETTINGS_MODULE"] = "host.settings"

    assert run("-c", SCENARIO).splitlines() == [
        "checks []",
        "locked 429 401",
        "others 302 200",
        "later 302 200",
        "register 201",
        "verify 200",
        "step-up 403 200",
        "rotation True 401",
    ]
