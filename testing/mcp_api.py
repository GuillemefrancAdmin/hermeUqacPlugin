"""The harness as an MCP server (stdio), for Claude Code, VS Code or any MCP client: see .mcp.json."""
from __future__ import annotations

import functools
import traceback
from pathlib import Path
from typing import Any, Callable

import guard
from sandbox import REPO, Sandbox

try:
    from mcp.server.mcpserver import MCPServer
    from mcp.server.mcpserver.exceptions import ToolError
except ImportError:  # MCP SDK 1.x
    from mcp.server.fastmcp import FastMCP as MCPServer
    from mcp.server.fastmcp.exceptions import ToolError

INSTRUCTIONS = ("Tests the UQAC Hermes plugin of this repository in a throwaway Hermes: nothing here touches the user's "
                "real Hermes, projects or screen. Call « guide » first. After editing the plugin's code, call « reset » "
                "to load it, then « run_checks ».")


def _explained(function: Callable) -> Callable:
    """The error and where it happened go to the client: MCP hides them, and a tester needs them."""
    @functools.wraps(function)
    def call(*args: Any, **kwargs: Any) -> Any:
        try:
            return function(*args, **kwargs)
        except Exception as exc:
            where = traceback.extract_tb(exc.__traceback__)[1:][-5:]
            raise ToolError("\n".join([f"{type(exc).__name__}: {exc}",
                                       *(f"  {Path(f.filename).name}:{f.lineno} {f.line}" for f in where)])) from exc
    return call


def build(sandbox: Sandbox) -> Any:
    server = MCPServer("uqac-plugin-test", instructions=INSTRUCTIONS)

    def tool(function: Callable) -> Callable:
        return server.tool()(_explained(function))

    @tool
    def guide() -> str:
        """How to test the plugin: what each tool does, typical sessions, what is simulated. Read it first."""
        return (REPO / "docs" / "TESTING.md").read_text(encoding="utf-8")

    @tool
    def info() -> dict[str, Any]:
        """The sandbox's folders, and the plugin's version, tools and commands."""
        return sandbox.info()

    @tool
    def reset(agent_installed: bool = True, sourcebook: bool = True) -> dict[str, Any]:
        """Start again with an empty Hermes and load the plugin's current code. agent_installed=false: a Hermes where
        /uqac init was never run. sourcebook=false: SourceBook is not loaded."""
        return sandbox.reset(agent_installed, sourcebook)

    @tool
    def plugin_tool_schema(name: str) -> dict[str, Any]:
        """The description and parameters of a tool of the plugin (uqac_project, uqac_setup), as its agent sees them."""
        if name not in sandbox.context.tools:
            raise ValueError(f"unknown tool; there are {sorted(sandbox.context.tools)}")
        return sandbox.context.tools[name]["schema"]

    @tool
    def call_plugin_tool(name: str, arguments: dict[str, Any]) -> str:
        """Call a tool of the plugin as the uqac agent would, e.g. uqac_project with {"action": "list_projects"}."""
        return sandbox.tool(name, arguments)

    @tool
    def uqac_command(text: str, platform: str = "desktop", agent: str = "") -> dict[str, Any]:
        """Type a chat command, e.g. « /uqac resume ». Returns its answer and the prompts it starts agent replies with.
        platform: desktop, cli, tui, or a messaging one (telegram). agent: « default » or « uqac »."""
        return sandbox.command(text, platform, agent)

    @tool
    def dashboard_api(method: str, path: str, body: dict[str, Any] | None = None,
                      query: dict[str, Any] | None = None) -> dict[str, Any]:
        """Call a route of the UQAC Projets page, e.g. GET /projects. Returns the status and the body."""
        return sandbox.api(method, path, body, query)

    @tool
    def dashboard_routes() -> list[str]:
        """The routes of the UQAC Projets page, with what each one does."""
        return [f"{method.upper()} {path} — {spec.get('description', '').strip()}"
                for path, methods in sandbox.app.openapi()["paths"].items() for method, spec in methods.items()]

    @tool
    def create_test_project(name: str = "Projet test") -> dict[str, Any]:
        """A UQAC project in the work folder: its folder (for the tools) and its id (for the routes)."""
        return sandbox.new_project(name)

    @tool
    def sample_document(kind: str) -> dict[str, Any]:
        """A complete example of the fields of a document: fiche, dossier or affaires (write_fiche, write_dossier,
        write_affaires)."""
        return sandbox.sample(kind)

    @tool
    def list_files(path: str = "") -> list[str]:
        """The files of the work folder, or of another folder of the sandbox."""
        return sandbox.files(path)

    @tool
    def read_file(path: str) -> str:
        """A text file or a Word document (.docx) of the sandbox, as text."""
        return sandbox.read(path)

    @tool
    def write_file(path: str, text: str) -> str:
        """Write a text file in the sandbox (relative to the work folder), e.g. a document the user gives."""
        return sandbox.write(path, text)

    @tool
    def answer_next_dialog(path: str) -> list[str]:
        """What the user chooses in the next file or folder dialog; an empty path closes it without choosing."""
        return sandbox.answer_dialog(path)

    @tool
    def outside_calls() -> list[dict[str, Any]]:
        """What the plugin tried to do outside the sandbox: files opened, dialogs, programs, network, writes."""
        return guard.calls

    @tool
    def run_checks(names: list[str] | None = None) -> dict[str, Any]:
        """Run the automatic checks on the current code (all, or those named), in their own process: this sandbox
        does not change."""
        from main import run_checks as run
        return run(names or [])

    return server
