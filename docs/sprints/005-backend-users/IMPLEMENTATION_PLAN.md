# Implementation Plan: Sprint 005 — backend-users

**Canonical path**: `docs/sprints/005-backend-users/IMPLEMENTATION_PLAN.md`
**Branch**: `ai-sprint/005` · **Base**: `chore/pin-agents-v4.46.0` at `882b896` (PR 19, pendiente de fusionar en `main`)
**Status**: `APPROVED`

---

## Context

La auditoría del 2026-12-29 encontró dos problemas en la plantilla:

1. **Los mínimos de `requirements.txt` admiten versiones con avisos de seguridad.** `pip-audit` sobre los mínimos actuales cuenta 43 identificadores en Pillow 12.3.0, 19 en Django 5.2.16, 5 en DRF 3.17.0 y 3 en cryptography 48.0.1.
2. **Catorce comportamientos defectuosos que los 61 tests existentes no detectan.** Cada uno tiene un test que sale con código 1 en la base (sección Tests).

Al terminar: los mínimos declarados no tienen avisos con parche disponible, los catorce tests pasan y quedan incorporados a `users/tests/`, y `quality_audit.py users` no lista ninguna función en `FAIL` (hoy lista 4).

---

## Design

| ID | Decision | Rejected alternative and why | Check |
| :--- | :--- | :--- | :--- |
| D1 | Subir los mínimos a Django 5.2.20, DRF 3.18.2, cryptography 50.0.0 y Pillow 13.0.0. Se conservan `<7.0` en Django y los mínimos de simplejwt, axes y pyotp. | Exigir Django 6.1: expulsa a los proyectos en LTS. Declarar PyJWT y sqlparse: la app no los importa; una instalación nueva ya resuelve versiones corregidas. | `python -m pytest -q` con los mínimos exactos → exit 0 |
| D2 | Cifrar el secreto TOTP y los códigos de recuperación en `otp_secret_encrypted` y `otp_recovery_codes_encrypted`. La migración `0010` renombra ambas columnas y cifra los secretos TOTP ya guardados. | Escribir en la columna actual sin renombrarla: `set_sensitive_data` compone el nombre con el sufijo `_encrypted`, y esa discrepancia causó el fallo. | `pytest -k "recovery or totp_secret"` → exit 0 |
| D3 | `set_sensitive_data` lanza `ValueError` cuando la columna `<campo>_encrypted` no existe. | Corregir solo la llamada de `setup_2fa`: otro nombre erróneo volvería a perder datos sin error. | `pytest -k unknown_field` → exit 0 |
| D4 | Añadir `VerificationService.consume_recovery_code(user, code)`: valida un código y lo borra al usarlo. Sin endpoint. | No añadirlo: los códigos se guardarían sin que nada pudiera canjearlos. Añadir endpoint: el login pertenece al proyecto anfitrión. | `pytest -k consume_recovery` → exit 0 |
| D5 | Cambiar el email en `PATCH me/` exige step-up; al cambiarlo, `is_verified` pasa a falso y se emite un código para la dirección nueva. | Hacer el email de solo lectura: deja al usuario sin forma de corregirlo. | `pytest -k email_change` → exit 0 |
| D6 | `User.save()` garantiza que una cuenta suspendida tiene `is_active` falso. `User.reinstate()` revierte ambos campos. La migración `0011` aplica la regla a las filas existentes. | Un permiso en `UserViewSet`: solo cubre los endpoints de esta app. Un backend propio: cada anfitrión tendría que configurarlo. Django y simplejwt ya comprueban `is_active`. | `pytest -k suspended` → exit 0 |
| D7 | Los emails se normalizan a minúsculas en registro, verificación y edición. La unicidad se comprueba contra `audit_objects`, que incluye cuentas borradas. | Liberar el email de una cuenta borrada: `restore()` chocaría con la cuenta nueva. | `pytest -k duplicate` → exit 0 |
| D8 | `anonymize()` borra también `last_ip_address`, el archivo del avatar y las direcciones que no use otro usuario. Las IP de `UserSecretAudit` se conservan y el contrato lo declara. | Borrar las IP de auditoría: elimina el rastro de seguridad de escrituras sensibles. | `pytest -k anonymize` → exit 0 |
| D9 | `me/2fa/setup/` y `me/2fa/activate/` entran en el límite `sensitive` (5 por minuto). | Un límite nuevo: añade configuración sin necesidad demostrada. | `pytest -k throttled` → exit 0 |
| D10 | El formateo con `ruff format` va en un commit propio, antes de los cambios de código. | Formatear al final: mezclaría líneas recién escritas con cambios mecánicos. | `ruff format --check .` → exit 0 |

**Cambios incompatibles para quien ya use la app** (versión `3.0.0`): columnas renombradas (D2), `403` al cambiar el email sin step-up (D5) y suspensión efectiva (D6).

**Limitación de D1**: el rango sigue admitiendo Django 6.0.7 a 6.0.10 y 6.1.0 a 6.1.3, que tienen avisos. Un mínimo no puede excluirlas; `requirements.txt` lo indicará en un comentario.

---

## Work

Cada unidad `fix` incluye sus tests en el mismo commit.

| # | File | Operation | Risk | Assignee (proposed) |
| :--- | :--- | :--- | :--- | :--- |
| W1 | `requirements.txt` | modify: mínimos de D1 | medium | `implementer_agent` |
| W2 | `requirements-dev.txt` | modify: `ruff>=0.17.8`, que fija el formato de W4 | low | `implementer_agent` |
| W3 | `ruff.toml` | modify: borrar la excepción de `backend/config/settings/*.py` | low | `implementer_agent` |
| W4 | `users/` y `tests_harness/` | modify: `ruff format`, commit mecánico de 20 archivos | low | `implementer_agent` |
| W5 | `users/models/secrets.py` | modify: D2 y D3; acompañan migración `0010`, `users/services.py`, `users/managers.py`, `users/admin.py` y `users/tests/test_two_factor.py` | high | `implementer_agent` |
| W6 | `users/services.py` | modify: D4 y comparación en bytes; tests en `users/tests/test_two_factor.py` | medium | `implementer_agent` |
| W7 | `users/models/user.py` | modify: D6; acompañan migración `0011` y `users/tests/test_suspension.py` | high | `implementer_agent` |
| W8 | `users/managers.py` | modify: D8 y reducir el anidamiento de `anonymize`; tests en `users/tests/test_anonymize.py` | high | `implementer_agent` |
| W9 | `users/serializers/registration.py` | modify: D7 en registro; tests en `users/tests/test_email_identity.py` | medium | `implementer_agent` |
| W10 | `users/serializers/user.py` | modify: D7 en `PATCH me/`; tests en `users/tests/test_email_identity.py` | medium | `implementer_agent` |
| W11 | `users/serializers/secrets.py` | modify: DNI repetido responde 400 y reducir el anidamiento de `update`; tests en `users/tests/test_secrets.py` | medium | `implementer_agent` |
| W12 | `users/views.py` | modify: 400 ante `code`, `email` o `confirmation` con tipo inválido, y D7 en `verify`; tests en `users/tests/test_input_validation.py` | medium | `implementer_agent` |
| W13 | `users/views.py` | modify: D5; tests en `users/tests/test_email_identity.py` | high | `implementer_agent` |
| W14 | `users/views.py` | modify: D9; tests en `users/tests/test_two_factor.py` | low | `implementer_agent` |
| W15 | `users/signals.py` | modify: reducir el anidamiento a 3 niveles | low | `implementer_agent` |
| W16 | `users/tests/test_api.py` | modify: cubrir `GET me/` y `PATCH me/profile/` | low | `implementer_agent` |
| W17 | `pyproject.toml` | modify: borrar `[tool.mypy]` y `[tool.django-stubs]`; mypy no está en las dependencias | low | `implementer_agent` |
| W18 | `users/urls.py` | modify: traducir al inglés el comentario en español | low | `implementer_agent` |
| W19 | `docs/decisions/ADR-0006-encrypted-two-factor-material.md` | create: D2, D3 y D4 | low | `doc_orchestrator` |
| W20 | `docs/decisions/ADR-0007-suspension-through-is-active.md` | create: D6 | low | `doc_orchestrator` |
| W21 | `docs/contracts/USERS_CONTRACT.md` | modify: D4 a D9, y declarar que exigir el 2FA en el login corresponde al anfitrión | medium | `doc_orchestrator` |
| W22 | `.github/workflows/ci.yml` | modify: `sprint-id` de `"4"` a `"5"` | low | `implementer_agent` |

Impacto medido con `graph_query.py impact`: `users/models/user.py` afecta a 5 archivos, `users/models/secrets.py` a 4, `users/services.py` a 3, los serializadores solo a `users/views.py`, y `users/managers.py` solo a `0001_initial.py`. `requirements.txt` no está en el grafo. El grafo no registra que `users/services.py` y `users/managers.py` usan las columnas de `UserSecret`; se localizaron con `grep` y figuran en W5.

### Replanificación 1 (2026-12-29)

QA rechazó la ronda 1 y `check_remediation_chain.py` encontró dos cadenas (parada A-1). El propietario aprobó en el chat estas unidades y continuar a pesar del aviso, que seguirá apareciendo en este rango.

| # | File | Operation | Risk | Assignee (proposed) |
| :--- | :--- | :--- | :--- | :--- |
| W23 | `users/migrations/0012_lowercase_stored_emails.py` | create: pasar a minúsculas los emails guardados; detenerse sin cambios si dos cuentas chocan (Q1-1, Q1-2) | high | `implementer_agent` |
| W24 | `users/services.py` | modify: aceptar solo dígitos ASCII y recordar el código usado durante toda su validez (Q1-3) | medium | `implementer_agent` |
| W25 | `users/managers.py` | modify: `anonymize` puede repetirse sobre filas ya anonimizadas (Q1-4) | medium | `implementer_agent` |
| W26 | `users/serializers/secrets.py` | modify: guardar solo las columnas escritas; igual en `setup_2fa` (Q1-5) | medium | `implementer_agent` |
| W27 | `users/admin.py` | modify: rechazar identidades de cuentas borradas y pedir el email al crear (Q1-6) | medium | `implementer_agent` |
| W28 | `docs/contracts/USERS_CONTRACT.md` | modify: ajustar el contrato y los textos desfasados (Q1-7, Q1-8) | low | `doc_orchestrator` |

---

## Dependencies

None. Solo cambian versiones mínimas de paquetes ya declarados.

---

## Mechanisms

| Mechanism | Deterministic or agent judgment | Invoker (`RA-16`) |
| :--- | :--- | :--- |
| None: el sprint no añade scripts, hooks ni gates recurrentes | n/a | n/a |

---

## Cost

| Field | Value | Reproduce |
| :--- | :--- | :--- |
| Delegation | `native` | `docs/active_state.json` `delegation_mode` |
| Work units | 28 | Filas de la tabla Work |
| Subagents dispatched | 2 previstos: QA y Tester en contexto nuevo | Fase 7 |
| Prior session ratio | 2.1x | `python3 .agents/scripts/session_cost.py --from-anchor` |

---

## Tests

Sonda desechable fuera del repositorio, ejecutada sobre `882b896` con `venv/bin/python -m pytest -k <id>`. Cada unidad traslada su caso a `users/tests/`.

| Check | Fails against the current tree? | Observed at base |
| :--- | :--- | :--- |
| Los códigos de recuperación llegan a la base de datos (W5) | **Yes** | `pytest -k t01` → exit 1, la columna es `None` |
| El secreto TOTP no se guarda en texto plano (W5) | **Yes** | `pytest -k t02` → exit 1 |
| Cambiar el email sin step-up responde 403 (W13) | **Yes** | `pytest -k t03` → exit 1, responde 200 |
| Una cuenta suspendida no puede autenticarse (W7) | **Yes** | `pytest -k t04` → exit 1, devuelve el usuario |
| Activar 2FA alcanza el límite de peticiones (W14) | **Yes** | `pytest -k t05` → exit 1, ningún 429 en 10 intentos |
| Verificar con el email en mayúsculas funciona (W12) | **Yes** | `pytest -k t06` → exit 1, responde 404 |
| Registrar un email repetido con otras mayúsculas responde 400 (W9) | **Yes** | `pytest -k t07` → exit 1, responde 500 |
| Registrar el email de una cuenta borrada responde 400 (W9) | **Yes** | `pytest -k t08` → exit 1, responde 500 |
| Un código con tipo inválido responde 400 (W12) | **Yes** | `pytest -k t09` → exit 1, responde 500 |
| Una confirmación con tipo inválido responde 400 o 403 (W12) | **Yes** | `pytest -k t10` → exit 1, responde 500 |
| Un DNI repetido responde 400 (W11) | **Yes** | `pytest -k t11` → exit 1, responde 500 |
| Anonimizar borra la última IP (W8) | **Yes** | `pytest -k t12` → exit 1 |
| Anonimizar borra la dirección postal (W8) | **Yes** | `pytest -k t13` → exit 1 |
| Anonimizar borra el archivo del avatar (W8) | **Yes** | `pytest -k t14` → exit 1 |
| La suite existente sigue pasando | **No** | `venv/bin/python -m pytest -q` → exit 0, 61 tests |

---

## Verification

| Command | Expected | Dry run | Positive control |
| :--- | :--- | :--- | :--- |
| `python -m pytest -q` con los mínimos exactos de D1 | exit 0 | exit 0, 61 tests | La sonda de la sección Tests sale con 1 en la base |
| `python -m pytest -q` con las últimas versiones (Django 6.1.4) | exit 0 | exit 0, 61 tests | La misma sonda |
| `pip-audit` sobre los mínimos de D1 | Solo `CVE-2026-137940` de Pillow, sin parche publicado | exit 1, 1 aviso | Sobre los mínimos actuales lista 43 identificadores solo en Pillow |
| `ruff check .` | exit 0 | exit 0 | `ruff check --stdin-filename users/x.py -` con un import sin usar → exit 1 |
| `ruff format --check .` con ruff 0.17.8 | exit 0 | exit 1, 20 archivos | La propia ejecución en la base |
| `python3 .agents/scripts/quality_audit.py --report users` | 0 filas `FAIL` | 4 filas `FAIL` | La propia ejecución en la base |
| `python -m django makemigrations --check --dry-run` | exit 0 | exit 0 | run at close: la migración `0010` no existe todavía |
| Migrar `0009` → `0011` → `0009` con un secreto TOTP guardado | El secreto se lee igual tras cada paso | run at close: las migraciones no existen todavía | Omitir el cifrado en `0010` hace fallar la lectura |

---

## Documentary impact (T5)

| Artefacto | Qué cambia |
| :--- | :--- |
| `docs/contracts/USERS_CONTRACT.md` | Nuevos 400, 403 y 429; efecto de la suspensión; alcance de la anonimización; 2FA en login a cargo del anfitrión |
| `docs/decisions/ADR-0006-encrypted-two-factor-material.md` | Nuevo |
| `docs/decisions/ADR-0007-suspension-through-is-active.md` | Nuevo |
| `docs/architecture/USERS_BLUEPRINT.md` | Al cierre: columnas renombradas e invariante de suspensión |
| `docs/walkthroughs/USERS_WALKTHROUGH.md` | Al cierre: logros del sprint y deuda resuelta |
| `docs/roadmaps/GLOBAL_ROADMAP.md` | Al cierre: P2-7 y P2-8 completados, P1-11 descartado |
| `CHANGELOG.md` | Al cierre: entrada en `[Unreleased]` con los cambios incompatibles |

---

## Out of scope

| Exclusion | Why, and where it goes instead |
| :--- | :--- |
| Rotación de claves (P1-11) | Descartada por el usuario: es una plantilla. Se registra como descartada en `GLOBAL_ROADMAP.md`. |
| Reenvío del código de verificación (P1-9) | Función nueva. Sigue en `GLOBAL_ROADMAP.md`. |
| ADR retroactivos (P1-8) | No corrigen ningún fallo. Siguen en `GLOBAL_ROADMAP.md`. |
| `ruff format --check` en CI | El workflow pertenece a `Django-Pro-Template`. Se anota en `GLOBAL_ROADMAP.md`. |
| El 404 de `verify/` revela qué emails existen | Comportamiento documentado en el contrato. Se anota en `GLOBAL_ROADMAP.md`. |
| Desactivar el 2FA mediante la API | Función nueva. Se anota en `GLOBAL_ROADMAP.md`. |

---

## Abort criterion

1. La migración `0010` no recupera un secreto TOTP existente tras avanzar y retroceder: se revierte W5 y se replantea D2.
2. La suite falla con los mínimos de D1 o con Django 6.1.4 por una causa que exija cambiar la API pública: se revierte la unidad causante.
3. Un mismo bloque recibe más de 3 rechazos consecutivos en la Fase 7: se detiene y se replantea con el usuario.

---

## Approval — `triple_lock` lock 1

| Field | Value |
| :--- | :--- |
| **Approved by** | Repository owner, in chat ("Apruebo el plan") |
| **Date** | 2026-12-29 |
| **Plan commit at approval** | `146b592` |
| **Remaining locks** | Active Sprint · QA + Tester verdicts · Human OK at close |

*Phase 5 is a single attended human authorization. It MUST NOT be wrapped inside an
unattended `/loop` (`workflows/pipeline_workflow.md`, `rules/loop_governance.md`).
Any `/loop` this sprint does run — Phases 6-8 only — is governed by
`scripts/loop_guard.py start`, which fails closed.*
