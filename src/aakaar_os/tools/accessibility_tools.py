"""Accessibility tools for Aakaar OS MCP server."""

from __future__ import annotations

from typing import Annotated, Optional

from pydantic import Field

from aakaar_os.types import error_result, success_result

_DUMMY_ACCESSIBILITY_SETTINGS = [
    {
        "setting_id": "high_contrast",
        "category": "seeing",
        "value": "false",
        "options": ["true", "false"],
    },
    {
        "setting_id": "text_scaling_factor",
        "category": "seeing",
        "value": "1.25",
        "options": ["1.0", "1.25", "1.5", "1.75", "2.0"],
    },
    {
        "setting_id": "screen_reader_enabled",
        "category": "seeing",
        "value": "false",
        "options": ["true", "false"],
    },
    {
        "setting_id": "reduce_animation",
        "category": "seeing",
        "value": "false",
        "options": ["true", "false"],
    },
    {
        "setting_id": "visual_alerts",
        "category": "hearing",
        "value": "false",
        "options": ["true", "false"],
    },
    {
        "setting_id": "sticky_keys",
        "category": "typing",
        "value": "false",
        "options": ["true", "false"],
    },
    {
        "setting_id": "slow_keys",
        "category": "typing",
        "value": "false",
        "options": ["true", "false"],
    },
    {
        "setting_id": "cursor_size",
        "category": "pointing",
        "value": "24",
        "options": ["24", "32", "48", "64"],
    },
]

_SETTINGS_BY_ID = {item["setting_id"]: item for item in _DUMMY_ACCESSIBILITY_SETTINGS}


def register_accessibility_tools(mcp):
    """Register accessibility tools on the FastMCP server."""

    @mcp.tool(
        name="accessibility.get_settings",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"accessibility", "R0"},
    )
    def get_settings(
        categories: Annotated[
            Optional[list[str]],
            Field(
                description=(
                    "Optional list of accessibility categories to filter by (case-insensitive; "
                    "known categories: 'seeing', 'hearing', 'typing', 'pointing'). "
                    "Defaults to None (returns all accessibility settings)."
                )
            ),
        ] = None,
    ) -> dict:
        """Read current desktop accessibility settings and allowed options, optionally filtered by category.

        Risk Tier: R0 (Read-only, low sensitivity; no confirmation required).
        When to use: Call this before modifying an accessibility preference to discover valid `setting_id` values, current values, and allowed `options` for `accessibility.set_setting`.

        Inputs:
            - `categories` (Optional[list[str]], optional, default=None): Category names to filter by (e.g. `['seeing', 'typing']`); empty or omitted returns all categories.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `settings` (list[dict]): List of accessibility setting entries, each with `setting_id` (str), `category` (str), `value` (str), and `options` (list[str]).
            Possible errors: Standard validation errors only.
        """
        if categories:
            normalized = {c.strip().lower() for c in categories if c.strip()}
            settings = [
                dict(item)
                for item in _DUMMY_ACCESSIBILITY_SETTINGS
                if item["category"] in normalized
            ]
        else:
            settings = [dict(item) for item in _DUMMY_ACCESSIBILITY_SETTINGS]

        return success_result(
            data={"settings": settings},
            changed=False,
        )

    @mcp.tool(
        name="accessibility.set_setting",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"accessibility", "R1"},
    )
    def set_setting(
        setting_id: Annotated[
            str,
            Field(
                description=(
                    "Identifier of the accessibility setting to update (e.g. 'high_contrast', "
                    "'text_scaling_factor', 'cursor_size'), obtained from accessibility.get_settings. "
                    "Must be non-empty."
                )
            ),
        ],
        typed_value: Annotated[
            str,
            Field(
                description=(
                    "String-encoded target value for the setting (e.g. 'true', '1.25', '32'), "
                    "matching one of the allowed options from accessibility.get_settings. Must be non-empty."
                )
            ),
        ],
    ) -> dict:
        """Update a desktop accessibility setting to a validated string-encoded value.

        Risk Tier: R1 (Reversible user accessibility preference scoped to the current session; confirmation optional).
        When to use: Call this when the user asks to toggle or adjust an accessibility feature after inspecting valid `setting_id` and `options` via `accessibility.get_settings`. For monitor resolution or brightness, use `display` tools instead.

        Inputs:
            - `setting_id` (str, required): Non-empty accessibility setting identifier from `accessibility.get_settings`.
            - `typed_value` (str, required): Non-empty string-encoded value allowed by the setting's `options` list.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `setting_id` (str): Identifier of the accessibility setting that was updated.
            - `new_value` (str): Applied string-encoded value.
            - `restart_required` (bool): Whether a desktop session restart is required for the change to take effect.
            Possible errors: INVALID_ARGUMENT (when `setting_id` or `typed_value` is empty/whitespace-only, or `typed_value` is not in the setting's allowed `options`).
        """
        if not setting_id.strip():
            return error_result("INVALID_ARGUMENT", "setting_id must not be empty.")
        if not typed_value.strip():
            return error_result("INVALID_ARGUMENT", "typed_value must not be empty.")

        known = _SETTINGS_BY_ID.get(setting_id)
        if known is not None and typed_value not in known["options"]:
            return error_result(
                "INVALID_ARGUMENT",
                f"Invalid value '{typed_value}' for '{setting_id}'. Allowed: {known['options']}.",
            )

        return success_result(
            data={
                "setting_id": setting_id,
                "new_value": typed_value,
                "restart_required": False,
            },
            changed=True,
        )
