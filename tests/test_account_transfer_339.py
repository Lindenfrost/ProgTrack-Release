"""Automated transfer-contract checks for Phase 3 issue #339."""

from __future__ import annotations

from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
import json
from types import SimpleNamespace

import pytest

from Plugins.core.backend.account_transfer import (
    PASSWORD_SCHEME,
    build_account_transfer_bundle,
)
from Plugins.core.backend.errors import BackendConfigurationError, ConflictError, PermissionDeniedError, ValidationError
from Plugins.core.backend.interchange import InterchangeService
from Plugins.core.backend.postgresql_admin import PostgreSQLAdministrationService
from Plugins.core.backend_configuration import BackendConfigurationService, PostgreSQLSettings
from test_phase3_postgresql_management import MemoryCredentials, paths


def _account(username: str, role: str, *, unit_id: str = "", unit: str = "") -> dict:
    return {
        "username": username,
        "display_name": username,
        "role": role,
        "jobs": [],
        "permissions": {"granted": [], "revoked": []},
        "active": True,
        "unit_id": unit_id,
        "unit": unit,
        "must_change_password": False,
        "password_hash": "a" * 64,
        "salt": "b" * 32,
        "password_hash_scheme": PASSWORD_SCHEME,
    }


def _bundle():
    rows = [
        _account("test-user", "user", unit_id="test-unit", unit="Old label"),
        _account("transfer-lord", "lord"),
    ]
    return build_account_transfer_bundle(
        rows,
        {"transfer-lord", "test-user"},
        local_lord_username="transfer-lord",
    )


class _MemoryDatabase:
    def __init__(self):
        self.name = "transfer_target"
        self.oid = 71234
        self.runtime_oid = self.oid
        self.schema_lock_available = True
        self.active_sessions = []
        self.leases = []
        self.domain_records = {
            ("security", "organization-units"): {
                "units": [{"unit_id": "test-unit", "display_name": "Test Unit", "active": True}]
            },
            ("configuration", "job-bundles"): {},
        }
        self.installation = {}
        self.audit_events = []
        self.statements = []
        self.fail_audit_insert = False

    def connect(self, role: str, *, runtime: bool = False):
        return _MemoryConnection(self, role, runtime=runtime)


class _MemoryCursor:
    def __init__(self, connection):
        self.connection = connection
        self.row = None
        self.rowcount = 0

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False

    def execute(self, statement, params=()):
        db = self.connection.database
        role = self.connection.role
        db.statements.append((role, statement, params))
        self.row = None
        self.rowcount = 0

        if statement.startswith("SELECT session_user, current_user, rolcreatedb"):
            self.row = (role, role, True)
        elif statement == "SELECT session_user,current_user":
            self.row = (role, role)
        elif statement.startswith("SELECT oid, datallowconn"):
            self.row = (db.oid, True, False, True)
        elif statement.startswith("SELECT current_database(), oid"):
            self.row = (db.name, db.runtime_oid)
        elif statement.startswith("SELECT pg_try_advisory_xact_lock"):
            self.row = (db.schema_lock_available,)
        elif statement == "SELECT clock_timestamp()":
            self.row = (datetime.now(timezone.utc),)
        elif statement.startswith("SELECT record_id FROM domain_records"):
            key = ("security", "users")
            self.row = (key[1],) if key in db.domain_records else None
        elif statement.startswith("SELECT key FROM installation"):
            key = "initial-lord-created"
            self.row = (key,) if key in db.installation else None
        elif statement == "SELECT COUNT(*) FROM active_sessions":
            self.row = (len(db.active_sessions),)
        elif statement == "SELECT COUNT(*) FROM entity_leases":
            self.row = (len(db.leases),)
        elif statement.startswith("SELECT payload_json FROM domain_records"):
            value = db.domain_records.get(tuple(params))
            self.row = (value,) if value is not None else None
        elif statement.startswith("INSERT INTO domain_records"):
            db.domain_records[("security", "users")] = json.loads(params[0])
            self.rowcount = 1
        elif statement.startswith("INSERT INTO installation"):
            db.installation["initial-lord-created"] = True
            self.rowcount = 1
        elif statement.startswith("INSERT INTO audit_events"):
            if db.fail_audit_insert:
                raise RuntimeError("injected audit write failure")
            db.audit_events.append(json.loads(params[-1]))
            self.rowcount = 1
        return self

    def fetchone(self):
        return self.row


class _MemoryConnection:
    def __init__(self, database, role, *, runtime=False):
        self.database = database
        self.role = role
        self.runtime = runtime
        self._before = None

    def __enter__(self):
        if self.runtime:
            self._before = (
                deepcopy(self.database.domain_records),
                deepcopy(self.database.installation),
                deepcopy(self.database.audit_events),
            )
        return self

    def __exit__(self, exc_type, _exc, _tb):
        if exc_type is not None and self._before is not None:
            (self.database.domain_records,
             self.database.installation,
             self.database.audit_events) = self._before
        return False

    def cursor(self):
        return _MemoryCursor(self)

    def execute(self, statement, params=()):
        return _MemoryCursor(self).execute(statement, params)


@pytest.fixture
def transfer_service(tmp_path, monkeypatch):
    config = BackendConfigurationService(
        paths(tmp_path),
        credential_store=MemoryCredentials(),
        environ={"LOCALAPPDATA": str(tmp_path), "XDG_CACHE_HOME": str(tmp_path)},
    )
    settings = PostgreSQLSettings(
        host="fixture-host",
        database="transfer_target",
        user="runtime_app",
        managed_root=str(config.paths.managed_root),
    )
    identity = lambda: "local-lord"
    service = PostgreSQLAdministrationService(
        config,
        settings,
        discovery_password="runtime-secret",
        authorized=True,
        validate_initiator=identity,
    )
    database = _MemoryDatabase()
    monkeypatch.setattr(service, "_connect", lambda _database, operation=None, **_kw:
                        database.connect(operation.login if operation else settings.user))
    monkeypatch.setattr(service, "_connect_runtime", lambda _database, password=None:
                        database.connect(settings.user, runtime=True))
    monkeypatch.setattr(service, "_compatible", lambda _connection: True)
    return service, database


def _transfer(service, bundle, *, target="transfer_target"):
    with service.authorize("account_transfer", target, login="fixture_admin", password="admin-secret") as operation:
        return service.transfer_accounts(bundle.accounts, database=target, operation=operation,
                                         password_reset_required=bundle.password_reset_required)


def test_schema_initialization_uses_runtime_identity_and_pins_authorized_target(
    transfer_service, monkeypatch,
):
    service, database = transfer_service
    created = {}

    class ProbeConnection:
        def __init__(self, oid):
            self.oid = oid

        def execute(self, _query):
            return SimpleNamespace(fetchone=lambda: {
                "session_user": "runtime_app",
                "current_user": "runtime_app",
                "current_database": "transfer_target",
                "database_oid": self.oid,
            })

    class ProbeAdapter:
        def __init__(self, dsn, **_kwargs):
            created["dsn"] = dsn
            created["closed"] = False

        def migrate(self, *, check_target=None):
            check_target(ProbeConnection(database.oid))

        def close(self):
            created["closed"] = True

    monkeypatch.setattr("Plugins.core.backend.adapters.PostgreSQLAdapter", ProbeAdapter)
    operation = SimpleNamespace(
        initiator="local-lord", database="transfer_target", row=(database.oid, True, False, True),
    )

    service._initialize_target(operation)

    from psycopg.conninfo import conninfo_to_dict
    dsn = conninfo_to_dict(created["dsn"])
    assert dsn["user"] == "runtime_app"
    assert dsn["dbname"] == "transfer_target"
    assert dsn["password"] == "runtime-secret"
    assert created["closed"]


def test_schema_initialization_rejects_runtime_connection_to_replaced_database(
    transfer_service, monkeypatch,
):
    service, database = transfer_service
    database.oid += 1
    created = {}

    class ProbeConnection:
        def execute(self, _query):
            return SimpleNamespace(fetchone=lambda: {
                "session_user": "runtime_app",
                "current_user": "runtime_app",
                "current_database": "transfer_target",
                "database_oid": database.oid,
            })

    class ProbeAdapter:
        def __init__(self, _dsn, **_kwargs):
            created["closed"] = False

        def migrate(self, *, check_target=None):
            check_target(ProbeConnection())

        def close(self):
            created["closed"] = True

    monkeypatch.setattr("Plugins.core.backend.adapters.PostgreSQLAdapter", ProbeAdapter)
    operation = SimpleNamespace(
        initiator="local-lord", database="transfer_target", row=(71234, True, False, True),
    )

    with pytest.raises(BackendConfigurationError, match="runtime identity"):
        service._initialize_target(operation)
    assert created["closed"]


@pytest.mark.parametrize("actual_oid", [71234, 91234])
def test_shared_interchange_authorization_uses_runtime_identity_and_pins_target_oid(actual_oid):
    class FakeConnection:
        def execute(self, statement, _params=()):
            if "SELECT session_user,current_user,current_database()" in statement:
                result = {
                    "session_user": "runtime_app",
                    "current_user": "runtime_app",
                    "current_database": "transfer_target",
                    "database_oid": actual_oid,
                }
            elif statement.startswith("SELECT pg_try_advisory_xact_lock"):
                result = {"acquired": True}
            else:
                raise AssertionError(f"Unexpected query in transfer guard: {statement}")
            return SimpleNamespace(fetchone=lambda: result)

    @contextmanager
    def transaction(**_kwargs):
        yield FakeConnection()

    class FakeBackend:
        adapter = SimpleNamespace(dialect="postgresql", transaction=transaction)

        @staticmethod
        @contextmanager
        def _allow_authorized_records():
            yield

        @staticmethod
        @contextmanager
        def _allow_account_maintenance():
            yield

    backend = FakeBackend()
    issuer = SimpleNamespace(settings=SimpleNamespace(user="runtime_app"))

    class Operation:
        def __init__(self):
            self.database = "transfer_target"
            self.row = (71234, True, False, True)
            self.issuer = issuer

        def require_transfer(self, actual_backend):
            assert actual_backend is backend

    service = InterchangeService(backend, None)
    if actual_oid == 71234:
        with service._maintenance(write=True, admin_operation=Operation()) as connection:
            assert isinstance(connection, FakeConnection)
    else:
        operation = Operation()
        with pytest.raises(PermissionDeniedError, match="same target database"):
            with service._maintenance(write=True, admin_operation=operation):
                pytest.fail("A recreated PostgreSQL database must not receive this transfer.")


def test_bundle_requires_local_lord_and_places_it_first():
    bundle = _bundle()
    assert [account["username"] for account in bundle.accounts] == ["transfer-lord", "test-user"]
    assert bundle.accounts[0]["role"] == "lord"
    assert bundle.accounts[1]["password_hash_scheme"] == PASSWORD_SCHEME
    assert not bundle.password_reset_required

    with pytest.raises(ValidationError, match="Lord must be included"):
        build_account_transfer_bundle(
            [_account("transfer-lord", "lord")],
            set(),
            local_lord_username="transfer-lord",
        )


def test_account_transfer_writes_catalog_marker_and_audit_atomically(transfer_service):
    service, database = transfer_service

    result = _transfer(service, _bundle())

    assert result.valid
    assert result.usernames == ("transfer-lord", "test-user")
    accounts = database.domain_records[("security", "users")]
    assert [row["username"] for row in accounts] == ["transfer-lord", "test-user"]
    assert accounts[1]["unit"] == "Test Unit"
    assert database.installation == {"initial-lord-created": True}
    assert len(database.audit_events) == 1
    audit = database.audit_events[0]
    assert audit["initiating_progtrack_user"] == "local-lord"
    assert audit["accounts_transferred"] == ["transfer-lord", "test-user"]
    assert "admin-secret" not in repr((accounts, audit))
    assert not any("session" in str(key).casefold() or "lease" in str(key).casefold()
                   for row in accounts for key in row)


@pytest.mark.parametrize(
    ("prepopulate", "message"),
    [
        ("account_catalogue", "account catalogue is not empty"),
        ("lord_marker", "first-Lord marker already exists"),
        ("active_session", "session or lease state"),
        ("lease", "session or lease state"),
    ],
)
def test_nonempty_or_active_target_is_rejected_before_any_transfer_write(
    transfer_service, prepopulate, message,
):
    service, database = transfer_service
    if prepopulate == "account_catalogue":
        database.domain_records[("security", "users")] = [{"username": "existing"}]
    elif prepopulate == "lord_marker":
        database.installation["initial-lord-created"] = True
    elif prepopulate == "active_session":
        database.active_sessions.append("another-client")
    else:
        database.leases.append("animal-ipid")
    before = (deepcopy(database.domain_records), deepcopy(database.installation), list(database.audit_events))

    with pytest.raises(ConflictError, match=message):
        _transfer(service, _bundle())

    assert (database.domain_records, database.installation, database.audit_events) == before
    assert not any(statement.startswith("INSERT INTO") for _, statement, _ in database.statements)


def test_unit_mapping_failure_and_runtime_oid_mismatch_write_nothing(transfer_service):
    service, database = transfer_service
    database.domain_records[("security", "organization-units")] = {"units": []}
    with pytest.raises(ConflictError, match="destination Unit"):
        _transfer(service, _bundle())
    assert ("security", "users") not in database.domain_records
    assert not database.installation and not database.audit_events

    database.domain_records[("security", "organization-units")] = {
        "units": [{"unit_id": "test-unit", "display_name": "Test Unit", "active": True}]
    }
    database.runtime_oid += 1
    with pytest.raises(ConflictError, match="target changed"):
        _transfer(service, _bundle())
    assert ("security", "users") not in database.domain_records
    assert not database.installation and not database.audit_events


def test_transfer_conflict_and_injected_failure_roll_back_all_target_rows(transfer_service):
    service, database = transfer_service
    database.schema_lock_available = False
    with pytest.raises(ConflictError, match="Another account, schema, or import operation"):
        _transfer(service, _bundle())
    assert ("security", "users") not in database.domain_records
    assert not database.installation and not database.audit_events

    database.schema_lock_available = True
    database.fail_audit_insert = True
    with pytest.raises(BackendConfigurationError, match="operation failed"):
        _transfer(service, _bundle())
    assert ("security", "users") not in database.domain_records
    assert not database.installation and not database.audit_events
