# Part of: ProgTrack 0.3.0
# Required ProgTrack version: 0.3.0 or newer.
"""Versioned backend-neutral ProgTrack interchange packages."""

from __future__ import annotations

import hashlib
import copy
import json
import os
import shutil
import tempfile
import uuid
import zipfile
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

from .errors import ConflictError, PermissionDeniedError, ValidationError
from .json_codec import dumps, loads
from .managed_files import ManagedFileService, safe_relative_path, sha256_file, storage_entries
from .repositories import _execute, _fetchall, _fetchone, _json_placeholder, _placeholder, now_text
from .schema import SCHEMA_LOCK


INTERCHANGE_SCHEMA = "progtrack-interchange/1"


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _safe_member(name: str) -> PurePosixPath:
    return safe_relative_path(name)


def _canonicalize_animal_payload(payload: Any) -> Any:
    """Validate and copy an export payload with canonical event keys.

    Interchange is a persistence boundary, not a legacy converter. Old event
    keys must be migrated before export and are rejected here with an
    actionable error.
    """
    if not isinstance(payload, dict):
        return payload
    result = copy.deepcopy(payload)
    events = result.get("events")
    if not isinstance(events, list):
        return result
    canonical_events: list[Any] = []
    for item in events:
        if not isinstance(item, dict):
            canonical_events.append(item)
            continue
        event = dict(item)
        legacy_keys = sorted(key for key in ("typ", "type") if key in event)
        if legacy_keys:
            raise ValidationError(
                "Animal event uses obsolete field(s) "
                + ", ".join(legacy_keys)
                + "; migrate the payload to event_type before export."
            )
        event_type = str(event.get("event_type") or "").strip()
        if not event_type:
            raise ValidationError("Animal event is missing canonical event_type.")
        event["event_type"] = event_type
        canonical_events.append(event)
    result["events"] = canonical_events
    return result


@dataclass
class ImportPreview:
    package_id: str
    schema: str
    counts: dict[str, int]
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def valid(self) -> bool:
        return not self.errors


class InterchangeService:
    def __init__(self, backend: Any, managed_files: ManagedFileService):
        self.backend = backend
        self.managed_files = managed_files

    def _is_shared(self):
        return getattr(getattr(self.backend, "adapter", None), "dialect", None) == "postgresql"

    @contextmanager
    def _maintenance(self, *, write=False, snapshot=False, admin_operation=None):
        options = {"snapshot": True} if snapshot else {}
        with self.backend.adapter.transaction(write=write, **options) as connection:
            if not self._is_shared():
                yield connection
                return
            if admin_operation is not None:
                admin_operation.require_transfer(self.backend)
                issuer = admin_operation.issuer
                proof = _fetchone(connection, """
                    SELECT session_user,current_user,current_database(),
                           (SELECT oid FROM pg_database WHERE datname=current_database()) AS database_oid
                """)
                expected_oid = admin_operation.row[0] if admin_operation.row is not None else None
                if (proof is None
                        or proof["session_user"] != issuer.settings.user
                        or proof["current_user"] != issuer.settings.user
                        or proof["current_database"] != admin_operation.database
                        or expected_oid is None or proof["database_oid"] != expected_oid):
                    raise PermissionDeniedError(
                        "Authorized interchange writes must use the configured runtime identity on the same target database."
                    )
            else:
                proof = _fetchone(connection, """
                    SELECT pg_has_role(current_user, datdba, 'USAGE') AS authorized
                    FROM pg_database WHERE datname=current_database()
                """)
                if proof is None or not proof["authorized"]:
                    raise PermissionDeniedError("Shared interchange requires the PostgreSQL database owner role.")
            if write:
                lock = _fetchone(connection, "SELECT pg_try_advisory_xact_lock(%s,%s) AS acquired", SCHEMA_LOCK)
                if not lock["acquired"]:
                    raise ConflictError("Another operation already holds the maintenance lock.")
            with self.backend._allow_authorized_records(), self.backend._allow_account_maintenance():
                yield connection

    def _load_core(self):
        if self._is_shared():
            return self.backend.animals.load_snapshot()
        return self.backend.load_core_data()

    def _save_core(self, snapshot):
        if self._is_shared():
            return self.backend.animals.replace_snapshot(snapshot)
        return self.backend.save_core_data(snapshot)

    def export_package(
        self,
        target: str | Path,
        *,
        package_id: str | None = None,
        created_at: str | None = None,
        include_user_accounts: bool = False,
    ) -> Path:
        with self._maintenance(snapshot=self._is_shared()):
            snapshot = self._load_core()
            domain_rows = self.backend.records.list_all() if hasattr(self.backend.records, "list_all") else {}
            if not include_user_accounts:
                security = domain_rows.get("security")
                if isinstance(security, dict):
                    security.pop("users", None)
                    if not security:
                        domain_rows.pop("security", None)
            documents = self.managed_files.export_records()
        return self._export_package(target, package_id, created_at, snapshot, domain_rows, documents)

    def _export_package(self, target, package_id, created_at, snapshot, domain_rows, documents):
        target_path = Path(target)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        package_id = package_id or str(uuid.uuid4())
        timestamp = created_at or datetime.now(timezone.utc).isoformat()
        animals_lines = []
        for archived, section in (
            (False, snapshot.get("animals", {})),
            (True, snapshot.get("archived_animals", {})),
        ):
            for ipid, payload in sorted(section.items()):
                animals_lines.append(dumps({
                    "type": "animal",
                    "ipid": ipid,
                    "archived": archived,
                    "payload": _canonicalize_animal_payload(payload),
                }))
        records_lines = [
            dumps({
                "type": "domain_record",
                "namespace": namespace,
                "record_id": record_id,
                "payload": payload,
            })
            for namespace, records in sorted(domain_rows.items())
            for record_id, payload in sorted(records.items())
        ]
        settings_lines = [
            dumps({"type": "settings", "payload": snapshot.get("settings", {})})
        ]
        record_files = {
            "records/animals.jsonl": ("\n".join(animals_lines) + "\n").encode("utf-8"),
            "records/domain.jsonl": ("\n".join(records_lines) + ("\n" if records_lines else "")).encode("utf-8"),
            "records/settings.jsonl": ("\n".join(settings_lines) + "\n").encode("utf-8"),
        }
        payload_entries: list[tuple[str, dict[str, Any]]] = []
        for record in documents:
            package_name = (
                "payload/config-assets/" if record["category"] == "config-asset"
                else "payload/documents/"
            ) + f"{record['document_id']}/{record['original_name']}"
            member = _safe_member(package_name)
            if len(member.parts) != 4 or member.as_posix() != package_name:
                raise ValidationError("Managed document metadata contains an unsafe interchange filename.")
            payload_entries.append((package_name, record))

        manifest = {
            "schema": INTERCHANGE_SCHEMA,
            "package_id": package_id,
            "created_at": timestamp,
            "source_profile": self.backend.paths.profile.value,
            "counts": {
                "animals": len(animals_lines),
                "domain_records": len(records_lines),
                "managed_files": len(payload_entries),
            },
            "records": {
                name: {"sha256": _sha256_bytes(content), "bytes": len(content)}
                for name, content in record_files.items()
            },
            "managed_files": [
                {
                    **{
                        key: str(record[key]) if key == "created_at" else record[key]
                        for key in (
                            "document_id", "owner_type", "owner_id", "category",
                            "original_name", "media_type", "byte_size", "sha256",
                            "created_at", "created_by",
                        )
                    },
                    "package_path": name,
                }
                for name, record in payload_entries
            ],
        }
        descriptor, temporary = tempfile.mkstemp(prefix=".progtrack-export-", dir=target_path.parent)
        os.close(descriptor)
        temp_target = Path(temporary)
        try:
            self._write_package(temp_target, created_at, manifest, record_files, payload_entries)
            os.replace(temp_target, target_path)
        finally:
            temp_target.unlink(missing_ok=True)
        return target_path

    def _write_package(self, target, created_at, manifest, record_files, payload_entries):
        with (tempfile.TemporaryDirectory(prefix="progtrack-export-") as staging,
              zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive):
            def write_bytes(name: str, content: bytes | str) -> None:
                if created_at:
                    info = zipfile.ZipInfo(name, date_time=(2026, 7, 30, 0, 0, 0))
                    info.compress_type = zipfile.ZIP_DEFLATED
                    info.external_attr = 0o600 << 16
                    archive.writestr(info, content)
                else:
                    archive.writestr(name, content)

            write_bytes(
                "manifest.json",
                json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2),
            )
            for name, content in record_files.items():
                write_bytes(name, content)
            for index, (name, record) in enumerate(payload_entries):
                staged = Path(staging) / str(index)
                self.managed_files.copy_verified_payload(record, staged)
                archive.write(staged, name)

    def preview(self, package: str | Path) -> ImportPreview:
        path = Path(package)
        errors: list[str] = []
        warnings: list[str] = []
        counts = {"animals": 0, "domain_records": 0, "managed_files": 0}
        package_id = ""
        schema = ""
        try:
            with zipfile.ZipFile(path) as archive:
                names = archive.namelist()
                if len(names) != len(set(names)):
                    raise ValidationError("Interchange contains duplicate archive members.")
                for name in names:
                    _safe_member(name.rstrip("/"))
                manifest = json.loads(archive.read("manifest.json"))
                schema = str(manifest.get("schema") or "")
                package_id = str(manifest.get("package_id") or "")
                if schema != INTERCHANGE_SCHEMA:
                    errors.append(f"Unsupported interchange schema: {schema}")
                if not package_id:
                    errors.append("Interchange package ID is missing.")
                for record_name, expected in manifest.get("records", {}).items():
                    data = archive.read(record_name)
                    if _sha256_bytes(data) != expected.get("sha256"):
                        errors.append(f"Checksum mismatch: {record_name}")
                self._domain_record_keys(archive)
                managed_ids = set()
                managed_paths = set()
                for entry in manifest.get("managed_files", []):
                    document_id = str(uuid.UUID(entry["document_id"]))
                    package_path = entry["package_path"]
                    if document_id in managed_ids or package_path in managed_paths:
                        raise ValidationError("Interchange contains duplicate managed document identity.")
                    managed_ids.add(document_id)
                    managed_paths.add(package_path)
                    payload = archive.read(package_path)
                    if len(payload) != int(entry["byte_size"]):
                        errors.append(f"Size mismatch: {entry['package_path']}")
                    if _sha256_bytes(payload) != entry["sha256"]:
                        errors.append(f"Checksum mismatch: {entry['package_path']}")
                expected = {"manifest.json", *manifest.get("records", {}).keys()}
                expected.update(
                    str(entry.get("package_path") or "")
                    for entry in manifest.get("managed_files", [])
                )
                unexpected = [
                    name for name in names
                    if not name.endswith("/") and name not in expected
                ]
                if unexpected:
                    errors.append(
                        "Unexpected interchange members: " + ", ".join(sorted(unexpected))
                    )
                counts.update({
                    key: int(value)
                    for key, value in manifest.get("counts", {}).items()
                    if key in counts
                })
        except (OSError, zipfile.BadZipFile, KeyError, ValueError, TypeError, ValidationError) as exc:
            errors.append(str(exc))
        return ImportPreview(package_id, schema, counts, errors, warnings)

    def import_package(self, package: str | Path, *, require_empty: bool = True, admin_operation=None) -> ImportPreview:
        if self._is_shared():
            from .postgresql_admin import _AdminOperation

            if not require_empty:
                raise PermissionDeniedError("Shared interchange can only initialize an empty target.")
            if not isinstance(admin_operation, _AdminOperation):
                raise PermissionDeniedError("Fresh PostgreSQL transfer authorization is required.")
            admin_operation.require_transfer(self.backend)

        @contextmanager
        def request():
            if admin_operation is not None:
                admin_operation.require_transfer(self.backend)
            with self._maintenance(write=True, admin_operation=admin_operation) as connection:
                yield connection, admin_operation.initiator if admin_operation else "interchange"
                if admin_operation is not None:
                    admin_operation.require_transfer(self.backend)

        with tempfile.TemporaryDirectory(prefix="progtrack-import-") as directory:
            folder = Path(directory)
            staged = folder / "package"
            shutil.copyfile(package, staged)
            preview = self.preview(staged)
            if not preview.valid:
                return preview
            with zipfile.ZipFile(staged) as archive:
                domain_record_keys = self._domain_record_keys(archive)
                manifest = json.loads(archive.read("manifest.json"))
            if self._is_shared() and ("security", "users") in domain_record_keys:
                raise ValidationError(
                    "Shared application-data transfer cannot contain Master Track accounts; "
                    "transfer accounts through the separate account-transfer operation."
                )
            package_hash = sha256_file(staged)
            receipt = f"interchange-package:{preview.package_id}"
            with request() as (connection, _actor):
                if self._check_import_target(
                    connection, receipt, package_hash, require_empty,
                    domain_record_keys=domain_record_keys,
                    managed_file_count=len(manifest.get("managed_files", [])),
                ):
                    return preview
            with zipfile.ZipFile(staged) as archive:
                prepared = []
                for index, entry in enumerate(manifest.get("managed_files", [])):
                    payload = folder / str(index)
                    with archive.open(entry["package_path"]) as reader, payload.open("xb") as writer:
                        shutil.copyfileobj(reader, writer)
                    operation_id = uuid.uuid5(uuid.NAMESPACE_URL,
                                              f"progtrack/import/{preview.package_id}/{entry['document_id']}")
                    intent = self.managed_files.import_intent(payload, entry, operation_id=operation_id, request=request)
                    attempt = self.managed_files.operations.publish(intent, payload, request)
                    prepared.append((intent, attempt))
                operations = self.managed_files.operations
                with request() as (connection, actor):
                    if self._check_import_target(
                        connection, receipt, package_hash, require_empty,
                        domain_record_keys=domain_record_keys,
                        managed_file_count=len(manifest.get("managed_files", [])),
                        prepared_import=[(intent, attempt) for intent, attempt in prepared],
                        actor=actor,
                    ):
                        results = [None] * len(prepared)
                    else:
                        with self.backend._allow_core_configuration_writes():
                            self._import_records(archive)
                        results = [operations.complete(connection, actor, intent, attempt) for intent, attempt in prepared]
                        mark = _placeholder(self.backend.adapter)
                        _execute(connection, f"INSERT INTO installation(key,value_json,updated_at) "
                                 f"VALUES({mark},{_json_placeholder(self.backend.adapter)},{mark})",
                                 (receipt, dumps(package_hash), now_text()))
                for (intent, attempt), result in zip(prepared, results, strict=True):
                    operations.discard_redundant_attempt(intent, attempt, request, result=result)
            return preview

    @staticmethod
    def _domain_record_keys(archive):
        keys = set()
        for line in archive.read("records/domain.jsonl").decode("utf-8").splitlines():
            if not line.strip():
                continue
            record = json.loads(line)
            if (not isinstance(record, dict) or record.get("type") != "domain_record"
                    or not isinstance(record.get("namespace"), str) or not record["namespace"].strip()
                    or not isinstance(record.get("record_id"), str) or not record["record_id"].strip()):
                raise ValidationError("Interchange contains an invalid domain-record identity.")
            key = (record["namespace"], record["record_id"])
            if key in keys:
                raise ValidationError("Interchange contains a duplicate domain-record identity.")
            keys.add(key)
        return keys

    def _managed_storage_has_payloads(self, *, allowed_payloads=()):
        allowed = {(str(category), str(path)) for category, path in allowed_payloads}
        found = set()
        for category, child in (("document", "documents"), ("config-asset", "config-assets")):
            if self.managed_files.storage_client is not None:
                entries = self.managed_files.storage_client.list_entries(child)
            else:
                entries = storage_entries(self.managed_files._root_for(category))
            for path, kind in entries:
                if kind == "directory":
                    continue
                key = (category, str(path))
                if kind != "file" or key not in allowed:
                    return True
                found.add(key)
        return found != allowed

    def _only_current_import_is_prepared(self, connection, prepared_import, actor):
        """Allow only this import's verified publication rows during its second empty-target check."""
        expected_operations = {}
        expected_attempts = {}
        allowed_payloads = set()
        for intent, attempt in prepared_import:
            if attempt is None:
                return False
            operation_id = str(intent["operation_id"])
            attempt_id = str(attempt["attempt_id"])
            expected_operations[operation_id] = intent
            expected_attempts[attempt_id] = (
                operation_id,
                str(intent["category"]),
                str(attempt["final_path"]),
                str(intent["sha256"]),
                int(intent["byte_size"]),
            )
            allowed_payloads.add((str(intent["category"]), str(attempt["final_path"])))

        if _fetchall(connection, "SELECT document_id FROM managed_files"):
            return False
        operation_rows = _fetchall(
            connection,
            "SELECT operation_id, state, actor_login, intent_json FROM document_operations",
        )
        if len(operation_rows) != len(expected_operations):
            return False
        for row in operation_rows:
            operation_id = str(row["operation_id"])
            intent = expected_operations.get(operation_id)
            if (intent is None or row["state"] != "prepared"
                    or row["actor_login"] != actor
                    or json.loads(row["intent_json"]) != intent):
                return False

        attempt_rows = _fetchall(
            connection,
            "SELECT attempt_id, operation_id, category, final_path, verified_sha256, "
            "verified_byte_size FROM document_publish_attempts",
        )
        if len(attempt_rows) != len(expected_attempts):
            return False
        for row in attempt_rows:
            expected = expected_attempts.get(str(row["attempt_id"]))
            actual = (
                str(row["operation_id"]), str(row["category"]), str(row["final_path"]),
                str(row["verified_sha256"]), int(row["verified_byte_size"] or 0),
            )
            if expected is None or actual != expected:
                return False
        return not self._managed_storage_has_payloads(allowed_payloads=allowed_payloads)

    def _check_import_target(
        self, connection, receipt, package_hash, require_empty, *,
        domain_record_keys=(), managed_file_count=0, prepared_import=None, actor=None,
    ):
        mark = _placeholder(self.backend.adapter)
        previous = _fetchone(connection, f"SELECT value_json FROM installation WHERE key={mark}", (receipt,))
        if previous is not None:
            value = previous["value_json"]
            if not self._is_shared():
                value = loads(value)
            if value == package_hash:
                return True
            raise ConflictError("The interchange package ID was already used for different content.")
        if require_empty:
            existing = self._load_core()
            if existing.get("animals") or existing.get("archived_animals"):
                raise ConflictError("Interchange import requires empty Core animal tables.")
            core_rows = _fetchone(connection, """
                SELECT (SELECT COUNT(*) FROM animals)
                     + (SELECT COUNT(*) FROM measurements)
                     + (SELECT COUNT(*) FROM animal_events) AS total
            """)
            if int(core_rows["total"] or 0):
                raise ConflictError(
                    "Interchange import requires empty Core animal, measurement, and event tables."
                )
            mark = _placeholder(self.backend.adapter)
            settings_row = _fetchone(
                connection, f"SELECT key FROM installation WHERE key={mark}", ("core.settings",)
            )
            if settings_row is not None:
                raise ConflictError("Interchange import requires an empty Core settings target.")
            current_keys = {
                (str(row["namespace"]), str(row["record_id"]))
                for row in _fetchall(connection, "SELECT namespace,record_id FROM domain_records")
            }
            collisions = current_keys.intersection(domain_record_keys)
            if collisions:
                rendered = ", ".join(f"{namespace}/{record_id}" for namespace, record_id in sorted(collisions))
                raise ConflictError("Interchange target records already exist: " + rendered)
            if managed_file_count:
                if prepared_import is None:
                    counts = _fetchone(connection, """
                        SELECT (SELECT COUNT(*) FROM managed_files)
                             + (SELECT COUNT(*) FROM document_operations)
                             + (SELECT COUNT(*) FROM document_publish_attempts) AS total
                    """)
                    storage_has_payloads = self._managed_storage_has_payloads()
                    target_has_other_records = bool(int(counts["total"] or 0))
                else:
                    target_has_other_records = not self._only_current_import_is_prepared(
                        connection, prepared_import, actor,
                    )
                    storage_has_payloads = False
                if target_has_other_records or storage_has_payloads:
                    raise ConflictError("Interchange import requires an empty managed-file target.")
        return False

    def _import_records(self, archive):
        animals = {}
        archived = {}
        for line in archive.read("records/animals.jsonl").decode("utf-8").splitlines():
            if line.strip():
                record = json.loads(line)
                (archived if record["archived"] else animals)[record["ipid"]] = record["payload"]
        settings_line = next(
            line for line in archive.read("records/settings.jsonl").decode("utf-8").splitlines()
            if line.strip()
        )
        domain_content = archive.read("records/domain.jsonl").decode("utf-8")
        for line in domain_content.splitlines():
            if line.strip():
                record = json.loads(line)
                self.backend.records.put(record["namespace"], record["record_id"], record["payload"])
        self._save_core({"animals": animals, "archived_animals": archived, "settings": json.loads(settings_line)["payload"]})

    def transfer_to_backend(
        self,
        target_backend: Any,
        *,
        package_path: str | Path,
        package_id: str | None = None,
    ) -> ImportPreview:
        """Export this backend, preview it, and import it atomically into target."""
        package = self.export_package(package_path, package_id=package_id, include_user_accounts=False)
        preview = target_backend.interchange.preview(package)
        if not preview.valid:
            return preview
        return target_backend.interchange.import_package(package, require_empty=True)
