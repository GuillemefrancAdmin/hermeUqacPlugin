"""UQAC Project Management — API-only plugin for UQAC project Cadrage (grill) management.

This plugin serves its dashboard API via ``dashboard/manifest.json`` and ``dashboard/plugin_api.py``;
no agent-side registration is needed. The ``register`` entry point is a no-op so the plugin loader
does not warn about a missing ``__init__.py`` or a missing ``register`` function.
"""


def register(ctx) -> None:
    """No-op: this plugin is API-only (dashboard backend); no agent tools, hooks, or commands."""
    pass