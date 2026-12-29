"""The harness over HTTP: the plugin's dashboard routes where Hermes mounts them, and /test/* for the rest."""
from __future__ import annotations

from typing import Any, Callable

from fastapi import Body, FastAPI, Request
from fastapi.responses import JSONResponse, PlainTextResponse

import guard
from sandbox import API_PREFIX, REPO, Sandbox

HOSTS = ("127.0.0.1", "localhost")


def build(sandbox: Sandbox) -> FastAPI:
    app = FastAPI(title="UQAC plugin test harness",
                  description=f"The plugin's own routes are under `{API_PREFIX}` (docs: `{API_PREFIX}/docs`).")

    @app.middleware("http")
    async def local_only(request: Request, call_next: Callable) -> Any:
        """Only this computer's programs: a web page open in a browser must not drive the plugin."""
        if (request.url.hostname or "") not in HOSTS:
            return JSONResponse({"error": "unknown host"}, status_code=400)
        origin = request.headers.get("origin")
        if origin and origin != f"{request.url.scheme}://{request.url.netloc}":
            return JSONResponse({"error": "other origins are refused"}, status_code=403)
        return await call_next(request)

    @app.exception_handler(KeyError)
    @app.exception_handler(OSError)
    async def bad_request(_request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse({"error": str(exc.args[0]) if isinstance(exc, KeyError) else str(exc)}, status_code=400)

    @app.get("/test/guide", response_class=PlainTextResponse)
    def guide() -> str:
        """How to test the plugin (docs/TESTING.md)."""
        return (REPO / "docs" / "TESTING.md").read_text(encoding="utf-8")

    @app.get("/test/info")
    def info() -> dict[str, Any]:
        """The sandbox's folders, the plugin's version, tools and commands."""
        return sandbox.info()

    @app.post("/test/reset")
    def reset(agent_installed: bool = Body(True), sourcebook: bool = Body(True)) -> dict[str, Any]:
        """A new empty Hermes, with the plugin's current code."""
        return sandbox.reset(agent_installed, sourcebook)

    @app.get("/test/tools")
    def tools() -> dict[str, Any]:
        """The plugin's tools with their schemas, as the agent sees them."""
        return {name: tool["schema"] for name, tool in sandbox.context.tools.items()}

    @app.post("/test/tool/{name}")
    def tool(name: str, arguments: dict = Body(...)) -> dict[str, str]:
        """Call a tool of the plugin; the body is its arguments."""
        return {"answer": sandbox.tool(name, arguments)}

    @app.post("/test/command")
    def command(text: str = Body(...), platform: str = Body("desktop"), agent: str = Body("")) -> dict[str, Any]:
        """Type a /uqac command in a chat."""
        return sandbox.command(text, platform, agent)

    @app.post("/test/project")
    def project(name: str = Body("Projet test", embed=True)) -> dict[str, Any]:
        """Create a UQAC project in the work folder."""
        return sandbox.new_project(name)

    @app.get("/test/sample/{name}")
    def sample(name: str) -> dict[str, Any]:
        """A complete example of a document's fields: fiche, dossier or affaires."""
        return sandbox.sample(name)

    @app.get("/test/files")
    def files(path: str = "") -> list[str]:
        """The files of the work folder, or of another folder of the sandbox."""
        return sandbox.files(path)

    @app.get("/test/file", response_class=PlainTextResponse)
    def read(path: str) -> str:
        """A text file or a Word document of the sandbox, as text."""
        return sandbox.read(path)

    @app.post("/test/file")
    def write(path: str = Body(...), text: str = Body(...)) -> dict[str, str]:
        """Write a text file in the sandbox, for example a document the user gives."""
        return {"path": sandbox.write(path, text)}

    @app.post("/test/dialog")
    def dialog(path: str = Body(..., embed=True)) -> dict[str, Any]:
        """What the user chooses in the next file or folder dialog ("" closes it)."""
        return {"waiting": sandbox.answer_dialog(path)}

    @app.get("/test/calls")
    def calls() -> list[dict[str, Any]]:
        """What the plugin tried to do outside the sandbox."""
        return guard.calls

    @app.post("/test/check")
    def check(names: list[str] = Body([], embed=True)) -> dict[str, Any]:
        """Run the automatic checks, in their own process: this sandbox does not change."""
        from main import run_checks
        return run_checks(names)

    async def plugin(scope: dict, receive: Callable, send: Callable) -> None:
        await sandbox.app(scope, receive, send)  # looked up at each request: reset replaces it

    app.mount(API_PREFIX, plugin)
    return app
