"""Power and session management tools for Aakaar OS MCP server."""

from __future__ import annotations

from typing import Annotated, Literal, Optional
from pydantic import Field

from aakaar_os.types import error_result, success_result


def register_power_tools(mcp):
    """Register power and session tools on the FastMCP server."""

    @mcp.tool(
        name="session.lock_screen",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"session", "R1"},
    )
    def lock_screen() -> dict:
        """Lock the active desktop session screen immediately.

        Risk Tier: R1 (reversible local session state change; locks display without closing apps or losing data).
        When to use: Call when the user asks to lock their screen or secure an unattended workstation; do not use to end a session (use `session.log_out` instead).

        Inputs:
            None (takes no arguments).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `accepted` (bool): Whether the screen lock request was accepted by the session manager.
            Possible errors: Standard validation errors only.
        """
        return success_result(
            data={
                "accepted": True,
            },
            changed=True,
        )

    @mcp.tool(
        name="session.log_out",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": True,
            "idempotentHint": False,
            "openWorldHint": False,
        },
        tags={"session", "R3"},
    )
    def log_out(
        confirmation_token: Annotated[
            str,
            Field(
                description="Non-empty confirmation token obtained after explicit user approval to terminate the current desktop session (pass a non-whitespace string; 'simulate_blocked' tests session-manager refusal)."
            ),
        ],
    ) -> dict:
        """Log out of the active user desktop session and close all session processes.

        Risk Tier: R3 (destructive session termination; closes all running GUI applications and unsaved work, requiring explicit user confirmation).
        When to use: Call only after the user explicitly confirms logging out and supplies a `confirmation_token`; check `power.get_status` first if unsure whether `log_out` is permitted.

        Inputs:
            - `confirmation_token` (str, required): Non-empty confirmation token authorizing session termination.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `result` (str): Session manager outcome, either `"accepted"` or `"blocked_by_session_manager"`.
            Possible errors: CONFIRMATION_REQUIRED, plus standard validation errors.
        """
        if not confirmation_token.strip():
            return error_result("CONFIRMATION_REQUIRED", "A valid confirmation_token is required.")

        result = (
            "blocked_by_session_manager"
            if confirmation_token == "simulate_blocked"
            else "accepted"
        )
        return success_result(
            data={
                "result": result,
            },
            changed=(result == "accepted"),
        )

    @mcp.tool(
        name="power.get_status",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"power", "R0"},
    )
    def get_status() -> dict:
        """Retrieve current power source, sleep availability, and permitted power actions.

        Risk Tier: R0 (read-only system status query; no state changes or privacy impact).
        When to use: Call before attempting suspend, restart, shutdown, or logout actions to verify whether sleep is supported and which power actions are allowed.

        Inputs:
            None (takes no arguments).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `power_source` (str): Active power source identifier (e.g. `"ac"`, `"battery"`).
            - `sleep_available` (bool): Whether system suspend-to-RAM is supported and available.
            - `allowed_actions` (list[str]): List of permitted session and power action names.
            Possible errors: Standard validation errors only.
        """
        return success_result(
            data={
                "power_source": "ac",
                "sleep_available": True,
                "allowed_actions": [
                    "lock_screen",
                    "log_out",
                    "suspend",
                    "restart",
                    "shutdown",
                ],
            },
            changed=False,
        )

    @mcp.tool(
        name="power.set_profile",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"power", "R1"},
    )
    def set_profile(
        profile: Annotated[
            Literal["power-saver", "balanced", "performance"],
            Field(
                description="Target system power profile; must be one of 'power-saver', 'balanced', or 'performance'."
            ),
        ],
        confirmation_token: Annotated[
            Optional[str],
            Field(
                description="Optional confirmation token for auditing or policy enforcement when switching power profiles; defaults to None."
            ),
        ] = None,
    ) -> dict:
        """Set the active system power and thermal performance profile.

        Risk Tier: R1 (low-risk, reversible system configuration change; adjusts performance/battery trade-offs without data loss).
        When to use: Call when the user wants to switch between battery saving, balanced operation, or maximum performance; avoid changing profiles silently during unrelated tasks.

        Inputs:
            - `profile` (Literal["power-saver", "balanced", "performance"], required): Power profile to activate.
            - `confirmation_token` (Optional[str], optional, default=None): Optional policy confirmation token.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `applied_profile` (str): The power profile that was applied.
            - `current_profile` (str): The active system power profile after the update.
            Possible errors: Standard validation errors only.
        """
        return success_result(
            data={
                "applied_profile": profile,
                "current_profile": profile,
            },
            changed=True,
        )

    @mcp.tool(
        name="power.suspend",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"power", "R3"},
    )
    def suspend(
        confirmation_token: Annotated[
            Optional[str],
            Field(
                description="Optional confirmation token acknowledging that suspending pauses active tasks and drops transient network connections; defaults to None."
            ),
        ] = None,
    ) -> dict:
        """Suspend the system to RAM (sleep mode).

        Risk Tier: R3 (Privileged / disruptive power transition; requires confirmation and warns that remote tasks stop).
        When to use: Call `power.get_status` first to verify `sleep_available` is true and `"suspend"` is in `allowed_actions`, then call when the user asks to put the system to sleep.

        Inputs:
            - `confirmation_token` (Optional[str], optional, default=None): Optional confirmation token for suspending the host.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `accepted` (bool): Whether the suspend request was accepted.
            Possible errors: Standard validation errors only.
        """
        return success_result(
            data={
                "accepted": True,
            },
            changed=True,
        )

    @mcp.tool(
        name="power.restart",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": True,
            "idempotentHint": False,
            "openWorldHint": False,
        },
        tags={"power", "R3"},
    )
    def restart(
        confirmation_token: Annotated[
            str,
            Field(
                description="Non-empty confirmation token obtained after explicit user approval to reboot the machine."
            ),
        ],
        delay_seconds: Annotated[
            int,
            Field(
                description="Delay in seconds before the restart executes, between 0 (immediate) and 300 inclusive; defaults to 0.",
                ge=0,
                le=300,
            ),
        ] = 0,
    ) -> dict:
        """Initiate an immediate or delayed system restart.

        Risk Tier: R3 (destructive system reboot; terminates all running processes and user sessions, requiring explicit user confirmation).
        When to use: Call only when the user explicitly requests a reboot (e.g., after kernel/system updates) and provides confirmation; verify `"restart"` is allowed via `power.get_status` first.

        Inputs:
            - `confirmation_token` (str, required): Non-empty confirmation token authorizing system restart.
            - `delay_seconds` (int, optional, default=0): Countdown in seconds before rebooting (0–300).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `result` (str): `"scheduled"` if `delay_seconds > 0`, otherwise `"accepted"`.
            - `cancel_window` (dict): Cancellation metadata with `cancellable` (bool), `delay_seconds` (int), and `expires_in_seconds` (int).
            Possible errors: CONFIRMATION_REQUIRED, plus standard validation errors.
        """
        if not confirmation_token.strip():
            return error_result("CONFIRMATION_REQUIRED", "A valid confirmation_token is required.")

        return success_result(
            data={
                "result": "scheduled" if delay_seconds > 0 else "accepted",
                "cancel_window": {
                    "cancellable": delay_seconds > 0,
                    "delay_seconds": delay_seconds,
                    "expires_in_seconds": delay_seconds,
                },
            },
            changed=True,
        )

    @mcp.tool(
        name="power.shutdown",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": True,
            "idempotentHint": False,
            "openWorldHint": False,
        },
        tags={"power", "R3"},
    )
    def shutdown(
        confirmation_token: Annotated[
            str,
            Field(
                description="Non-empty confirmation token obtained after explicit user approval to power off the machine."
            ),
        ],
        delay_seconds: Annotated[
            int,
            Field(
                description="Delay in seconds before power-off executes, between 0 (immediate) and 300 inclusive; defaults to 0.",
                ge=0,
                le=300,
            ),
        ] = 0,
    ) -> dict:
        """Initiate an immediate or delayed system shutdown.

        Risk Tier: R3 (destructive power-off; terminates all running processes and turns off the machine, requiring explicit user confirmation).
        When to use: Call only when the user explicitly asks to shut down the system and provides confirmation; use `power.restart` for reboots or `power.suspend` for sleep.

        Inputs:
            - `confirmation_token` (str, required): Non-empty confirmation token authorizing system shutdown.
            - `delay_seconds` (int, optional, default=0): Countdown in seconds before shutting down (0–300).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `result` (str): `"scheduled"` if `delay_seconds > 0`, otherwise `"accepted"`.
            - `cancel_window` (dict): Cancellation metadata with `cancellable` (bool), `delay_seconds` (int), and `expires_in_seconds` (int).
            Possible errors: CONFIRMATION_REQUIRED, plus standard validation errors.
        """
        if not confirmation_token.strip():
            return error_result("CONFIRMATION_REQUIRED", "A valid confirmation_token is required.")

        return success_result(
            data={
                "result": "scheduled" if delay_seconds > 0 else "accepted",
                "cancel_window": {
                    "cancellable": delay_seconds > 0,
                    "delay_seconds": delay_seconds,
                    "expires_in_seconds": delay_seconds,
                },
            },
            changed=True,
        )
