import pytest

from debug_agent.domain.config import AgentConfig


def test_requires_existing_project_path(tmp_path):
    with pytest.raises(ValueError):
        AgentConfig(project_path=str(tmp_path / "does_not_exist"))


def test_valid_config_does_not_require_api_key(tmp_path, monkeypatch):
    # La validation de la clé API est une responsabilité de l'adaptateur LLM
    # (infrastructure), pas de la configuration du domaine.
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    config = AgentConfig(project_path=str(tmp_path), max_attempts=3)
    assert config.max_attempts == 3
    assert config.anthropic_api_key is None
    assert config.deepseek_api_key is None
    assert config.project_path == str(tmp_path)


def test_defaults_to_deepseek_provider(tmp_path, monkeypatch):
    monkeypatch.delenv("DEBUG_AGENT_LLM_PROVIDER", raising=False)
    config = AgentConfig(project_path=str(tmp_path))
    assert config.llm_provider == "deepseek"
    assert config.model == "deepseek-chat"
