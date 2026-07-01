"""Teste le câblage LangGraph (nœuds, retry, escalade) avec un LLMPort factice
scripté — aucun appel réseau, aucune clé API requise."""

from debug_agent.domain.ports import LLMPort
from debug_agent.infrastructure.orchestration.langgraph_workflow import build_graph, initial_state


class ScriptedLLM(LLMPort):
    """Renvoie une réponse canée selon le contenu de l'instruction reçue."""

    def __init__(self, verify_outcomes: list[bool]):
        self._verify_outcomes = iter(verify_outcomes)
        self.calls: list[str] = []

    def run_agentic_task(self, *, instruction: str, tool_names: list[str]) -> str:
        self.calls.append(instruction)
        if "Explore la structure" in instruction:
            return "calc.py\ntest_calc.py"
        if "Reproduis le bug" in instruction:
            return "test_add échoue : add(2, 3) == -1"
        if "formuler une hypothèse" in instruction:
            return "HYPOTHESE: soustraction au lieu d'une addition dans calc.add"
        if "Propose un correctif" in instruction:
            return "Remplacer '-' par '+' dans add().\nFICHIERS: calc.py"
        if "Applique maintenant" in instruction:
            return "Fichier écrit : calc.py"
        if "Relance la commande" in instruction:
            return "RESULTAT: SUCCES" if next(self._verify_outcomes) else "RESULTAT: ECHEC"
        if "résumé final" in instruction:
            return "Résumé : bug corrigé en remplaçant '-' par '+' dans calc.add."
        return ""


def test_graph_builds_with_expected_nodes():
    graph = build_graph(ScriptedLLM(verify_outcomes=[True]))
    node_names = set(graph.get_graph().nodes.keys())
    expected = {
        "intake", "explore_codebase", "reproduce", "analyze", "propose_fix",
        "apply_fix", "verify", "decide", "report_success", "escalate_to_human",
    }
    assert expected.issubset(node_names)


def test_initial_state_defaults():
    state = initial_state("bug de test", "/tmp/projet", max_attempts=5)
    assert state["status"] == "in_progress"
    assert state["attempts"] == 0
    assert state["max_attempts"] == 5
    assert state["bug_report"] == "bug de test"


def test_full_run_succeeds_on_first_attempt():
    llm = ScriptedLLM(verify_outcomes=[True])
    graph = build_graph(llm)
    result = graph.invoke(initial_state("bug", "/tmp/projet", max_attempts=3))
    assert result["status"] == "fixed"
    assert result["attempts"] == 1
    assert "corrigé" in result["summary"]


def test_full_run_escalates_after_max_attempts():
    llm = ScriptedLLM(verify_outcomes=[False, False, False])
    graph = build_graph(llm)
    result = graph.invoke(initial_state("bug", "/tmp/projet", max_attempts=3))
    assert result["status"] == "needs_human"
    assert result["attempts"] == 3
    assert "Intervention humaine requise" in result["summary"]


def test_retry_reuses_reproduction_and_avoids_repeating_hypothesis():
    llm = ScriptedLLM(verify_outcomes=[False, True])
    graph = build_graph(llm)
    result = graph.invoke(initial_state("bug", "/tmp/projet", max_attempts=3))
    assert result["status"] == "fixed"
    assert result["attempts"] == 2
    # reproduce ne doit être appelé qu'une fois (le retry reboucle sur analyze, pas reproduce)
    reproduce_calls = [c for c in llm.calls if "Reproduis le bug" in c]
    assert len(reproduce_calls) == 1
