import json

import pytest

from envcheck import parse_file
from envcheck.cli import EXIT_ERROR, EXIT_ISSUES, EXIT_OK, main


@pytest.fixture
def project(tmp_path, monkeypatch):
    """A temp dir with a template, used as the working directory."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("FORCE_COLOR", raising=False)
    (tmp_path / ".env.example").write_text(
        "DATABASE_URL=postgres://localhost/app\nSECRET_KEY=\nDEBUG=false\n"
    )
    return tmp_path


def run(capsys, *args):
    code = main(["--no-color", *args])
    out, err = capsys.readouterr()
    return code, out, err


def test_ok(project, capsys):
    (project / ".env").write_text("DATABASE_URL=x\nSECRET_KEY=y\nDEBUG=true\n")
    code, out, _ = run(capsys)
    assert code == EXIT_OK
    assert "matches" in out


def test_missing_and_extra(project, capsys):
    (project / ".env").write_text("DATABASE_URL=x\nOLD_VAR=1\n")
    code, out, _ = run(capsys)
    assert code == EXIT_ISSUES
    assert "Missing (2)" in out and "SECRET_KEY" in out and "DEBUG" in out
    assert "Extra (1)" in out and "OLD_VAR" in out


def test_values_are_never_printed(project, capsys):
    (project / ".env").write_text("DATABASE_URL=super-secret-value\nLEAK=other-secret\n")
    _, out, _ = run(capsys)
    _, json_out, _ = run(capsys, "--format", "json")
    for text in (out, json_out):
        assert "super-secret-value" not in text
        assert "other-secret" not in text


def test_allow_extra(project, capsys):
    (project / ".env").write_text("DATABASE_URL=x\nSECRET_KEY=y\nDEBUG=1\nOTHER=1\n")
    assert run(capsys)[0] == EXIT_ISSUES
    assert run(capsys, "--allow-extra")[0] == EXIT_OK


def test_no_empty(project, capsys):
    (project / ".env").write_text("DATABASE_URL=x\nSECRET_KEY=\nDEBUG=1\n")
    assert run(capsys)[0] == EXIT_OK
    code, out, _ = run(capsys, "--no-empty")
    assert code == EXIT_ISSUES
    assert "Empty (1)" in out


def test_ignore(project, capsys):
    (project / ".env").write_text("DATABASE_URL=x\n")
    assert run(capsys, "-i", "SECRET_KEY", "--ignore", "DEBUG")[0] == EXIT_OK


def test_json_output(project, capsys):
    (project / ".env").write_text("DATABASE_URL=x\nA=1\nA=2\n")
    code, out, _ = run(capsys, "--format", "json")
    data = json.loads(out)
    assert code == EXIT_ISSUES
    assert data["ok"] is False
    assert data["missing"] == ["SECRET_KEY", "DEBUG"]
    assert data["extra"] == ["A"]
    assert data["duplicates"] == {".env": ["A"]}


def test_quiet(project, capsys):
    code, out, err = run(capsys, "--quiet")
    assert code == EXIT_ERROR  # no .env
    assert out == err == ""


def test_missing_env_file(project, capsys):
    code, _, err = run(capsys)
    assert code == EXIT_ERROR
    assert "env file not found" in err


def test_missing_template(project, capsys):
    code, _, err = run(capsys, "--example", "nope.example")
    assert code == EXIT_ERROR
    assert "template file not found" in err


def test_parse_error_is_reported(project, capsys):
    (project / ".env").write_text("OK=1\nthis is wrong\n")
    code, _, err = run(capsys)
    assert code == EXIT_ERROR
    assert ".env:2:" in err


def test_custom_paths(project, capsys):
    (project / "config").mkdir()
    (project / "config" / "tpl").write_text("A=\n")
    (project / "config" / "local").write_text("A=1\n")
    assert run(capsys, "-e", "config/local", "-t", "config/tpl")[0] == EXIT_OK


def test_fix_appends_missing_keys(project, capsys):
    (project / ".env").write_text("DATABASE_URL=mine")  # no trailing newline
    code, out, _ = run(capsys, "--fix")
    assert code == EXIT_OK
    assert "Added 2 variable(s)" in out
    values = parse_file(project / ".env").values
    assert values == {"DATABASE_URL": "mine", "SECRET_KEY": "", "DEBUG": "false"}


def test_fix_creates_env_file(project, capsys):
    code, _, _ = run(capsys, "--fix")
    assert code == EXIT_OK
    assert parse_file(project / ".env").values == parse_file(project / ".env.example").values


def test_fix_quotes_values_that_need_it(project, capsys):
    (project / ".env.example").write_text('GREETING="hello world # not a comment"\n')
    run(capsys, "--fix")
    assert parse_file(project / ".env").values == {"GREETING": "hello world # not a comment"}


def test_from_environ(project, capsys, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "x")
    monkeypatch.setenv("SECRET_KEY", "y")
    monkeypatch.delenv("DEBUG", raising=False)
    code, out, _ = run(capsys, "--from-environ")
    assert code == EXIT_ISSUES
    assert "DEBUG" in out
    assert "Extra" not in out  # the rest of os.environ is not reported

    monkeypatch.setenv("DEBUG", "1")
    assert run(capsys, "--from-environ")[0] == EXIT_OK


def test_fix_and_from_environ_conflict(project, capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--fix", "--from-environ"])
    assert exc.value.code == 2


def test_legacy_console_encoding_does_not_crash(project, capsys, monkeypatch):
    """Windows consoles using cp1252 cannot print the check marks."""
    import io
    import sys

    (project / ".env").write_text("DATABASE_URL=x\nSECRET_KEY=y\nDEBUG=1\n")
    fake_stdout = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
    monkeypatch.setattr(sys, "stdout", fake_stdout)
    assert main(["--no-color"]) == EXIT_OK
    fake_stdout.seek(0)
    assert fake_stdout.read().startswith("OK ")
