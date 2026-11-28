"""Display tools for Aakaar OS MCP server."""

from __future__ import annotations

from typing import Annotated, Optional

from pydantic import Field

from aakaar_os.types import error_result, success_result


def register_display_tools(mcp):
    """Register display tools on the FastMCP server."""

    @mcp.tool(
        name="display.get_configuration",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"display", "R0"},
    )
    def get_configuration() -> dict:
        """Return the current connected display outputs, modes, scaling, and brightness configuration.

        Risk Tier: R0 (Read-only, low sensitivity; no confirmation required).
        When to use: Call this before adjusting brightness or display layout to discover valid `display_id` values, supported resolutions, refresh rates, and primary monitor status.

        Inputs:
            None (takes no arguments).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `displays` (list[dict]): List of connected display records, each with `display_id` (str), `name` (str), `resolution` (str), `scale` (float), `refresh_rate` (float), `rotation` (str), `primary` (bool), and `brightness_percent` (int).
            Possible errors: Standard validation errors only.
        """
        return success_result(
            data={
                "displays": [
                    {
                        "display_id": "eDP-1",
                        "name": "Built-in Display",
                        "resolution": "2560x1600",
                        "scale": 1.25,
                        "refresh_rate": 120.0,
                        "rotation": "normal",
                        "primary": True,
                        "brightness_percent": 75,
                    },
                    {
                        "display_id": "DP-1",
                        "name": "Dell U2723QE",
                        "resolution": "3840x2160",
                        "scale": 1.5,
                        "refresh_rate": 60.0,
                        "rotation": "normal",
                        "primary": False,
                        "brightness_percent": 80,
                    },
                ]
            },
            changed=False,
        )

    @mcp.tool(
        name="display.set_brightness",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"display", "R1"},
    )
    def set_brightness(
        display_id: Annotated[
            str,
            Field(
                description=(
                    "Target display output identifier (e.g. 'eDP-1', 'DP-1'), "
                    "obtained from display.get_configuration. Must be non-empty."
                )
            ),
        ],
        brightness_percent: Annotated[
            int,
            Field(
                description=(
                    "Target backlight brightness percentage as an integer from 0 to 100 inclusive."
                ),
                ge=0,
                le=100,
            ),
        ],
    ) -> dict:
        """Set the backlight brightness percentage for a specific connected display output.

        Risk Tier: R1 (Reversible user setting scoped to the current session; confirmation optional).
        When to use: Call this when the user asks to dim or brighten a monitor after obtaining `display_id` from `display.get_configuration`. Do not use this for warm color temperature / Night Light settings or display scaling.

        Inputs:
            - `display_id` (str, required): Non-empty display output identifier from `display.get_configuration` (e.g. `'eDP-1'`).
            - `brightness_percent` (int, required): Target brightness percentage in range `0` to `100` inclusive.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `display_id` (str): Identifier of the display whose brightness was set.
            - `applied_brightness` (int): Resulting brightness percentage applied (`0`-`100`).
            - `clamped` (bool): Whether the requested value was clamped to hardware limits.
            Possible errors: INVALID_ARGUMENT (when `display_id` is empty or whitespace-only, or `brightness_percent` is outside `0`-`100`).
        """
        if not display_id.strip():
            return error_result("INVALID_ARGUMENT", "display_id must not be empty.")

        return success_result(
            data={
                "display_id": display_id,
                "applied_brightness": brightness_percent,
                "clamped": False,
            },
            changed=True,
        )

    @mcp.tool(
        name="display.set_output_configuration",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"display", "R2"},
    )
    def set_output_configuration(
        layout: Annotated[
            list,
            Field(
                description=(
                    "Non-empty list of display output layout dictionaries (e.g. "
                    "[{'display_id': 'eDP-1', 'x': 0, 'y': 0}]), using display_id values from display.get_configuration."
                )
            ),
        ],
        primary_display_id: Annotated[
            str,
            Field(
                description=(
                    "Display output identifier (e.g. 'eDP-1') from display.get_configuration "
                    "to designate as the primary monitor. Must be non-empty."
                )
            ),
        ],
        mode_id: Annotated[
            Optional[str],
            Field(
                description=(
                    "Optional display mode identifier formatted as '<width>x<height>@<rate>Hz' "
                    "(e.g. '2560x1600@120Hz'). Defaults to None (uses default '2560x1600@120Hz')."
                )
            ),
        ] = None,
        rollback_timeout_seconds: Annotated[
            Optional[int],
            Field(
                description=(
                    "Seconds to wait for user confirmation before automatically reverting the display "
                    "configuration, from 1 to 300 inclusive. Defaults to 15."
                ),
                ge=1,
                le=300,
            ),
        ] = 15,
    ) -> dict:
        """Apply a multi-display output layout, mode, and primary monitor configuration with automatic rollback support.

        Risk Tier: R2 (User-session layout change with preview/confirmation and automatic rollback safeguard).
        When to use: Call this to rearrange monitors, change primary display, or set a display mode after reading current `display_id` entries via `display.get_configuration`. Use `display.set_brightness` instead for backlight changes only.

        Inputs:
            - `layout` (list, required): Non-empty list of display layout entry objects referencing valid `display_id` values.
            - `primary_display_id` (str, required): Non-empty `display_id` to mark as the primary monitor.
            - `mode_id` (Optional[str], optional, default=None): Display mode string such as `'2560x1600@120Hz'`.
            - `rollback_timeout_seconds` (Optional[int], optional, default=15): Confirmation window in seconds (`1` to `300` inclusive) before automatic revert.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `applied` (bool): Whether the new output configuration was applied.
            - `primary_display_id` (str): Identifier of the configured primary display.
            - `mode_id` (str): Active display mode identifier applied.
            - `rollback_timeout_seconds` (int): Effective confirmation timeout in seconds.
            - `rollback_result` (str): Result of the rollback confirmation step (e.g. `'confirmed'`).
            Possible errors: INVALID_ARGUMENT (when `layout` is empty, `primary_display_id` is empty or whitespace-only, or `rollback_timeout_seconds` is outside `1`-`300`).
        """
        if not layout:
            return error_result(
                "INVALID_ARGUMENT", "layout must contain at least one display entry."
            )
        if not primary_display_id.strip():
            return error_result(
                "INVALID_ARGUMENT", "primary_display_id must not be empty."
            )

        effective_timeout = (
            15 if rollback_timeout_seconds is None else rollback_timeout_seconds
        )
        return success_result(
            data={
                "applied": True,
                "primary_display_id": primary_display_id,
                "mode_id": mode_id or "2560x1600@120Hz",
                "rollback_timeout_seconds": effective_timeout,
                "rollback_result": "confirmed",
            },
            changed=True,
        )
