"""UQAC Project Management — Cadrage (grill) management for UQAC projects.

The dashboard API is served from ``dashboard/manifest.json`` and ``dashboard/plugin_api.py``.
``register`` adds the ``/uqac`` commands; each runs only when the user types it:

- ``/uqac init|update|newProject|resume|status|help`` in a chat on this computer;
- ``hermes uqac init|update|status`` in a terminal.

``/uqac init`` starts an agent reply (``ctx.inject_message``) in which the agent asks Yes / No with
Hermes's ``clarify`` buttons, then calls the ``uqac_setup`` tool with the items answered Yes; the tool
installs only missing UQAC items. ``/uqac init text`` asks typed questions instead.
"""

from . import uqac_agent


def register(ctx) -> None:
    ctx.register_command(
        "uqac",
        handler=uqac_agent.make_chat_command(ctx),
        description="UQAC: init | update | newProject | resume | status | help",
        args_hint="init | init text | init yes | init no | update | newProject | resume | status | help",
    )
    ctx.register_tool(
        name=uqac_agent.SETUP_TOOL,
        toolset="uqac",
        schema=uqac_agent.SETUP_TOOL_SCHEMA,
        handler=uqac_agent.setup_tool,
        description=uqac_agent.SETUP_TOOL_SCHEMA["description"],
    )
    ctx.register_tool(
        name=uqac_agent.PROJECT_TOOL,
        toolset="uqac",
        schema=uqac_agent.PROJECT_TOOL_SCHEMA,
        handler=uqac_agent.project_tool,
        description=uqac_agent.PROJECT_TOOL_SCHEMA["description"],
    )
    # After Hermes updates this plugin (plugin auto-update), the agents it ships are updated too: an idle
    # task, at most once an hour. It only updates an installed agent to a newer version.
    register_idle_task = getattr(ctx, "register_idle_task", None)
    if register_idle_task is not None:
        try:
            register_idle_task(uqac_agent.AGENT_UPDATE_TASK, uqac_agent.agent_update_task,
                               interval_hours=1, min_idle_hours=0, first_run="immediate")
        except Exception:
            uqac_agent.log.warning("uqac: could not register the agent update task", exc_info=True)
    ctx.register_cli_command(
        name="uqac",
        help="Install the UQAC agents and plugins, each with your approval",
        setup_fn=uqac_agent.setup_cli,
        handler_fn=uqac_agent.cli_command,
    )
