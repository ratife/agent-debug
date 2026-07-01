import pytest

from debug_agent.domain.guardrails import (
    CommandRejectedError,
    PathEscapeError,
    is_sensitive,
    resolve_within_root,
    validate_command,
)


def test_resolve_within_root_ok(tmp_path):
    (tmp_path / "app.py").write_text("x")
    assert resolve_within_root(str(tmp_path), "app.py") == str(tmp_path / "app.py")


def test_resolve_within_root_blocks_escape(tmp_path):
    with pytest.raises(PathEscapeError):
        resolve_within_root(str(tmp_path), "../../etc/passwd")


def test_is_sensitive():
    patterns = ("*.env", "**/migrations/**")
    assert is_sensitive(".env", patterns)
    assert not is_sensitive("app.py", patterns)


def test_validate_command_allowed():
    validate_command("git status", ("git",), ("commit", "push"))  # ne doit pas lever


def test_validate_command_rejected_program():
    with pytest.raises(CommandRejectedError):
        validate_command("rm -rf /", ("git",), ())


def test_validate_command_denied_git_subcommand():
    with pytest.raises(CommandRejectedError):
        validate_command("git commit -m oops", ("git",), ("commit",))
