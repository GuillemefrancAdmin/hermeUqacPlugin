"""UQAC Project Management — Cadrage (grill) management for UQAC projects.

The dashboard API is served from ``dashboard/manifest.json`` and ``dashboard/plugin_api.py``.
``register`` adds the ``/uqac`` commands; each runs only when the user types it:

- ``/uqac init|setup|cadrage|status|help`` in a chat on this computer;
- ``hermes uqac init|setup|status`` in a terminal.
"""

from . import uqac_agent


def register(ctx) -> None:
    ctx.register_command(
        "uqac",
        handler=uqac_agent.make_chat_command(ctx),
        description="UQAC: init | setup | cadrage | status | help",
        args_hint="init [agent] | setup [agent] | setup confirm <plugin> [agent] | cadrage [projet] | status | help",
    )
    ctx.register_cli_command(
        name="uqac",
        help="Install or update the agents bundled in the UQAC plugin",
        setup_fn=uqac_agent.setup_cli,
        handler_fn=uqac_agent.cli_command,
    )
