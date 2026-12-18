"""UQAC Project Management — Cadrage (grill) management for UQAC projects.

The dashboard API is served from ``dashboard/manifest.json`` and ``dashboard/plugin_api.py``.
``register`` adds the ``/uqac`` commands; each runs only when the user types it:

- ``/uqac init|cadrage|status|help`` in a chat on this computer;
- ``hermes uqac init|status`` in a terminal.

``init`` asks Yes / No for each missing agent and plugin (``ctx.ask_choice`` buttons; a yes/no prompt
in a terminal). Where no buttons can be shown it prints a numbered menu, approved with
``/uqac init <numbers>`` or ``/uqac init all``. Nothing is installed without the user's yes.
"""

from . import uqac_agent


def register(ctx) -> None:
    ctx.register_command(
        "uqac",
        handler=uqac_agent.make_chat_command(ctx),
        description="UQAC: init | cadrage | status | help",
        args_hint="init | init <numbers> | init all | cadrage [projet] | status | help",
    )
    ctx.register_cli_command(
        name="uqac",
        help="Install the UQAC agents and plugins, each with your approval",
        setup_fn=uqac_agent.setup_cli,
        handler_fn=uqac_agent.cli_command,
    )
