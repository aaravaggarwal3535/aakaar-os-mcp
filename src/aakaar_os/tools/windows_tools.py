"""Windows tools for Aakaar OS MCP server."""

from __future__ import annotations

from typing import Annotated, Literal, Optional
from pydantic import Field

from aakaar_os.types import error_result, success_result

_DUMMY_WINDOWS = [
    {
        "window_id": "win_01a8f3c2",
        "app_id": "com.visualstudio.code",
        "title_sanitized": "windows_tools.py - aakaar_os_mcp - Visual Studio Code",
        "state": "maximized",
        "workspace": 1,
    },
    {
        "window_id": "win_02b7e4d1",
        "app_id": "org.mozilla.firefox",
        "title_sanitized": "Model Context Protocol Specification - Mozilla Firefox",
        "state": "normal",
        "workspace": 1,
    },
    {
        "window_id": "win_03c9a1e5",
        "app_id": "org.gnome.Terminal",
        "title_sanitized": "aarav@aakaar: ~/coding/aakaar_os_mcp",
        "state": "normal",
        "workspace": 2,
    },
    {
        "window_id": "win_04d2b6f8",
        "app_id": "org.gnome.Nautilus",
        "title_sanitized": "Downloads - Files",
        "state": "minimized",
        "workspace": 2,
    },
]

_STATE_MAP = {
    "minimize": "minimized",
    "maximize": "maximized",
    "restore": "normal",
    "fullscreen": "fullscreen",
}


def register_windows_tools(mcp):
    """Register windows tools on the FastMCP server."""

    @mcp.tool(
        name="windows.list",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"windows", "R2"},
    )
    def list_windows(
        app_id: Annotated[
            Optional[str],
            Field(
                description=(
                    "Optional reverse-DNS application ID to filter windows (e.g. 'org.mozilla.firefox', "
                    "'com.visualstudio.code'), obtained from apps.search or windows.get_active. "
                    "Must be non-empty if provided; defaults to None (all applications)."
                )
            ),
        ] = None,
        include_minimized: Annotated[
            bool,
            Field(
                description=(
                    "Whether to include minimized windows in the returned list. "
                    "Defaults to False (minimized windows are omitted)."
                )
            ),
        ] = False,
    ) -> dict:
        """List open desktop windows with optional application and minimized-state filtering.

        Risk Tier: R2 (User-data / privacy impact; window titles can reveal private content, return only when needed).
        When to use: Call this before focusing, resizing, or closing a window to discover valid `window_id` values and current window states. Do not use this to inspect full document contents or unsanitized secrets.

        Inputs:
            - `app_id` (Optional[str], optional, default=None): Reverse-DNS application ID to filter by (e.g. `'org.mozilla.firefox'`); must not be empty or whitespace-only when provided.
            - `include_minimized` (bool, optional, default=False): Set to `True` to include windows whose state is `'minimized'`.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `windows` (list[dict]): List of matching window records, each with `window_id` (str), `app_id` (str), `title_sanitized` (str), `state` (str), and `workspace` (int).
            Possible errors: INVALID_ARGUMENT (when `app_id` is empty or whitespace-only).
        """
        if app_id is not None and not app_id.strip():
            return error_result("INVALID_ARGUMENT", "app_id, when provided, must not be empty.")

        windows = [
            dict(w)
            for w in _DUMMY_WINDOWS
            if (include_minimized or w["state"] != "minimized")
            and (app_id is None or w["app_id"] == app_id)
        ]
        return success_result(data={"windows": windows}, changed=False)

    @mcp.tool(
        name="windows.get_active",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"windows", "R2"},
    )
    def get_active_window() -> dict:
        """Return metadata for the currently focused desktop window.

        Risk Tier: R2 (User-data / privacy impact; discloses active window context only on explicit need).
        When to use: Call this to identify which application and `window_id` currently hold desktop focus before performing window actions or contextual help. Use `windows.list` instead if you need all open windows.

        Inputs:
            None (takes no arguments).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `window_id` (str): Opaque identifier of the active window.
            - `app_id` (str): Reverse-DNS application identifier owning the active window.
            - `title_sanitized` (str): Privacy-sanitized window title.
            - `state` (str): Current display state (`'normal'`, `'maximized'`, `'minimized'`, or `'fullscreen'`).
            Possible errors: Standard validation errors only.
        """
        active = _DUMMY_WINDOWS[0]
        return success_result(
            data={
                "window_id": active["window_id"],
                "app_id": active["app_id"],
                "title_sanitized": active["title_sanitized"],
                "state": active["state"],
            },
            changed=False,
        )

    @mcp.tool(
        name="windows.focus",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"windows", "R1"},
    )
    def focus_window(
        window_id: Annotated[
            str,
            Field(
                description=(
                    "Opaque window identifier to bring to the foreground (e.g. 'win_01a8f3c2'), "
                    "obtained from windows.list or windows.get_active. Must be non-empty."
                ),
                min_length=1,
            ),
        ],
    ) -> dict:
        """Bring the specified desktop window to the foreground and give it input focus.

        Risk Tier: R1 (Reversible user session focus change; no data loss; confirmation optional).
        When to use: Call this when the user asks to switch to or surface an existing window after obtaining its `window_id` from `windows.list` or `windows.get_active`. To launch an application that is not yet open, use `apps.launch` instead.

        Inputs:
            - `window_id` (str, required): Non-empty opaque window identifier from `windows.list` or `windows.get_active`.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `focused` (bool): Whether focus was granted to the target window.
            - `state` (str): Resulting window state (minimized windows are restored to `'normal'`; otherwise preserves current state).
            Possible errors: INVALID_ARGUMENT (when `window_id` is empty or whitespace-only).
        """
        if not window_id.strip():
            return error_result("INVALID_ARGUMENT", "window_id must not be empty.")

        matched = next((w for w in _DUMMY_WINDOWS if w["window_id"] == window_id), None)
        current_state = matched["state"] if matched else "normal"
        new_state = "normal" if current_state == "minimized" else current_state
        return success_result(
            data={
                "focused": True,
                "state": new_state,
            },
            changed=True,
        )

    @mcp.tool(
        name="windows.set_state",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"windows", "R1"},
    )
    def set_window_state(
        window_id: Annotated[
            str,
            Field(
                description=(
                    "Opaque window identifier to update (e.g. 'win_01a8f3c2'), "
                    "obtained from windows.list or windows.get_active. Must be non-empty."
                ),
                min_length=1,
            ),
        ],
        state: Annotated[
            Literal["minimize", "maximize", "restore", "fullscreen"],
            Field(
                description=(
                    "Target window state transition. Must be one of: "
                    "'minimize', 'maximize', 'restore', or 'fullscreen'."
                )
            ),
        ],
    ) -> dict:
        """Change the display state of the specified window.

        Risk Tier: R1 (Reversible user session window geometry change; confirmation optional).
        When to use: Call this to minimize, maximize, restore, or fullscreen an existing window using a `window_id` obtained from `windows.list` or `windows.get_active`. Do not use this to terminate or close a window; use `windows.close` for closing.

        Inputs:
            - `window_id` (str, required): Non-empty opaque window identifier from `windows.list` or `windows.get_active`.
            - `state` (Literal['minimize', 'maximize', 'restore', 'fullscreen'], required): Requested window state transition.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `new_state` (str): Normalized resulting window state (`'minimized'`, `'maximized'`, `'normal'`, or `'fullscreen'`).
            Possible errors: INVALID_ARGUMENT (when `window_id` is empty or whitespace-only).
        """
        if not window_id.strip():
            return error_result("INVALID_ARGUMENT", "window_id must not be empty.")

        return success_result(
            data={"new_state": _STATE_MAP[state]},
            changed=True,
        )

    @mcp.tool(
        name="windows.close",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
        tags={"windows", "R2"},
    )
    def close_window(
        window_id: Annotated[
            str,
            Field(
                description=(
                    "Opaque window identifier to close (e.g. 'win_01a8f3c2'), "
                    "obtained from windows.list or windows.get_active. Must be non-empty."
                ),
                min_length=1,
            ),
        ],
    ) -> dict:
        """Send a graceful close request to the specified desktop window.

        Risk Tier: R2 (User-data impact; closing a window may affect active workflows or prompt for unsaved work; confirmation recommended).
        When to use: Call this when the user asks to close a specific window, after obtaining its `window_id` from `windows.list` or `windows.get_active` and verifying the target window. For unresponsive processes that ignore graceful close, inspect and manage via `processes` tools instead.

        Inputs:
            - `window_id` (str, required): Non-empty opaque window identifier from `windows.list` or `windows.get_active`.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `result` (str): Outcome of the close request (e.g. `'close_requested'`).
            Possible errors: INVALID_ARGUMENT (when `window_id` is empty or whitespace-only).
        """
        if not window_id.strip():
            return error_result("INVALID_ARGUMENT", "window_id must not be empty.")

        return success_result(
            data={"result": "close_requested"},
            changed=True,
        )
