import ast
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from Plugins.core.backend.errors import BackendSchemaError
from Plugins.core.backend.migration import _ordered_plugins, require_shared_transaction
from Plugins.core.backend.postgresql_admin import PostgreSQLAdministrationService


def test_registry_orders_dependencies_and_rejects_cycles():
    revision = {1: {"postgresql": "SELECT 1"}}
    registry = {
        "z_reports": (("a_core_projection",), revision, None),
        "b_independent": (("core",), revision, None),
        "a_core_projection": (("core",), revision, None),
    }
    assert [name for name, *_ in _ordered_plugins(registry)] == [
        "a_core_projection", "b_independent", "z_reports"
    ]
    registry["a_core_projection"] = (("z_reports",), revision, None)
    with pytest.raises(BackendSchemaError, match="cyclic"):
        list(_ordered_plugins(registry))


def test_busy_transaction_rejects_before_ordinary_queries():
    connection = Mock()
    connection.execute.return_value.fetchone.return_value = {"acquired": False}
    with pytest.raises(BackendSchemaError) as busy:
        require_shared_transaction(connection, SimpleNamespace(dialect="postgresql"))
    assert busy.value.reason == "maintenance"
    connection.execute.assert_called_once()


@pytest.mark.parametrize("reason", ["unknown", "maintenance", "newer"])
def test_startup_schema_ui_only_prompts_for_authoritative_eligible_state(monkeypatch, reason):
    from PyQt6.QtWidgets import QMessageBox

    source = Path(__file__).resolve().parents[1] / "ProgTrack.v.0.3.0.py"
    tree = ast.parse(source.read_text(encoding="utf8"))
    helper = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                  and node.name == "_offer_startup_schema_maintenance")
    namespace = {
        "BackendSchemaError": BackendSchemaError,
        "ProgTrackApp": SimpleNamespace(_startup_messages_for_system_locale=lambda: {}),
    }
    exec(compile(ast.Module(body=[helper], type_ignores=[]), str(source), "exec"), namespace)
    warning = Mock()
    question = Mock(side_effect=AssertionError("should not request credentials"))
    monkeypatch.setattr(QMessageBox, "warning", warning)
    monkeypatch.setattr(QMessageBox, "question", question)
    assert namespace[helper.name](BackendSchemaError("expected detail", reason=reason)) is False
    warning.assert_called_once()
    question.assert_not_called()


@pytest.mark.parametrize("admin_target_oid", [81234, 91234])
def test_configured_schema_migration_authorizes_admin_but_runs_ddl_as_runtime(
    monkeypatch, admin_target_oid,
):
    import psycopg
    from psycopg.conninfo import conninfo_to_dict
    from psycopg.rows import tuple_row
    from Plugins.core.backend import migration, postgresql_admin
    from Plugins.core.backend.errors import PermissionDeniedError

    dsn = "host=fixture-host port=5432 dbname=migration_target user=runtime_app password=runtime-secret"
    configuration = SimpleNamespace(effective_postgres_dsn=lambda: dsn)
    connections = []
    migration_calls = []

    class Cursor:
        def __init__(self, rows):
            self.rows = rows
            self.row = None

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def execute(self, statement, _params=()):
            if statement == "SELECT session_user, current_user":
                self.row = ("fixture_admin", "fixture_admin")
            elif statement.startswith("SELECT session_user,current_user,current_database(),oid,"):
                self.row = ("runtime_app", "runtime_app", "migration_target", 81234, True, False)
            else:
                raise AssertionError(f"Unexpected identity query: {statement}")

        def fetchone(self):
            return self.row

    class Connection:
        def __init__(self, role):
            self.role = role
            self.autocommit = False

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        @contextmanager
        def transaction(self):
            yield self

        def execute(self, statement):
            if statement.startswith("SELECT oid FROM pg_database"):
                return SimpleNamespace(fetchone=lambda: (81234,))
            if statement == "SET TRANSACTION READ ONLY":
                return SimpleNamespace(fetchone=lambda: None)
            raise AssertionError(f"Unexpected direct query: {statement}")

        def cursor(self, row_factory=None):
            assert row_factory is tuple_row or self.role == "fixture_admin"
            return Cursor(())

    def connect(conninfo, **_kwargs):
        options = conninfo_to_dict(conninfo)
        role = options["user"]
        connections.append((options, role))
        return Connection(role)

    def target(_cursor, database):
        assert database == "migration_target"
        return (admin_target_oid, True, False, True)

    @contextmanager
    def clock_mutation(connection, *, administrator):
        assert connection.role == "fixture_admin"
        assert administrator == "fixture_admin"
        yield

    def migrate(adapter, *, admin_actor, correlation_id, check_target):
        migration_calls.append((adapter.dialect, admin_actor, bool(correlation_id)))
        with adapter._schema_transaction() as connection:
            check_target(connection)

    monkeypatch.setattr(psycopg, "connect", connect)
    monkeypatch.setattr(migration, "probe_shared_compatibility", lambda _connection: False)
    monkeypatch.setattr(migration, "migrate_core_schema", migrate)
    monkeypatch.setattr(postgresql_admin, "catalog_mutation", clock_mutation)
    monkeypatch.setattr(PostgreSQLAdministrationService, "_target", staticmethod(target))

    if admin_target_oid != 81234:
        with pytest.raises(PermissionDeniedError, match="target or administrator authority changed"):
            PostgreSQLAdministrationService.migrate_configured_schema(
                configuration, login="fixture_admin", password="admin-secret",
            )
        assert migration_calls == []
        assert len(connections) == 2  # runtime preflight and admin authorization only
        return

    PostgreSQLAdministrationService.migrate_configured_schema(
        configuration, login="fixture_admin", password="admin-secret",
    )
    assert migration_calls == [("postgresql", "fixture_admin", True)]
    assert [role for _, role in connections] == [
        "runtime_app", "fixture_admin", "fixture_admin", "runtime_app",
    ]
    assert conninfo_to_dict(dsn)["user"] == "runtime_app"
