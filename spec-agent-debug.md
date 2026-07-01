# Spécification — Agent de Debugging Autonome (Python + LangGraph)

## 1. Contexte et objectif

Je souhaite créer un agent personnel de développement dont le rôle est **de diagnostiquer et corriger des bugs** dans mes projets de code. L'agent doit être capable de comprendre un problème (message d'erreur, comportement inattendu, test qui échoue), d'investiguer la codebase, de formuler une hypothèse, de proposer/appliquer un correctif, puis de vérifier que le correctif fonctionne réellement.

**Objectif principal** : réduire le temps que je passe à débugger en déléguant tout le cycle "reproduire → localiser → corriger → vérifier" à un agent autonome, tout en gardant un contrôle humain sur les changements sensibles.

## 2. Stack technique

- **Langage** : Python 3.11+
- **Framework d'orchestration** : LangGraph (StateGraph)
- **LLM** : Claude (via API Anthropic) — modèle à préciser selon coût/latence souhaités
- **Interaction avec le code** : accès direct au système de fichiers local + exécution de commandes terminal (pas d'API Git dans une première version)
- **Gestion de dépendances** : à définir (uv / poetry / pip — proposer uv par défaut pour la rapidité)

## 3. Périmètre fonctionnel

### Ce que l'agent DOIT faire
1. Recevoir un signal de bug : message d'erreur brut, stacktrace, description en langage naturel, ou test qui échoue.
2. Explorer la codebase pour comprendre le contexte (structure du projet, fichiers pertinents, dépendances).
3. Reproduire le bug (exécuter le code / les tests concernés dans le terminal).
4. Analyser les logs, stacktraces et résultats d'exécution pour localiser la cause probable.
5. Formuler une ou plusieurs hypothèses sur l'origine du bug.
6. Proposer un correctif (diff/patch) et l'appliquer sur le système de fichiers.
7. Relancer les tests / la reproduction pour vérifier que le correctif résout le problème sans en créer de nouveaux.
8. Si le correctif échoue, itérer (nouvelle hypothèse) avec une limite de tentatives.
9. Produire un résumé final : cause du bug, correctif appliqué, fichiers modifiés, tests exécutés.

### Ce que l'agent NE DOIT PAS faire (hors périmètre v1)
- Pas de gestion de Pull Request / intégration Git avancée (commit/push automatique) — uniquement modification locale des fichiers.
- Pas de déploiement en production.
- Pas de refactoring large échelle non lié au bug.
- Pas d'accès réseau non contrôlé (sauf si explicitement nécessaire pour reproduire le bug).

## 4. Architecture LangGraph proposée (structure de base)

### 4.1 Schéma d'état (`State`)

```python
from typing import TypedDict, Optional, List
from langgraph.graph.message import add_messages
from typing_extensions import Annotated

class DebugState(TypedDict):
    messages: Annotated[list, add_messages]      # historique de conversation / raisonnement
    bug_report: str                                # description initiale du bug
    project_path: str                              # chemin racine du projet
    relevant_files: List[str]                      # fichiers identifiés comme pertinents
    reproduction_output: Optional[str]              # sortie terminal de la reproduction
    hypothesis: Optional[str]                       # hypothèse courante sur la cause
    proposed_patch: Optional[str]                   # diff proposé
    test_result: Optional[str]                      # résultat des tests après correctif
    attempts: int                                   # compteur d'itérations
    max_attempts: int                               # limite de sécurité
    status: str                                     # "in_progress" | "fixed" | "failed" | "needs_human"
    summary: Optional[str]                          # résumé final
```

### 4.2 Nœuds (nodes) proposés

| Nœud | Rôle |
|---|---|
| `intake` | Parse le signalement du bug, initialise l'état |
| `explore_codebase` | Recherche les fichiers pertinents (grep/glob/lecture de structure) |
| `reproduce` | Exécute la commande/test qui déclenche le bug via le terminal |
| `analyze` | Analyse stacktrace + code source, formule une hypothèse |
| `propose_fix` | Génère un patch/diff basé sur l'hypothèse |
| `apply_fix` | Applique le patch sur les fichiers |
| `verify` | Relance les tests/reproduction pour valider le correctif |
| `decide` | Nœud conditionnel : succès → `report_success`, échec + tentatives restantes → retour à `analyze`, échec + limite atteinte → `escalate_to_human` |
| `report_success` | Génère le résumé final |
| `escalate_to_human` | Arrête l'agent et demande une intervention humaine avec contexte complet |

### 4.3 Flux (graph)

```
intake → explore_codebase → reproduce → analyze → propose_fix → apply_fix → verify → decide
                                  ↑                                              │
                                  └──────────────── (retry si échec) ───────────┘
decide → report_success (fin) | escalate_to_human (fin)
```

- **Boucle de retry** : `decide` renvoie vers `analyze` (pas vers `reproduce`) si le correctif a échoué, avec l'historique des tentatives précédentes dans le state pour éviter de répéter les mêmes hypothèses.
- **Garde-fou** : `attempts >= max_attempts` force le passage à `escalate_to_human`.

## 5. Outils (tools) nécessaires

À exposer au LLM via LangGraph (tool calling) :

- `read_file(path)` — lire un fichier
- `write_file(path, content)` ou `apply_patch(diff)` — modifier un fichier
- `search_codebase(query, path)` — recherche type grep/ripgrep dans le projet
- `list_directory(path)` — lister l'arborescence
- `run_terminal_command(command, cwd)` — exécuter une commande (tests, scripts, etc.)
- `get_git_diff()` — voir les changements courants (lecture seule, pas de commit)

**Sécurité / garde-fous à prévoir** :
- Sandboxing ou restriction du terminal à un répertoire de projet précis.
- Liste blanche/noire de commandes autorisées (éviter `rm -rf`, accès réseau non désiré, etc.).
- Confirmation humaine avant d'appliquer un patch sur des fichiers critiques (ex: fichiers de config, migrations DB) — configurable.
- Timeout sur les commandes terminal pour éviter les blocages.

## 6. Exigences non-fonctionnelles

- **Observabilité** : logger chaque étape du graph (nœud exécuté, décisions prises, commandes lancées) pour pouvoir auditer le raisonnement de l'agent.
- **Reprise possible** : si possible, permettre de sauvegarder/reprendre l'état (checkpointing LangGraph) en cas d'interruption.
- **Limite de coût/tentatives** : `max_attempts` configurable, limite de tokens ou de temps d'exécution.
- **Traçabilité** : conserver un historique des patches appliqués (avant/après) pour rollback manuel si besoin.

## 7. Structure de projet suggérée

```
debug-agent/
├── pyproject.toml
├── src/
│   ├── graph/
│   │   ├── state.py          # définition du State
│   │   ├── nodes.py          # implémentation des nœuds
│   │   └── graph.py          # construction du StateGraph
│   ├── tools/
│   │   ├── filesystem.py     # read/write/search/list
│   │   └── terminal.py       # exécution de commandes
│   ├── config.py             # config (max_attempts, modèle LLM, sandboxing)
│   └── main.py                # point d'entrée CLI
├── tests/
└── README.md
```

## 8. Points ouverts à trancher avec Claude Code

- Quel modèle Claude utiliser (coût vs capacité de raisonnement) ?
- Faut-il un mode "dry-run" (proposer le patch sans l'appliquer) en plus du mode autonome ?
- Faut-il intégrer un checkpointer LangGraph (SQLite/Postgres) dès la v1 ou plus tard ?
- Quel niveau de sandboxing pour l'exécution terminal (subprocess simple vs conteneur Docker) ?

## 9. Critère de succès (v1)

L'agent est considéré fonctionnel si, sur un projet Python de test contenant un bug connu (ex: test unitaire qui échoue), il est capable de :
1. Reproduire l'échec,
2. Identifier le fichier/la ligne fautive,
3. Appliquer un correctif qui fait passer le test,
4. Produire un résumé clair de son intervention,

le tout sans intervention humaine, en moins de `max_attempts` itérations.
