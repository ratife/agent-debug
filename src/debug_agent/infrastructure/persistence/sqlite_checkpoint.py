"""Checkpointing LangGraph : permet de reprendre une session interrompue."""

from __future__ import annotations

from contextlib import contextmanager

from langgraph.checkpoint.sqlite import SqliteSaver


@contextmanager
def sqlite_checkpointer(db_path: str = "debug_agent_checkpoints.sqlite"):
    with SqliteSaver.from_conn_string(db_path) as saver:
        yield saver
