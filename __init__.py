"""UQAC Project Management — Cadrage (grill) management for UQAC projects.

The dashboard API is served from ``dashboard/manifest.json`` and ``dashboard/plugin_api.py``.
``register`` adds the ``/uqac`` commands; each runs only when the user types it:

- ``/uqac init|cadrage|status|help`` in a chat on this computer;
- ``hermes uqac init|status`` in a terminal.

``init`` asks Yes / No (``ctx.ask_choice`` buttons) about each missing agent and plugin, and its reply keeps
every question, answer and result in the chat; without buttons, the user answers ``/uqac init yes`` or
``/uqac init no``. Nothing is installed without a yes.
"""

from . import uqac_agent


def register(ctx) -> None:
    ctx.register_command(
        "uqac",
        handler=uqac_agent.make_chat_command(ctx),
        description="UQAC: init | cadrage | status | help",
        args_hint="init | init yes | init no | cadrage [projet] | status | help",
    )
    ctx.register_cli_command(
        name="uqac",
        help="Install the UQAC agents and plugins, each with your approval",
        setup_fn=uqac_agent.setup_cli,
        handler_fn=uqac_agent.cli_command,
    )
