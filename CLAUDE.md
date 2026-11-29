# CLAUDE.md

## Project
CSS113 project: a command-line food-delivery route planner. It reads an undirected weighted graph and runs DFS, BFS, Dijkstra, Prim, and Kruskal, all hand-written (list as stack, deque as queue, heapq as priority queue, own Union-Find).

## Tech stack
- Python 3.8+ (tested on 3.12). Standard library only (collections, heapq, os, sys, glob). No dependencies to install.
- Only `report/build_report.py` (PDF regeneration) needs `weasyprint`.
- Virtualenv in `.venv/` (do not edit or search inside it).

## Layout
- `src/input_loader.py`: reads and validates graph files
- `src/algorithms.py`: DFS, BFS, Dijkstra, Prim, Kruskal, Union-Find
- `src/main.py`: menu, commands, output
- `tests/`: `test1-test11` data files and `run_tests.py` (test runner)
- `report/`: PDF report and its builder
- `work_log.md`: task split and AI usage log

## Commands
- Run: `python3 src/main.py [tests/test1.txt]`
- Tests: `python3 tests/run_tests.py`

## Conventions
- Keep to the standard library; do not add dependencies without asking.
- Thai is the primary language of the CSS113 website UI: navigation, buttons, labels, explanations, validation messages, and error messages. Keep standard English algorithm and technical terms (DFS, BFS, Dijkstra, Prim, Kruskal, Vertex, Edge, Weight, Shortest Path, Minimum Spanning Tree (MST), Queue, Stack, Priority Queue) as they are.
- The CLI (`src/`) and project docs (README, work log, report) stay in Thai; match the existing language there.

## Model & Agent Governance

Sub-agents live in `.claude/agents/`: `fast-explorer` (haiku), `code-builder` (sonnet), `deep-architect` (opus).

- **Model Selection & Confirmation:** Before starting any non-trivial task, briefly state which model/agent tier fits best and confirm if a model switch is needed.
- **Delegation by Model Tier:**
  - Delegate all heavy codebase searches, log reading, and git diff checks to `fast-explorer` (`haiku`).
  - Delegate approved implementation work to `code-builder` (`sonnet`).
  - Delegate complex system architecture, schema changes, security reviews, or multi-file root-cause debugging to `deep-architect` (`opus`) or Plan Mode (`opusplan`).
- **Downward Trigger (Opus -> Sonnet):** When currently on Opus and the next step is mechanical implementation, styling, or multi-file batch edits, pause and output: `"Suitable for Sonnet: Consider /model sonnet"`
- **Upward Trigger (Sonnet -> Opus/Plan Mode):** When currently on Sonnet outside Plan Mode and the user requests high-stakes architecture, complex database/API changes, security audits, or deep multi-file debugging, pause and output: `"This task is highly complex: consider entering Plan Mode (Shift+Tab) or using /model opus."` (skip for small fixes, when already on Opus/Plan Mode, or if declined once).
- **Context Hygiene & Token Warning:** Warn the user when session context approaches 150,000–200,000 tokens so they can summarize a handoff and run `/clear`. Remind the user to run `/clear` after completing each discrete subtask.
