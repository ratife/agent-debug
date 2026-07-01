"""Tests de la couche application : fonctions pures, sans LLM ni framework."""

from debug_agent.application.use_cases import run_debug_session as uc
from debug_agent.domain.entities import Attempt, SessionStatus


def test_parse_relevant_files():
    assert uc.parse_relevant_files("- a.py\n- b/c.py\n") == ["a.py", "b/c.py"]


def test_parse_hypothesis_extracts_line():
    text = "blah\nHYPOTHESE: off-by-one dans add()\nautre chose"
    assert uc.parse_hypothesis(text) == "HYPOTHESE: off-by-one dans add()"


def test_parse_hypothesis_falls_back_to_full_text():
    assert uc.parse_hypothesis("pas de ligne dédiée") == "pas de ligne dédiée"


def test_parse_patch_target_files():
    text = "explication\nFICHIERS: a.py, b.py\n"
    assert uc.parse_patch_target_files(text) == ["a.py", "b.py"]


def test_parse_verify_success_true():
    assert uc.parse_verify_success("tests passent\nRESULTAT: SUCCES")


def test_parse_verify_success_false():
    assert not uc.parse_verify_success("échec persistant\nRESULTAT: ECHEC")


def test_next_status_fixed_when_succeeded():
    assert uc.next_status(attempts=1, max_attempts=5, succeeded=True) == SessionStatus.FIXED


def test_next_status_needs_human_at_limit():
    assert uc.next_status(attempts=5, max_attempts=5, succeeded=False) == SessionStatus.NEEDS_HUMAN


def test_next_status_retries_when_attempts_remain():
    assert uc.next_status(attempts=2, max_attempts=5, succeeded=False) == SessionStatus.IN_PROGRESS


def test_analyze_instruction_includes_prior_failed_hypotheses():
    history = [Attempt(hypothesis="h1", patch="p1", test_result="échec", succeeded=False)]
    assert "h1" in uc.analyze_instruction(history)


def test_analyze_instruction_empty_history():
    assert "Tentatives précédentes" not in uc.analyze_instruction([])


def test_escalation_summary_contains_context():
    summary = uc.escalation_summary(5, 5, "hypothèse X", "test en échec")
    assert "5" in summary
    assert "hypothèse X" in summary
    assert "test en échec" in summary
