import pytest

from debug_agent.domain.config import AgentConfig
from debug_agent.domain.guardrails import CommandRejectedError, validate_command
from debug_agent.infrastructure.terminal.subprocess_terminal import SubprocessTerminal


@pytest.fixture
def config(tmp_path):
    return AgentConfig(project_path=str(tmp_path))


def test_allowed_command_runs(config):
    terminal = SubprocessTerminal(config)
    assert "exit_code=0" in terminal.run("python3 --version")


def test_disallowed_command_rejected(config):
    terminal = SubprocessTerminal(config)
    assert terminal.run("rm -rf /").startswith("REFUSÉ")


def test_denied_git_subcommand(config):
    with pytest.raises(CommandRejectedError):
        validate_command("git commit -m oops", config.allowed_commands, config.denied_git_subcommands)


def test_allowed_git_subcommand(config):
    validate_command("git status", config.allowed_commands, config.denied_git_subcommands)  # ne doit pas lever
