# 📜 ADR-0006: Encrypted storage for two-factor material
**Status**: `Accepted`
**Date**: 2026-12-29
**Triggers**: 1, 2, 3 (`rules/documentation_standard.md §3.1`)

---

## 1. Context

`VerificationService.setup_2fa` handled its two secrets differently, and both wrongly:

- **The TOTP secret was stored in plaintext**, in `otp_secret_key`. Every other sensitive value of the vault goes through Fernet. Anyone able to read the table could generate valid tokens for every enrolled user.
- **The recovery codes were never stored.** The method called `set_sensitive_data("otp_recovery_codes", ...)`, which writes to `<field>_encrypted`. The column was named `otp_recovery_codes`, so the call set an attribute on the instance and `save()` discarded it. Users received eight codes that no row recorded.

Nothing in the app could redeem a recovery code either, so the loss went unnoticed.

## 2. Decision

- Rename the columns to `otp_secret_encrypted` and `otp_recovery_codes_encrypted`, and write both through `set_sensitive_data`. Migration `0010` renames them and encrypts the values already stored. It is reversible.
- `set_sensitive_data` and `get_sensitive_data` raise `ValueError` for a field with no encrypted column.
- Add `VerificationService.consume_recovery_code(user, code)`, which accepts each code once and records the use in `UserSecretAudit`. It has no endpoint: asking for a second factor at login belongs to the host project.

## 3. Consequences

**Easier.** A database leak no longer discloses the second factor. A misspelled field name fails in the first test that reaches it. A host can offer recovery without writing its own storage.

**Harder.** Host code that reads `otp_secret_key` or `otp_recovery_codes` breaks and must call `get_sensitive_data`. Migration `0010` needs `MASTER_KEY` available, and rewrites one row per enrolled user. Losing `MASTER_KEY` now also disables every enrolled authenticator.

Users enrolled before this change hold recovery codes that never worked, and they cannot be restored. They need to enrol again to obtain working ones.

## 4. Deciders

Repository owner, by approving the Sprint #005 plan.

## 5. Considered Options

| Option | Pros | Cons |
| :--- | :--- | :--- |
| **Rename both columns and encrypt through the existing accessor** (chosen) | One naming rule for the whole vault; removes the cause of the loss | Breaking rename; data migration |
| Keep the names and encrypt inside `setup_2fa` | No rename | Leaves the mismatch that caused the loss, ready to happen again |
| Store only hashes of the recovery codes | A leaked `MASTER_KEY` would not reveal them | A second storage scheme beside the vault, for values the same leak makes unnecessary, because the TOTP secret has to be readable |

---
*Immutable once Accepted — a changed decision gets a new ADR that supersedes this one, never an in-place edit (`rules/documentation_standard.md §3`).*
