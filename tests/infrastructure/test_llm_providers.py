import pytest

from debug_agent.bootstrap import _build_llm
from debug_agent.domain.config import AgentConfig
from debug_agent.infrastructure.filesystem.sandboxed_filesystem import SandboxedFileSystem
from debug_agent.infrastructure.llm.anthropic_llm import AnthropicLLM
from debug_agent.infrastructure.llm.deepseek_llm import DeepSeekLLM
from debug_agent.infrastructure.terminal.subprocess_terminal import SubprocessTerminal


@pytest.fixture
def fs_and_terminal(tmp_path):
    config = AgentConfig(project_path=str(tmp_path), deepseek_api_key=None, anthropic_api_key=None)
    return SandboxedFileSystem(config), SubprocessTerminal(config)


def test_deepseek_requires_api_key(tmp_path, fs_and_terminal):
    config = AgentConfig(project_path=str(tmp_path), deepseek_api_key=None)
    with pytest.raises(ValueError, match="DEEPSEEK_API_KEY"):
        DeepSeekLLM(config, *fs_and_terminal, system_prompt="système")


def test_deepseek_constructs_with_api_key(tmp_path, fs_and_terminal):
    config = AgentConfig(project_path=str(tmp_path), deepseek_api_key="fake-key")
    DeepSeekLLM(config, *fs_and_terminal, system_prompt="système")  # ne doit pas lever


def test_anthropic_requires_api_key(tmp_path, fs_and_terminal):
    config = AgentConfig(project_path=str(tmp_path), anthropic_api_key=None)
    with pytest.raises(ValueError, match="ANTHROPIC_API_KEY"):
        AnthropicLLM(config, *fs_and_terminal, system_prompt="système")


def test_bootstrap_defaults_to_deepseek(tmp_path, fs_and_terminal):
    config = AgentConfig(project_path=str(tmp_path), deepseek_api_key="fake-key")
    llm = _build_llm(config, *fs_and_terminal)
    assert isinstance(llm, DeepSeekLLM)


def test_bootstrap_can_select_anthropic(tmp_path, fs_and_terminal):
    config = AgentConfig(project_path=str(tmp_path), llm_provider="anthropic", anthropic_api_key="fake-key")
    llm = _build_llm(config, *fs_and_terminal)
    assert isinstance(llm, AnthropicLLM)


def test_bootstrap_rejects_unknown_provider(tmp_path, fs_and_terminal):
    config = AgentConfig(project_path=str(tmp_path), llm_provider="mistral")
    with pytest.raises(ValueError, match="Fournisseur LLM inconnu"):
        _build_llm(config, *fs_and_terminal)
