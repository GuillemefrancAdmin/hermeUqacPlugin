"""The harness's commands, run with Hermes's Python by launch.py: check, mcp, serve."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

CHECK_TIMEOUT_S = 300


def run_checks(names: list[str]) -> dict[str, Any]:
    """``check`` in its own process, for the MCP and HTTP servers."""
    import guard
    if any(name.startswith("-") for name in names):
        raise OSError("a check's name does not start with « - »")
    with guard.trusted():
        done = subprocess.run([sys.executable, __file__, "check", "--json", *names], capture_output=True,
                              text=True, encoding="utf-8", timeout=CHECK_TIMEOUT_S, stdin=subprocess.DEVNULL)
    try:
        return json.loads(done.stdout)
    except ValueError:
        return {"ok": False, "error": (done.stderr or done.stdout)[-3000:]}


def _check(args: argparse.Namespace) -> int:
    import checks
    if args.list:
        for name, function in checks.CHECKS.items():
            print(f"{name:<18} {(function.__doc__ or '').strip()}")
        return 0
    unknown = [n for n in args.names if n not in checks.CHECKS]
    if unknown:
        print(f"Unknown check: {', '.join(unknown)}. There are: {', '.join(checks.CHECKS)}", file=sys.stderr)
        return 2
    import logging
    from sandbox import Sandbox
    logging.disable(logging.WARNING)  # the report only: refusals are expected here
    results = checks.run(Sandbox(), args.names or list(checks.CHECKS))
    failed = [r for r in results if not r["ok"]]
    if args.json:
        print(json.dumps({"ok": not failed, "passed": len(results) - len(failed), "failed": len(failed),
                          "results": results}, ensure_ascii=False, indent=1))
        return 1 if failed else 0
    for r in results:
        print(f"{'PASS' if r['ok'] else 'FAIL'}  {r['check']:<18} {r['seconds']:>5} s  {r['proves']}")
        if not r["ok"]:
            print("      " + r["error"].replace("\n", "\n      "))
            print("      " + "\n      ".join(r["where"]))
    print(f"\n{len(results) - len(failed)} passed, {len(failed)} failed")
    return 1 if failed else 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="testing/launch.py", description="Test the UQAC plugin in a throwaway Hermes.")
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="run the automatic checks (all, or those named)")
    check.add_argument("names", nargs="*")
    check.add_argument("--json", action="store_true", help="print the report as JSON")
    check.add_argument("--list", action="store_true", help="list the checks")
    commands.add_parser("mcp", help="MCP server on stdin and stdout")
    serve = commands.add_parser("serve", help="HTTP API on 127.0.0.1")
    serve.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if args.command == "check":
        return _check(args)
    from sandbox import Sandbox
    if args.command == "mcp":
        import mcp_api
        mcp_api.build(Sandbox()).run("stdio")
        return 0
    import uvicorn
    import http_api
    app = http_api.build(Sandbox())
    print(f"UQAC plugin test harness: http://127.0.0.1:{args.port}/docs", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
