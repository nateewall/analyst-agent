"""A deep agent (deepagents) that builds a scenario's range specs by following the
scenario-spec-builder skill over the scenario_kit typed tools. See README.md.

``agent.py`` needs the ``spec-agent`` dependency group (``uv sync --group spec-agent``). This
package imports without it: ``build_agent`` is loaded on first use, and ``make_graph`` (the
``langgraph.json`` entry) imports ``agent`` only when ``langgraph dev`` calls it, so the server
starts even where the group is not installed.
"""

import asyncio

__all__ = ["build_agent", "make_graph"]


async def make_graph(config: dict | None = None):
    """The graph for ``langgraph dev``; see ``agent.make_graph``. The model is read from the
    config or the environment when this is called, never at import. The server calls this on
    its event loop, so the imports and file checks of the build run in a worker thread."""

    def build():
        from .agent import make_graph as _make_graph

        return _make_graph(config)

    return await asyncio.to_thread(build)


def __getattr__(name: str):
    if name == "build_agent":
        from .agent import build_agent

        return build_agent
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
