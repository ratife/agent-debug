"""LangGraph est ici un détail d'infrastructure : il orchestre (edges, retry,
checkpointing) en délégant toute la logique métier à la couche application
(`debug_agent.application.use_cases.run_debug_session`) et l'exécution réelle
au LLMPort injecté (spec §4.3)."""

from __future__ import annotations

from typing import Optional, TypedDict

from langgraph.graph import END, StateGraph

from debug_agent.application.use_cases import run_debug_session as uc
from debug_agent.domain.entities import Attempt, SessionStatus
from debug_agent.domain.ports import LLMPort, ProgressReporter

_DECIDE_LABELS = {
    SessionStatus.FIXED.value: "succès -> report_success",
    SessionStatus.NEEDS_HUMAN.value: "limite de tentatives atteinte -> escalade humaine",
    SessionStatus.IN_PROGRESS.value: "échec -> nouvelle tentative (analyze)",
}


class GraphState(TypedDict):
    bug_report: str
    project_path: str
    relevant_files: list[str]
    reproduction_output: Optional[str]
    hypothesis: Optional[str]
    proposed_patch: Optional[str]
    patch_target_files: list[str]
    test_result: Optional[str]
    attempts: int
    max_attempts: int
    attempt_history: list[dict]
    status: str
    summary: Optional[str]


def initial_state(bug_report: str, project_path: str, max_attempts: int) -> GraphState:
    return {
        "bug_report": bug_report,
        "project_path": project_path,
        "relevant_files": [],
        "reproduction_output": None,
        "hypothesis": None,
        "proposed_patch": None,
        "patch_target_files": [],
        "test_result": None,
        "attempts": 0,
        "max_attempts": max_attempts,
        "attempt_history": [],
        "status": SessionStatus.IN_PROGRESS.value,
        "summary": None,
    }


def _route_after_decide(state: GraphState) -> str:
    if state["status"] == SessionStatus.FIXED.value:
        return "report_success"
    if state["status"] == SessionStatus.NEEDS_HUMAN.value:
        return "escalate_to_human"
    return "analyze"


def make_nodes(llm: LLMPort, on_progress: Optional[ProgressReporter] = None) -> dict:
    def _notify(node: str, detail: str = "") -> None:
        if on_progress:
            on_progress(node, detail)

    def intake(state: GraphState) -> dict:
        _notify("intake", state["bug_report"])
        return {
            "attempts": 0,
            "attempt_history": [],
            "status": SessionStatus.IN_PROGRESS.value,
            "relevant_files": [],
            "patch_target_files": [],
        }

    def explore_codebase(state: GraphState) -> dict:
        _notify("explore_codebase")
        text = llm.run_agentic_task(
            instruction=uc.explore_instruction(), tool_names=["list_directory", "search_codebase"]
        )
        return {"relevant_files": uc.parse_relevant_files(text)}

    def reproduce(state: GraphState) -> dict:
        _notify("reproduce")
        text = llm.run_agentic_task(
            instruction=uc.reproduce_instruction(),
            tool_names=["read_file", "list_directory", "search_codebase", "run_terminal_command"],
        )
        return {"reproduction_output": text}

    def analyze(state: GraphState) -> dict:
        _notify("analyze", f"tentative {state['attempts'] + 1}/{state['max_attempts']}")
        history = [Attempt(**a) for a in state["attempt_history"]]
        text = llm.run_agentic_task(
            instruction=uc.analyze_instruction(history),
            tool_names=["read_file", "search_codebase", "list_directory", "get_git_diff"],
        )
        return {"hypothesis": uc.parse_hypothesis(text)}

    def propose_fix(state: GraphState) -> dict:
        _notify("propose_fix")
        text = llm.run_agentic_task(
            instruction=uc.propose_fix_instruction(state["hypothesis"] or ""),
            tool_names=["read_file", "search_codebase"],
        )
        return {"proposed_patch": text, "patch_target_files": uc.parse_patch_target_files(text)}

    def apply_fix(state: GraphState) -> dict:
        _notify("apply_fix", ", ".join(state["patch_target_files"]) or "(fichiers non listés)")
        llm.run_agentic_task(
            instruction=uc.apply_fix_instruction(state["proposed_patch"] or ""),
            tool_names=["write_file", "read_file"],
        )
        return {}

    def verify(state: GraphState) -> dict:
        _notify("verify")
        text = llm.run_agentic_task(
            instruction=uc.verify_instruction(), tool_names=["run_terminal_command", "read_file"]
        )
        succeeded = uc.parse_verify_success(text)
        attempt = uc.build_attempt(state["hypothesis"], state["proposed_patch"], text, succeeded)
        status = SessionStatus.FIXED if succeeded else SessionStatus.IN_PROGRESS
        return {
            "test_result": text,
            "attempts": state["attempts"] + 1,
            "attempt_history": [*state["attempt_history"], vars(attempt)],
            "status": status.value,
        }

    def decide(state: GraphState) -> dict:
        status = uc.next_status(
            state["attempts"], state["max_attempts"], state["status"] == SessionStatus.FIXED.value
        )
        _notify("decide", _DECIDE_LABELS[status.value])
        return {"status": status.value}

    def report_success(state: GraphState) -> dict:
        _notify("report_success")
        summary = llm.run_agentic_task(instruction=uc.summary_instruction(), tool_names=[])
        return {"summary": summary}

    def escalate_to_human(state: GraphState) -> dict:
        _notify("escalate_to_human")
        summary = uc.escalation_summary(
            state["attempts"], state["max_attempts"], state["hypothesis"], state["test_result"]
        )
        return {"summary": summary, "status": SessionStatus.NEEDS_HUMAN.value}

    return {
        "intake": intake,
        "explore_codebase": explore_codebase,
        "reproduce": reproduce,
        "analyze": analyze,
        "propose_fix": propose_fix,
        "apply_fix": apply_fix,
        "verify": verify,
        "decide": decide,
        "report_success": report_success,
        "escalate_to_human": escalate_to_human,
    }


def build_graph(llm: LLMPort, on_progress: Optional[ProgressReporter] = None, checkpointer=None):
    nodes = make_nodes(llm, on_progress)

    graph = StateGraph(GraphState)
    for name, fn in nodes.items():
        graph.add_node(name, fn)

    graph.set_entry_point("intake")
    graph.add_edge("intake", "explore_codebase")
    graph.add_edge("explore_codebase", "reproduce")
    graph.add_edge("reproduce", "analyze")
    graph.add_edge("analyze", "propose_fix")
    graph.add_edge("propose_fix", "apply_fix")
    graph.add_edge("apply_fix", "verify")
    graph.add_edge("verify", "decide")
    graph.add_conditional_edges(
        "decide",
        _route_after_decide,
        {"analyze": "analyze", "report_success": "report_success", "escalate_to_human": "escalate_to_human"},
    )
    graph.add_edge("report_success", END)
    graph.add_edge("escalate_to_human", END)

    return graph.compile(checkpointer=checkpointer)
