import sys

import pytest

from task_api import cli


def test_launcher_is_loopback_only(monkeypatch, tmp_path):
    database = tmp_path / "tasks.sqlite3"
    monkeypatch.setattr(
        sys, "argv", ["task-api", "init-db", "--database", str(database)]
    )
    assert cli.main() == 0
    captured = {}
    monkeypatch.setattr(
        cli.uvicorn, "run", lambda app, **options: captured.update(options)
    )
    monkeypatch.setattr(sys, "argv", ["task-api", "serve", "--database", str(database)])
    assert cli.main() == 0
    assert captured["host"] == "127.0.0.1" and captured["port"] == 8011
    assert captured["access_log"] is False


def test_invalid_port_is_bounded_and_starts_no_server(monkeypatch, capsys):
    monkeypatch.setattr(
        sys, "argv", ["task-api", "serve", "--database", "synthetic", "--port", "70000"]
    )
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 2
    assert len(capsys.readouterr().err) < 500


def test_missing_database_has_safe_cli_error(monkeypatch, tmp_path, capsys):
    database = tmp_path / "synthetic-private-path.sqlite3"
    monkeypatch.setattr(sys, "argv", ["task-api", "serve", "--database", str(database)])
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 2
    assert str(database) not in capsys.readouterr().err
    assert not database.exists()
