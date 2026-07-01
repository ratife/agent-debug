# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
uv sync                       # install/update dependencies (uv-managed venv in .venv/)
uv run debug-agent-gui         # launch the PySide6 desktop app
uv run debug-agent <project_path> "<bug report>" [--max-attempts N] [--dry-run]  # CLI entry point
uv run pytest                  # run the unit test suite
uv run pytest tests/domain/test_guardrails.py::test_resolve_within_root_blocks_escape  # single test
```

`DEEPSEEK_API_KEY` must be set in the environment (or passed via `AgentConfig.deepseek_api_key`) for real runs — DeepSeek (`deepseek-chat`) is the default LLM provider. `AgentConfig` (domain) itself does NOT validate any API key; the check lives in the chosen infra adapter's `__init__` (`infrastructure/llm/deepseek_llm.py`'s `DeepSeekLLM` or `infrastructure/llm/anthropic_llm.py`'s `AnthropicLLM`), which raises `ValueError` if its key is missing. This split is deliberate (see Architecture below): domain config shouldn't know which adapter will consume it. Model defaults to `deepseek-chat`, overridable via `DEBUG_AGENT_MODEL`; provider selectable via `DEBUG_AGENT_LLM_PROVIDER` (`deepseek` | `anthropic`), dispatched in `bootstrap._build_llm`.

`tests/fixtures/buggy_project/` is a deliberately-broken sample project (an off-by-one-style bug in `calc.add`) used as the end-to-end scenario for the agent itself. It is excluded from pytest collection via `norecursedirs` in `pyproject.toml` — its failing test is bait for the agent to fix, not a bug in this repo.

## Architecture

This implements the spec in `spec-agent-debug.md` (kept for historical design rationale — read it for the *why* behind node boundaries and the retry topology) as a **Clean Architecture**: dependencies only point inward, toward `domain/`.

```
src/debug_agent/
├── domain/            # entities, ports (interfaces), pure guardrail rules — zero third-party imports
├── application/use_cases/  # per-step business logic (prompts, parsing, retry policy) — pure functions, no framework imports
├── infrastructure/     # concrete port implementations
│   ├── llm/              # DeepSeekLLM / AnthropicLLM (LLMPort) — the ONLY place LangChain message/tool-calling types appear
│   ├── filesystem/       # SandboxedFileSystem (FileSystemPort) — real I/O
│   ├── terminal/         # SubprocessTerminal (TerminalPort) — real subprocess execution
│   ├── orchestration/    # langgraph_workflow.py — the ONLY place LangGraph appears
│   └── persistence/      # SQLite checkpointer wrapper
├── presentation/        # CLI (cli.py) and desktop UI (desktop/) — depend only on bootstrap.py
└── bootstrap.py          # composition root: wires config + adapters + graph into one run_debug_session() facade
```

Dependency rule in practice: `domain` imports nothing from this project; `application` imports only `domain`; `infrastructure` implements `domain.ports` and may import any framework; `presentation` and `bootstrap.py` are the only modules allowed to import concrete `infrastructure` classes directly.

### Where things live

- **`domain/entities.py`** — `DebugSession`, `Attempt`, `SessionStatus` enum. Plain dataclasses, no LangGraph `TypedDict`/reducers — those are an orchestration detail confined to infra.
- **`domain/ports.py`** — `FileSystemPort`, `TerminalPort`, `LLMPort` abstract classes, plus the `ProgressReporter`/`SensitiveWriteApprover` callback types. `LLMPort.run_agentic_task(instruction, tool_names)` is the single method the application layer needs — it doesn't know or care that the implementation is Claude via LangChain.
- **`domain/guardrails.py`** — pure, I/O-free: `resolve_within_root` (path escape check), `is_sensitive` (fnmatch against sensitive patterns), `validate_command` (allow-list + denied git subcommands). Used by both infra adapters and directly testable without touching the filesystem.
- **`domain/config.py`** — `AgentConfig` dataclass. Only validates `project_path` exists; does NOT validate any LLM API key (see Commands section above for why). Holds `llm_provider` (`"deepseek"` default) and both `deepseek_api_key`/`anthropic_api_key` fields side by side — harmless to keep both since only the selected adapter's key is ever checked.
- **`application/use_cases/run_debug_session.py`** — one pure function per node's business logic: `explore_instruction`/`parse_relevant_files`, `analyze_instruction`/`parse_hypothesis`, `propose_fix_instruction`/`parse_patch_target_files`, `verify_instruction`/`parse_verify_success`, `next_status` (the retry/escalate decision), `escalation_summary`. `SYSTEM_PROMPT` also lives here — it's business content, not a framework detail. None of this imports LangChain/LangGraph/PySide6, so it's testable with plain string fixtures (see `tests/application/`).
- **`infrastructure/llm/tool_registry.py`** — translates `FileSystemPort`/`TerminalPort` methods into LangChain `@tool`-decorated functions. **`tool_calling_llm.py`**'s `ToolCallingLLM` is the shared, provider-agnostic implementation of `LLMPort`: it owns the manual tool-call loop (bind tools → invoke → execute → feed results back) and the per-session message history, given any LangChain `BaseChatModel`. **`deepseek_llm.py`**'s `DeepSeekLLM` and **`anthropic_llm.py`**'s `AnthropicLLM` are thin subclasses that just construct the right `BaseChatModel` (`ChatOpenAI` pointed at DeepSeek's OpenAI-compatible endpoint, vs `ChatAnthropic`) after checking their own API key, then delegate to `ToolCallingLLM.__init__`. Conversation continuity across nodes is an infra concern (kept in the `ToolCallingLLM` instance), it never leaks into `domain.entities.DebugSession`. Adding a new provider means one more thin subclass here, nothing else changes.
- **`infrastructure/orchestration/langgraph_workflow.py`** — `GraphState` TypedDict (mirrors `DebugSession` fields, `attempt_history` stored as `list[dict]` for checkpoint serializability) and `build_graph(llm, on_progress, checkpointer)`. Each node function is a thin adapter: build instruction via `application/`, call `llm.run_agentic_task(...)` with a **least-privilege tool_names subset** (e.g. `propose_fix` only gets `read_file`/`search_codebase`, `apply_fix` only gets `write_file`/`read_file`), then parse the result via `application/`. The retry loop is a conditional edge out of `decide`: success → `report_success`, failure with attempts remaining → back to `analyze` (not `reproduce` — the repro output is reused across attempts), failure at `max_attempts` → `escalate_to_human`.
- **`infrastructure/filesystem/sandboxed_filesystem.py`** / **`infrastructure/terminal/subprocess_terminal.py`** — real I/O implementations of the ports, delegating validation to `domain.guardrails`.
- **`bootstrap.py`** — `run_debug_session(config, bug_report, on_progress, on_sensitive_write, thread_id)` constructs the concrete adapters, builds the graph, and invokes it. `_build_llm` is the provider factory (`_LLM_PROVIDERS = {"deepseek": DeepSeekLLM, "anthropic": AnthropicLLM}`, keyed by `config.llm_provider`) — this is the only place that dispatches on provider name. This is the single function both `presentation/cli.py` and `presentation/desktop/worker.py` call — neither presentation module imports `infrastructure/` directly.
- **`presentation/desktop/`** — PySide6 desktop app. `worker.py`'s `DebugWorker` (QThread) runs `bootstrap.run_debug_session` off the UI thread; the sensitive-file-write confirmation is bridged across threads via a Qt signal (`sensitive_write_needed`) paired with a `threading.Event` — the worker thread blocks on the event while the main/UI thread shows a `QMessageBox` and then calls `provide_sensitive_answer()` to unblock it. `main_window.py` has three tabs (execution log / proposed patch / final summary) fed by the `progress` signal.

### Key invariants to preserve

- Don't let `infrastructure/orchestration/langgraph_workflow.py` grow business logic (prompt wording, parsing rules, retry policy) — that belongs in `application/use_cases/`. The node functions should stay thin glue.
- Don't let LangChain message types (`HumanMessage`, `ToolMessage`, etc.) or LangGraph `StateGraph`/`TypedDict` leak outside `infrastructure/`. `domain/` and `application/` must stay importable without `langchain`/`langgraph` installed, in principle.
- `on_sensitive_write` and `on_progress` callbacks must stay synchronous and thread-safe from the caller's perspective — the GUI relies on being able to block the worker thread on them without deadlocking the UI.
- Any new node that writes files should go through the existing `write_file` tool (which already enforces the sensitive-file gate via `SandboxedFileSystem`), not bypass it.
- `tests/infrastructure/test_langgraph_workflow.py`'s `ScriptedLLM` is the pattern for testing graph wiring/retry/escalation without a real API key — extend it rather than hitting the real Anthropic API in tests.

### Out of scope (v1, per spec §3)

No autonomous git commit/push, no production deployment, no large-scale refactoring unrelated to the reported bug, no uncontrolled network access.
