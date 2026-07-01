import pytest

from debug_agent.domain.config import AgentConfig
from debug_agent.domain.guardrails import PathEscapeError
from debug_agent.infrastructure.filesystem.sandboxed_filesystem import SandboxedFileSystem


@pytest.fixture
def config(tmp_path):
    (tmp_path / "app.py").write_text("print('hi')\n")
    return AgentConfig(project_path=str(tmp_path))


def test_read_file(config):
    fs = SandboxedFileSystem(config)
    assert "print" in fs.read_file("app.py")


def test_path_escape_blocked(config):
    fs = SandboxedFileSystem(config)
    with pytest.raises(PathEscapeError):
        fs.read_file("../../etc/passwd")


def test_write_file(config):
    fs = SandboxedFileSystem(config)
    fs.write_file("app.py", "print('bye')\n")
    assert "bye" in fs.read_file("app.py")


def test_dry_run_does_not_write(config):
    config.dry_run = True
    fs = SandboxedFileSystem(config)
    fs.write_file("app.py", "print('bye')\n")
    assert "hi" in fs.read_file("app.py")  # contenu original inchangé


def test_sensitive_file_requires_approval(config):
    calls = []

    def on_sensitive_write(path, content):
        calls.append(path)
        return False

    fs = SandboxedFileSystem(config, on_sensitive_write=on_sensitive_write)
    result = fs.write_file(".env", "SECRET=1")
    assert "refusée" in result
    assert calls == [".env"]


def test_sensitive_file_approved(config):
    fs = SandboxedFileSystem(config, on_sensitive_write=lambda path, content: True)
    assert "écrit" in fs.write_file(".env", "SECRET=1").lower()
