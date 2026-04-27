"""Tests for chgit-profile."""
import json
import os
import sys
from pathlib import Path
from unittest import mock

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from chgit_profile import cli


@pytest.fixture
def temp_config(monkeypatch, tmp_path):
    cfg_dir = tmp_path / "chgit-profile"
    monkeypatch.setattr(cli, "CONFIG_DIR", cfg_dir)
    monkeypatch.setattr(cli, "CONFIG_FILE", cfg_dir / "config.json")
    return cfg_dir


def test_load_config_when_missing(temp_config):
    assert cli.load_config() == {"active": None, "profiles": {}}


def test_save_and_load_roundtrip(temp_config):
    data = {"active": "p", "profiles": {"p": {"name": "n", "email": "e", "ssh_key": "k"}}}
    cli.save_config(data)
    assert cli.load_config() == data


def test_config_file_permissions(temp_config):
    cli.save_config({"active": None, "profiles": {}})
    mode = os.stat(cli.CONFIG_FILE).st_mode & 0o777
    assert mode == 0o600


def test_invalid_json_exits(temp_config):
    cli.CONFIG_DIR.mkdir(parents=True)
    cli.CONFIG_FILE.write_text("not json {{")
    with pytest.raises(SystemExit):
        cli.load_config()


def test_add_without_key_generation(temp_config, capsys):
    rc = cli.main([
        "add", "personal",
        "--git-name", "Aniket Maithani",
        "--email", "aniket@example.com",
        "--ssh-key", "/tmp/some_key",
        "--no-key",
    ])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Saved profile 'personal'" in out
    cfg = cli.load_config()
    assert cfg["profiles"]["personal"]["email"] == "aniket@example.com"


def test_add_duplicate_without_force(temp_config, capsys):
    args = ["add", "p", "--git-name", "n", "--email", "e@e", "--ssh-key", "/tmp/k", "--no-key"]
    cli.main(args)
    rc = cli.main(args)
    assert rc == 1
    assert "already exists" in capsys.readouterr().out


def test_add_duplicate_with_force(temp_config, capsys):
    args = ["add", "p", "--git-name", "n", "--email", "e@e", "--ssh-key", "/tmp/k", "--no-key"]
    cli.main(args)
    rc = cli.main(args + ["--force"])
    assert rc == 0


def test_add_generates_ssh_key(temp_config, tmp_path, capsys):
    """End-to-end: real ssh-keygen call in a temp directory."""
    key_path = tmp_path / "id_ed25519_test"
    rc = cli.main([
        "add", "test",
        "--git-name", "Tester",
        "--email", "test@example.com",
        "--ssh-key", str(key_path),
    ])
    assert rc == 0
    assert key_path.is_file()
    assert (tmp_path / "id_ed25519_test.pub").is_file()
    out = capsys.readouterr().out
    assert "Generated new SSH key" in out
    assert "ssh-ed25519" in out
    # Private key should be 0600
    assert (os.stat(key_path).st_mode & 0o777) == 0o600


def test_add_skips_when_key_exists(temp_config, tmp_path, capsys):
    key_path = tmp_path / "preexisting"
    key_path.write_text("already here")
    rc = cli.main([
        "add", "test",
        "--git-name", "Tester",
        "--email", "test@example.com",
        "--ssh-key", str(key_path),
    ])
    assert rc == 0
    assert "already exists" in capsys.readouterr().out
    # File should be unchanged
    assert key_path.read_text() == "already here"


def test_use_missing_profile(temp_config, capsys):
    rc = cli.main(["use", "ghost"])
    assert rc == 1
    assert "not found" in capsys.readouterr().out


def test_use_missing_key_without_force(temp_config, capsys):
    cli.main(["add", "p", "--git-name", "n", "--email", "e@e",
              "--ssh-key", "/tmp/missing_xyz", "--no-key"])
    capsys.readouterr()
    rc = cli.main(["use", "p"])
    assert rc == 1
    assert "not found" in capsys.readouterr().out


def test_use_calls_git_config(temp_config, tmp_path, capsys):
    key_file = tmp_path / "id_test"
    key_file.write_text("fake")
    cli.main(["add", "work", "--git-name", "Work User",
              "--email", "work@example.com", "--ssh-key", str(key_file), "--no-key"])
    capsys.readouterr()

    with mock.patch("chgit_profile.cli.run") as mock_run:
        rc = cli.main(["use", "work"])

    assert rc == 0
    calls = [c.args[0] for c in mock_run.call_args_list]
    assert ["git", "config", "--global", "user.name", "Work User"] in calls
    assert ["git", "config", "--global", "user.email", "work@example.com"] in calls
    assert any("core.sshCommand" in c for c in calls)
    assert cli.load_config()["active"] == "work"


def test_list_empty(temp_config, capsys):
    rc = cli.main(["list"])
    assert rc == 0
    assert "No profiles configured" in capsys.readouterr().out


def test_list_marks_active(temp_config, tmp_path, capsys):
    key = tmp_path / "k"
    key.write_text("x")
    cli.main(["add", "personal", "--git-name", "P", "--email", "p@p",
              "--ssh-key", str(key), "--no-key"])
    cli.main(["add", "work", "--git-name", "W", "--email", "w@w",
              "--ssh-key", str(key), "--no-key"])
    with mock.patch("chgit_profile.cli.run"):
        cli.main(["use", "work"])
    capsys.readouterr()

    cli.main(["list"])
    out = capsys.readouterr().out
    assert "* work" in out
    assert "Active: work" in out
