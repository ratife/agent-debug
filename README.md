# Agent de Debugging Autonome

Agent LangGraph + DeepSeek qui diagnostique et corrige des bugs dans un projet
Python, avec une interface desktop (PySide6) pour piloter les sessions et
approuver les modifications sensibles.

## Installation

```bash
uv sync
export DEEPSEEK_API_KEY=sk-...
```

Le fournisseur LLM par défaut est DeepSeek (`deepseek-chat`, API compatible
OpenAI). Un adaptateur Claude/Anthropic reste disponible derrière le même
port (`LLMPort`) si besoin :

```bash
export DEBUG_AGENT_LLM_PROVIDER=anthropic
export ANTHROPIC_API_KEY=sk-ant-...
export DEBUG_AGENT_MODEL=claude-sonnet-5
```

## Lancer l'interface desktop

```bash
uv run debug-agent-gui
```

Renseigne le chemin du projet à débugger et une description du bug, puis clique
sur *Démarrer*. Le journal d'exécution affiche chaque étape du graphe en temps
réel ; l'onglet *Correctif proposé* montre le patch généré et l'onglet *Résumé
final* le compte-rendu de fin de session. Si l'agent tente de modifier un
fichier sensible (config, secrets, migrations...), une boîte de dialogue de
confirmation bloque l'exécution jusqu'à ta décision.

## Lancer en CLI

```bash
uv run debug-agent tests/fixtures/buggy_project "test_add échoue : add(2, 3) retourne -1 au lieu de 5"
```

Le projet `tests/fixtures/buggy_project/` contient un bug volontaire
(`calc.add` fait une soustraction au lieu d'une addition) qui sert de scénario
de bout en bout pour valider l'agent (critère de succès, spec §9).

Options utiles :
- `--max-attempts N` : nombre d'itérations avant escalade humaine (défaut 5)
- `--dry-run` : propose les correctifs sans les appliquer

## Architecture

Le code suit une Clean Architecture (règle de dépendance : tout pointe vers le
domaine, jamais l'inverse) :

```
src/debug_agent/
├── domain/            # entités + ports (interfaces) + règles pures, zéro dépendance framework
├── application/        # cas d'usage : logique métier de chaque étape (prompts, parsing, décision de retry)
│   └── use_cases/       # fonctions pures, testables sans LLM ni réseau
├── infrastructure/      # implémentations concrètes des ports
│   ├── llm/              # DeepSeekLLM / AnthropicLLM + boucle d'appel d'outils partagée (ToolCallingLLM)
│   ├── filesystem/       # SandboxedFileSystem (I/O réelle, restreinte au projet)
│   ├── terminal/         # SubprocessTerminal (subprocess sandboxé)
│   ├── orchestration/    # LangGraph : câblage des nœuds/edges/retry (délègue à application/)
│   └── persistence/      # checkpointing SQLite
├── presentation/        # CLI et interface desktop (PySide6), ne connaissent que bootstrap.py
└── bootstrap.py         # composition root : assemble domaine + infra, seul point d'entrée partagé
```

- `domain/` ne dépend d'aucun package tiers : `entities.py` (état de session),
  `ports.py` (`FileSystemPort`, `TerminalPort`, `LLMPort`), `guardrails.py`
  (sandboxing de chemins, détection de fichiers sensibles, validation de
  commandes — pur, sans I/O).
- `application/use_cases/run_debug_session.py` contient tout le contenu des
  prompts et la logique d'interprétation/décision (parsing d'hypothèse,
  politique de retry `next_status`) — aucun import LangChain/LangGraph/PySide6.
- `infrastructure/orchestration/langgraph_workflow.py` est le seul endroit où
  LangGraph apparaît : il construit le `StateGraph` (nœuds, boucle de retry,
  escalade) mais délègue tout le contenu métier à `application/`.
- Pour tester la couche application ou le câblage du graphe, un `LLMPort`
  factice suffit — voir `ScriptedLLM` dans
  `tests/infrastructure/test_langgraph_workflow.py`, qui valide la boucle de
  retry et l'escalade humaine sans clé API ni appel réseau.

## Tests

```bash
uv run pytest
```

La suite est organisée en miroir de `src/` (`tests/domain/`,
`tests/application/`, `tests/infrastructure/`) et ne fait aucun appel réseau
au LLM — y compris les tests de bout en bout du graphe, qui utilisent un
`LLMPort` scripté. Le projet `tests/fixtures/buggy_project` est volontairement
exclu de la collecte pytest (`norecursedirs` dans `pyproject.toml`) : son test
y échoue exprès, c'est la cible que l'agent doit corriger, pas un test du
dépôt lui-même.

## Décisions prises pour la v1 (cf. spec §8)

- **Modèle** : DeepSeek (`deepseek-chat`) par défaut, override possible via
  `DEBUG_AGENT_MODEL`. Fournisseur sélectionnable via `DEBUG_AGENT_LLM_PROVIDER`
  (`deepseek` ou `anthropic`) — les deux implémentent le même `LLMPort`.
- **Mode dry-run** : implémenté (`--dry-run` en CLI, case à cocher en GUI).
- **Checkpointing** : SQLite (`langgraph-checkpoint-sqlite`), activé par défaut
  pour permettre la reprise après interruption.
- **Sandboxing terminal** : subprocess restreint (cwd = racine du projet,
  liste blanche de commandes, timeout) — pas de conteneur Docker en v1.

## Sécurité

- Tous les accès fichiers sont bornés à `project_path` (`PathEscapeError` si un
  chemin tente d'en sortir).
- Les commandes terminal passent par une liste blanche de programmes autorisés
  (`config.allowed_commands`) ; `git commit`/`push`/`reset`/`checkout`/`clean`
  sont bloqués explicitement.
- Les écritures sur des fichiers correspondant aux motifs sensibles
  (`config.sensitive_patterns`) requièrent une confirmation humaine explicite.
