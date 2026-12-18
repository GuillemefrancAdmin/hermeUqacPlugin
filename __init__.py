"""UQAC Project Management — Cadrage (grill) management for UQAC projects.

The dashboard API is served from ``dashboard/manifest.json`` and ``dashboard/plugin_api.py``.
``register`` adds two commands that install or update the « uqac » agent, only when the user types them:

- ``/uqac-agent install|status`` in a chat on this computer;
- ``hermes uqac-agent install|status`` in a terminal.
"""

from . import uqac_agent


def register(ctx) -> None:
    ctx.register_command(
        "uqac-agent",
        handler=uqac_agent.chat_command,
        description="Install or update the « uqac » agent (install | status | help)",
        args_hint="install | status | help",
    )
    ctx.register_cli_command(
        name="uqac-agent",
        help="Install or update the « uqac » agent",
        setup_fn=uqac_agent.setup_cli,
        handler_fn=uqac_agent.cli_command,
    )
