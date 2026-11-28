# Part of: ProgTrack 0.3.0
# Required ProgTrack version: 0.3.0 or newer.
"""Validated, password-safe bundles for explicit Local-to-Shared account transfer."""

from __future__ import annotations

import secrets
from copy import deepcopy
from dataclasses import dataclass
from typing import Any

from .errors import ValidationError


PASSWORD_SCHEME = "pbkdf2_sha256_260000"
ACCOUNT_FIELDS = frozenset({
    "username", "display_name", "role", "jobs", "permissions", "active", "disabled",
    "archived", "blocked", "unit_id", "unit", "last_login", "must_change_password",
    "pronouns", "email", "phone", "mobile", "profession", "created_at",
    "password_hash", "salt", "password_hash_scheme",
})
PROFILE_FIELDS = frozenset({
    "display_name", "pronouns", "email", "phone", "mobile", "profession", "unit",
    "unit_id", "last_login", "created_at",
})
STATUS_FIELDS = frozenset({"active", "disabled", "archived", "blocked"})
ACCOUNT_ROLES = frozenset({"lord", "master", "user"})


@dataclass(frozen=True)
class AccountTransferBundle:
    accounts: tuple[dict[str, Any], ...]
    password_reset_required: tuple[str, ...]


@dataclass(frozen=True)
class AccountTransferPreview:
    usernames: tuple[str, ...]
    password_reset_required: tuple[str, ...]
    errors: tuple[str, ...] = ()

    @property
    def valid(self) -> bool:
        return not self.errors


def _active(account: dict[str, Any]) -> bool:
    return account.get("active", True) is not False and not any(
        account.get(key) for key in STATUS_FIELDS - {"active"}
    )


def _verifier_is_current(account: dict[str, Any]) -> bool:
    scheme = account.get("password_hash_scheme")
    if scheme not in (None, PASSWORD_SCHEME):
        return False
    try:
        digest = bytes.fromhex(account["password_hash"])
        salt = bytes.fromhex(account["salt"])
    except (KeyError, TypeError, ValueError):
        return False
    return len(digest) == 32 and len(salt) == 16


def build_account_transfer_bundle(
    accounts: list[dict[str, Any]], selected_usernames: set[str], *, local_lord_username: str,
) -> AccountTransferBundle:
    """Copy only approved account fields and make incompatible non-Lord verifiers reset-only."""
    from Plugins.Master_Track.auth import hash_password

    selected_keys = {str(name).strip().casefold() for name in selected_usernames if str(name).strip()}
    lord_key = str(local_lord_username or "").strip().casefold()
    if not lord_key or lord_key not in selected_keys:
        raise ValidationError("The active local Lord must be included in the first Shared account transfer.")

    by_username: dict[str, dict[str, Any]] = {}
    for row in accounts:
        if not isinstance(row, dict):
            raise ValidationError("The local account catalogue contains an invalid record.")
        username = row.get("username")
        if not isinstance(username, str) or not username.strip() or username != username.strip():
            raise ValidationError("The local account catalogue contains an invalid username.")
        key = username.casefold()
        if key in by_username:
            raise ValidationError("The local account catalogue contains duplicate usernames.")
        by_username[key] = row
    if not selected_keys <= set(by_username):
        raise ValidationError("The local account catalogue changed; reopen account transfer and try again.")

    lord = by_username[lord_key]
    if lord.get("role") != "lord" or not _active(lord):
        raise ValidationError("The active local Lord account is required for the first Shared account transfer.")
    ordered = [lord, *sorted(
        (by_username[key] for key in selected_keys if key != lord_key),
        key=lambda row: str(row["username"]).casefold(),
    )]
    prepared: list[dict[str, Any]] = []
    resets: list[str] = []
    for source in ordered:
        unknown = set(source) - ACCOUNT_FIELDS
        if unknown:
            raise ValidationError(
                "An account contains fields that this transfer does not recognize: "
                + ", ".join(sorted(str(item) for item in unknown))
            )
        account = deepcopy(source)
        username = account["username"]
        role = account.get("role")
        if role not in ACCOUNT_ROLES:
            raise ValidationError(f"Account {username} has an unsupported primary role.")
        if not _verifier_is_current(account):
            if username.casefold() == lord_key:
                raise ValidationError(
                    "The active local Lord's password verifier cannot be transferred safely. "
                    "Change the local Lord password and retry before transferring accounts."
                )
            password_hash, salt = hash_password(secrets.token_urlsafe(48))
            account["password_hash"] = password_hash
            account["salt"] = salt
            account["must_change_password"] = True
            resets.append(username)
        account["password_hash_scheme"] = PASSWORD_SCHEME
        account.setdefault("jobs", [])
        account.setdefault("permissions", {"granted": [], "revoked": []})
        account.setdefault("must_change_password", role != "lord")
        for field in PROFILE_FIELDS:
            if field in account and account[field] is not None and not isinstance(account[field], str):
                raise ValidationError(f"Account {username} has an invalid {field} value.")
        if not isinstance(account["jobs"], list) or any(not isinstance(job, str) for job in account["jobs"]):
            raise ValidationError(f"Account {username} has invalid job assignments.")
        if not isinstance(account["permissions"], dict) or set(account["permissions"]) != {"granted", "revoked"}:
            raise ValidationError(f"Account {username} has invalid direct permissions.")
        for state in ("granted", "revoked"):
            values = account["permissions"][state]
            if not isinstance(values, list) or any(not isinstance(value, str) for value in values):
                raise ValidationError(f"Account {username} has invalid direct permissions.")
        if not isinstance(account["must_change_password"], bool):
            raise ValidationError(f"Account {username} has invalid password-reset state.")
        for field in STATUS_FIELDS & account.keys():
            if not isinstance(account[field], bool):
                raise ValidationError(f"Account {username} has invalid status data.")
        prepared.append(account)
    return AccountTransferBundle(tuple(prepared), tuple(resets))


def validate_prepared_account_transfer(accounts: Any) -> tuple[str, ...]:
    """Validate the complete public-to-service transfer payload before server writes."""
    from Plugins.Master_Track.permissions import ALL_PERMISSIONS

    errors: list[str] = []
    if not isinstance(accounts, (list, tuple)) or not accounts:
        return ("The account-transfer bundle is empty or invalid.",)
    names: set[str] = set()
    for index, account in enumerate(accounts):
        if not isinstance(account, dict):
            errors.append("The account-transfer bundle contains an invalid account record.")
            continue
        username = account.get("username")
        if not isinstance(username, str) or not username.strip() or username != username.strip():
            errors.append("The account-transfer bundle contains an invalid username.")
            username = f"account #{index + 1}"
        key = username.casefold()
        if key in names:
            errors.append(f"Account {username}: duplicate username.")
        names.add(key)
        if set(account) - ACCOUNT_FIELDS:
            errors.append(f"Account {username}: contains unsupported fields.")
        if account.get("role") not in ACCOUNT_ROLES:
            errors.append(f"Account {username}: unsupported primary role.")
        if account.get("password_hash_scheme") != PASSWORD_SCHEME:
            errors.append(f"Account {username}: unsupported password-verifier scheme.")
        try:
            digest = bytes.fromhex(account.get("password_hash", ""))
            salt = bytes.fromhex(account.get("salt", ""))
        except (TypeError, ValueError):
            digest = salt = b""
        if len(digest) != 32 or len(salt) != 16:
            errors.append(f"Account {username}: password verifier is malformed.")
        for field in PROFILE_FIELDS:
            if field in account and account[field] is not None and not isinstance(account[field], str):
                errors.append(f"Account {username}: invalid {field} value.")
        if not isinstance(account.get("unit_id", ""), str):
            errors.append(f"Account {username}: invalid Unit ID.")
        for field in STATUS_FIELDS & account.keys():
            if not isinstance(account[field], bool):
                errors.append(f"Account {username}: invalid status value.")
        if not isinstance(account.get("must_change_password"), bool):
            errors.append(f"Account {username}: invalid password-reset state.")
        jobs = account.get("jobs")
        if not isinstance(jobs, list) or any(not isinstance(job, str) or not job for job in jobs):
            errors.append(f"Account {username}: invalid job assignments.")
        elif len(jobs) != len(set(jobs)):
            errors.append(f"Account {username}: duplicate job assignments.")
        permissions = account.get("permissions")
        if not isinstance(permissions, dict) or set(permissions) != {"granted", "revoked"}:
            errors.append(f"Account {username}: invalid direct permissions.")
        else:
            granted, revoked = permissions["granted"], permissions["revoked"]
            if (
                not isinstance(granted, list) or not isinstance(revoked, list)
                or any(not isinstance(value, str) for value in [*granted, *revoked])
            ):
                errors.append(f"Account {username}: invalid direct permissions.")
            elif set(granted) & set(revoked) or (set(granted) | set(revoked)) - set(ALL_PERMISSIONS):
                errors.append(f"Account {username}: direct permissions are invalid for this application version.")
    first = accounts[0] if isinstance(accounts[0], dict) else {}
    if (
        first.get("role") != "lord"
        or first.get("active", True) is False
        or any(first.get(flag) for flag in STATUS_FIELDS - {"active"})
    ):
        errors.append("The active local Lord must be the first account in the transfer bundle.")
    return tuple(dict.fromkeys(errors))


def validate_account_transfer_mappings(
    accounts: tuple[dict[str, Any], ...], *, organization_units: Any, job_bundles: Any,
) -> tuple[str, ...]:
    """Require exact destination unit/job identities; never create or broaden policy."""
    from Plugins.Master_Track.permissions import ALL_PERMISSIONS, DEFAULT_JOB_BUNDLES
    from ..authorization import normalize_unit_id

    errors: list[str] = []
    units_payload = organization_units if isinstance(organization_units, dict) else {}
    units = units_payload.get("units", [])
    if not isinstance(units, list):
        units = []
    units_by_id = {
        str(item.get("unit_id") or "").casefold(): item
        for item in units if isinstance(item, dict) and str(item.get("unit_id") or "").strip()
    }
    custom_jobs = job_bundles if isinstance(job_bundles, dict) else {}
    available_jobs = set(DEFAULT_JOB_BUNDLES) | set(custom_jobs)
    for account in accounts:
        username = account["username"]
        unit_id = str(account.get("unit_id") or "").strip()
        if unit_id:
            try:
                canonical_unit_id = normalize_unit_id(unit_id)
            except (TypeError, ValueError, ValidationError):
                errors.append(f"Account {username}: organizational Unit ID is invalid.")
                canonical_unit_id = ""
            unit = units_by_id.get(canonical_unit_id)
            if unit is None or not unit.get("active", True) or unit.get("archived", False):
                errors.append(f"Account {username}: destination Unit {unit_id!r} is missing or inactive.")
            else:
                account["unit_id"] = canonical_unit_id
                account["unit"] = str(unit.get("display_name") or "")
        elif account.get("unit") or account.get("role") == "user":
            errors.append(f"Account {username}: its Unit assignment has no exact destination Unit ID.")
        jobs = account.get("jobs", [])
        if len(jobs) != len(set(jobs)):
            errors.append(f"Account {username}: duplicate job assignments need review.")
        missing_jobs = sorted(set(jobs) - available_jobs)
        if missing_jobs:
            errors.append(f"Account {username}: destination job definition is missing: {', '.join(missing_jobs)}.")
        permissions = account.get("permissions", {})
        granted = set(permissions.get("granted", []))
        revoked = set(permissions.get("revoked", []))
        if granted & revoked or (granted | revoked) - set(ALL_PERMISSIONS):
            errors.append(f"Account {username}: direct permissions are invalid for this application version.")
    return tuple(errors)
