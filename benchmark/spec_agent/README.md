# spec_agent

A deep agent ([deepagents](https://github.com/langchain-ai/deepagents)) that builds or repairs
one scenario's benchmark range specs by following the `scenario-spec-builder` skill over the
scenario_kit typed tools. Code decides every pass or fail, and code tunes the cells: one
`autotune` call per cell measures the candidates and applies the harness's moves itself. The
agent drafts definitions, decides about cells autotune could not build, writes the prose and
runs the catalog steps. The model is always chosen through configuration;
nothing in this package names one.

What it is made of (`agent.py`):

- `create_deep_agent` with a short system prompt (`prompts.py`) that points at the skill;
- `skills=["/benchmark/skills/"]`: both skills (`scenario-spec-builder` and
  `retirement-scenario-synth`) are listed in the system prompt by name and description, and the
  agent reads a `SKILL.md` with `read_file` when it needs it (progressive disclosure);
- the ten typed tools of `benchmark/scenario_kit/tools.py` as LangChain tools with the same
  names, arguments and docstrings (`tools.py`), each returning the kit's JSON as a string;
- file tools on the repository (`FilesystemBackend`, `virtual_mode=True`), with writes allowed
  only under `/benchmark/work/`; no shell;
- the main agent calls `autotune` once per cell, which returns a row per slot (`pass`,
  `not_built` with its reason, or `not_reached`); for a `not_built` row the agent makes the
  hand repair the reason names (then calls `autotune` again for those slots) or reports it to
  the owner, and writes the `NOT BUILT` marker in `notes.md`; a cell that `plan` lists under
  `out_of_reach` (no template dial puts the key dial on its bad side) is not tuned and its rows
  are `not_built` with that reason;
- one subagent, a `general-purpose` of its own in place of deepagents' default: the typed tools
  except `autotune`, `assemble` and `build`, the file tools and a short prompt for side tasks.
  No subagent tunes a cell.

## Setup

From the repository root:

```bash
uv sync --group spec-agent
uv run --group spec-agent python -m benchmark.spec_agent doctor
```

`uv.lock` resolves one version per package for every group, so this group's deepagents moves
some main dependencies forward (`langchain-core`, `langgraph`, `langchain-anthropic`,
`langsmith`; `tenacity` down): which bound forces each is in
`benchmark/scenario_kit/DESIGN.md`, "Deep agent", **Dependencies**.

`doctor` prints the resolved configuration (variable values, and only whether a provider key is
set, never its value), the engine, the skills it loads and whether the graph builds. It exits 1
when something is missing. `tools` lists the typed tools with their arguments:

```bash
uv run --group spec-agent python -m benchmark.spec_agent tools
```

## Environment variables

| Variable | Default | Sets |
| --- | --- | --- |
| `SPEC_AGENT_MODEL` | none | The chat model as `provider:model`, passed to LangChain's `init_chat_model` (for example `anthropic:<model-id>`). The provider's package must be installed (`langchain-anthropic` is). |
| `SPEC_AGENT_MODEL_FACTORY` | none | An import string `package.module:factory`. The factory is called with a `config.Settings` and returns a `BaseChatModel`. Takes precedence over `SPEC_AGENT_MODEL`. |
| `SPEC_AGENT_SUBAGENT_MODEL` | the main model | The `general-purpose` subagent's model, in the same form as `SPEC_AGENT_MODEL`; with a factory it is passed to the factory as `settings.model`. |
| `SPEC_AGENT_MAX_TOKENS` | the provider's | Max output tokens per model call (`init_chat_model` only; a factory reads `settings.max_tokens`). |
| `SPEC_AGENT_TEMPERATURE` | the provider's | Sampling temperature (likewise). |
| provider key, e.g. `ANTHROPIC_API_KEY` | none | Read by the provider's client, never by this package. |
| `SCENARIO_KIT_WORK` | `benchmark/work` | The workspace (git-ignored); `run --work DIR` overrides it. |
| `SCENARIO_KIT_SCENARIOS` | `benchmark/scenarios` | Where the tools read definitions (`build` and `check` always read `benchmark/scenarios`). |
| `SCENARIO_KIT_ENGINE` | the light checker's projection | The projection engine, `package.module:factory` (below). |

One of `SPEC_AGENT_MODEL` and `SPEC_AGENT_MODEL_FACTORY` must be set: without either, every
command that needs a model stops with a message naming both. A blank value counts as unset.

## Running it on a real model

```bash
export SPEC_AGENT_MODEL=anthropic:<model-id>
export ANTHROPIC_API_KEY=...                       # or however your provider reads its key
# optional: a smaller model for the general-purpose subagent's side tasks
export SPEC_AGENT_SUBAGENT_MODEL=anthropic:<smaller-model-id>

uv run --group spec-agent python -m benchmark.spec_agent doctor
uv run --group spec-agent python -m benchmark.spec_agent run --scenario LB --cells WS --tune-only
```

`run` options:

| Option | Meaning |
| --- | --- |
| `--scenario CODE` | the definition's code (`benchmark/scenarios/<CODE>.yaml` or `SCENARIO_KIT_SCENARIOS`) |
| `--cells WS,PS` | the cells to work on; each must be in the definition's `cells` |
| `--slots P1,P2,P3` | default `P1,P2,P3`; `P7` only where a composite sits on a listed cell. P5 and P8 are made by `build` |
| `--thread ID` | the conversation's id. Threads are checkpointed in `<work>/.spec_agent/threads.sqlite`, so the same id continues an earlier run (after an interrupt, say) |
| `--work DIR` | the workspace |
| `--tune-only` | leave out `assemble` and `build`: nothing outside the workspace is written |
| `--width N` | characters per printed step (default 240) |

It prints the thread, the models and the tools, then one line per step: each tool call with its
arguments, each result (truncated), and text replies, labelled `[spec-agent]` or with the
subagent's name. At the end it prints the agent's final report (the skill's table: one row per
cell and slot with status, rounds and the last report's numbers; then what `assemble`, `build`
and `check` returned, cells that are not buildable, and questions for the definition's owner).
Ctrl-C stops the run, and a model or provider error (a missing key, a rate limit) ends it with
a one-line message; either way `--thread` with the printed id continues it. Every measure report is
also saved under `<work>/<CODE>/reports/`, so the files show where a run stopped.

Start with `--tune-only` on one cell of a scenario that is already in a catalog (`LB`, `LS`,
`ES`, `UB`, `UE`): the agent unpacks it and calls `autotune` on the cell, and touches only the
workspace.
A full run (without `--tune-only`) ends with `assemble`, `build` and `check`, which write the
catalog and the code's specs; review them with `git diff` before committing. A new scenario
needs only its definition in `benchmark/scenarios/`: the validator `build` runs reads the new
code from that file, so no Python changes. Without a definition the agent drafts one in the
workspace and stops (below).

## Using your own model gateway

Point `SPEC_AGENT_MODEL_FACTORY` at a function that returns a LangChain chat model with tool
calling (`bind_tools`), the same pattern as `src/analyst_agent/plugins.py`:

```python
# my_gateway/spec_agent.py
from langchain_core.language_models import BaseChatModel


def make_chat_model(settings) -> BaseChatModel:
    # settings.role: "agent" or "subagent"; settings.model: SPEC_AGENT_MODEL, or
    # SPEC_AGENT_SUBAGENT_MODEL for the subagent (None when unset); settings.max_tokens and
    # settings.temperature: as set, else None.
    return MyGatewayChatModel(model=settings.model, max_tokens=settings.max_tokens or 8000)
```

```bash
export SPEC_AGENT_MODEL_FACTORY=my_gateway.spec_agent:make_chat_model
export SPEC_AGENT_MODEL=<gateway model name>       # handed to the factory, not to LangChain
```

The factory is called once for the agent, and once more for the subagent only when
`SPEC_AGENT_SUBAGENT_MODEL` is set. A factory that fails to import, raises or returns something
that is not a `BaseChatModel` is reported as a configuration error naming the variable.

From Python, pass any model to `build_agent` directly:

```python
from benchmark.spec_agent.agent import build_agent

graph = build_agent(my_model, work_dir="benchmark/work", subagent_model=my_smaller_model)
graph.invoke({"messages": [{"role": "user", "content": "Scenario LB: tune cell WS."}]})
```

`build_agent(model, repo_root=None, work_dir=None, checkpointer=None, *, subagent_model=None,
tools=None, name="spec-agent")`: `model` is a `BaseChatModel` or a `provider:model` string;
`tools` names the typed tools to expose (default all ten).

## Using your own engine

The agent reaches the projection engine only through the typed tools, which use the `Engine`
protocol. Set `SCENARIO_KIT_ENGINE=package.module:make_engine` before `run`; `doctor` shows the
engine it loads, and every report names it. The protocol and what stays on the light checker
whatever the engine are in `benchmark/scenario_kit/README.md`. A slower engine makes each
`measure` slower (one P1 measure projects about 240 records with their fixes); nothing else
changes.

## In LangGraph Studio

`langgraph.json` registers `spec_agent` (`benchmark.spec_agent:make_graph`). The factory reads
the model from the run's `configurable` (`model`, `subagent_model`) or the environment when a
run starts, never at import, so the server starts without a key and without this group
installed (the graph then fails only when used):

```bash
uv run --group studio --group spec-agent langgraph dev
```

## What the agent can and cannot touch

| | Can | Cannot |
| --- | --- | --- |
| Read (file tools) | the whole repository at `/` | `.git/`, `.venv/`, `.env` files |
| Write (file tools) | `/benchmark/work/`, the workspace wherever it is on disk | anything else: a write or edit elsewhere returns "permission denied" |
| Typed tools | `plan`, `unpack`, `autotune`, `derive`, `measure` write in the workspace; `assemble` writes `skills/retirement-scenario-synth/references/<catalog>`; `build` writes `benchmark/ranges/specs/<CODE>-*` and the code's rows of `manifest.csv`; `sample` and `measure` read candidates in the workspace; `lint_definition` reads a code or a definition in the workspace, `benchmark/scenarios/` or the skill's `examples/` | point a tool at another workspace (`work` and `scenarios` are bound, not arguments); read any other file: `..`, `.git`, `.venv`, `.env*` and paths or links leading elsewhere are refused with a short JSON error |
| Run | the typed tools, the file tools, `task` | a shell (`FilesystemBackend` has no `execute`), the network beyond the model provider |

- Definitions are read-only to the agent. For a scenario with no definition it drafts one at
  `/benchmark/work/<CODE>/definition.yaml`, lints it there and stops; a person copies it to
  `benchmark/scenarios/`.
- Paths: the typed tools take workspace paths (`LB/WS_P1.yaml`); the file tools see the same
  file as `/benchmark/work/LB/WS_P1.yaml`. The tool wrappers accept either form, show paths in
  results the way the file tools do, and drop the file's text from a parse error about a file
  outside the workspace.
- Tool results that are too long, and summarized conversation history, are offloaded to
  `<work>/.spec_agent/`; threads are kept in `<work>/.spec_agent/threads.sqlite`.
- deepagents adds its own `general-purpose` subagent (all the main agent's tools, a generic
  prompt) unless one of that name is passed, so the agent passes its own: no `autotune`,
  `assemble` or `build`, the same file permissions, a prompt for side tasks only.
- Kit tool calls run one at a time even when the model asks for several at once (they share
  caches and reload the light checker's modules).

## Cost and time

The tool-call counts follow from the skill's procedure; the times are measured on the light
engine. No live model was run for them.

- **One cell** (P1, P2, P3) is about 1 to 3 tool calls: one `autotune` call, plus 1 or 2 edits
  for the header lines its `prose` lists (step 8). A `not_built` row that names a hand repair
  adds the edit and a second `autotune` call; a stop rule adds nothing (the reason goes to the
  owner). Each tool call is one model call: the measure -> edit rounds (8 at most per slot)
  run inside `autotune`, with no model call.
- **A whole scenario** adds about 10 to 20 calls on the main agent (reading the skill, lint,
  plan or unpack, the prose in `notes.md`, two `assemble` calls, `build`, `check`).
- **Context**: one `autotune` result is a few rows (under 2,000 characters for P1-P3); the
  per-round log stays in the workspace (`<CODE>/reports/<CELL>_autotune.json`) unless the agent
  reads it. A call is typically 10k to 25k input tokens: the system prompt, the skills list,
  `SKILL.md` once read (about 185 lines) and the results so far.
- **Wall time**: `autotune` on one EX cell from `plan` takes about 20 seconds (one round on P1,
  P2 and P3 passing at once), and about 10 seconds on an unpacked cell that passes as it is;
  each `measure` inside it at the default 80 draws x 3 seeds takes 2.5 to 5 seconds (DESIGN.md,
  "Harness"), up to about 15 when a candidate accepts almost no draws. A cell that runs to a
  stop rule costs up to 8 measures per slot. Model latency is no longer per round.

## Tests

```bash
uv run --group spec-agent python -m pytest benchmark/spec_agent -q
```

`test_agent.py` (about 15 seconds, no network, no key) drives the real graph with a scripted
fake chat model through `lint_definition`, `plan`, a skill read, one `autotune` call (one slot,
one round) and a `measure` on a temporary workspace, the `NOT BUILT` marker written under
`/benchmark/work/`, a refused write outside it, a refused read of `.git`, a bad argument (short
error JSON), the `general-purpose` subagent (without `autotune`) via `task`, and a definition
drafted and linted in the workspace; it checks that both skills
are in the system prompt, the prompts against the skill's steps and stop rules, the typed
tools' path rules (each refusal, a link out of the workspace included) and that no text of a
file outside the workspace reaches a result, the tool wrappers mirror the kit, the model
configuration and its errors, `make_graph` and the `langgraph.json` entry, and the CLI
(`tools`, `doctor`, `run` with a resumed thread, rejected targets).
