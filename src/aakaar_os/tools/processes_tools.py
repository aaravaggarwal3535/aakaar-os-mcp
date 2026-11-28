"""Process management tools for Aakaar OS MCP server."""

from __future__ import annotations

from typing import Annotated, Literal, Optional

from pydantic import Field

from aakaar_os.types import error_result, success_result


_DUMMY_PROCESSES: list[dict] = [
    {
        "process_ref": "proc_4120",
        "name": "firefox",
        "owner_scope": "current_user",
        "cpu_percent": 14.6,
        "memory_bytes": 1_482_686_464,
        "rss_bytes": 1_482_686_464,
        "read_rate_bytes": 245_760,
        "write_rate_bytes": 98_304,
        "app_association": "org.mozilla.firefox",
        "parent_app": "org.mozilla.firefox",
        "executable_label": "Mozilla Firefox Web Browser",
        "start_time": "2026-11-28T09:12:04Z",
    },
    {
        "process_ref": "proc_4518",
        "name": "code",
        "owner_scope": "current_user",
        "cpu_percent": 9.2,
        "memory_bytes": 987_652_096,
        "rss_bytes": 987_652_096,
        "read_rate_bytes": 524_288,
        "write_rate_bytes": 131_072,
        "app_association": "com.visualstudio.code",
        "parent_app": "com.visualstudio.code",
        "executable_label": "Visual Studio Code",
        "start_time": "2026-11-28T09:15:32Z",
    },
    {
        "process_ref": "proc_4891",
        "name": "gnome-shell",
        "owner_scope": "current_user",
        "cpu_percent": 5.4,
        "memory_bytes": 468_713_472,
        "rss_bytes": 468_713_472,
        "read_rate_bytes": 16_384,
        "write_rate_bytes": 4_096,
        "app_association": "org.gnome.Shell",
        "parent_app": "org.gnome.Shell",
        "executable_label": "GNOME Wayland Compositor",
        "start_time": "2026-11-28T08:58:11Z",
    },
    {
        "process_ref": "proc_5104",
        "name": "python3",
        "owner_scope": "current_user",
        "cpu_percent": 3.8,
        "memory_bytes": 164_626_432,
        "rss_bytes": 164_626_432,
        "read_rate_bytes": 65_536,
        "write_rate_bytes": 12_288,
        "app_association": "com.visualstudio.code",
        "parent_app": "com.visualstudio.code",
        "executable_label": "Python Language Server",
        "start_time": "2026-11-28T10:02:47Z",
    },
    {
        "process_ref": "proc_5372",
        "name": "thunderbird",
        "owner_scope": "current_user",
        "cpu_percent": 1.9,
        "memory_bytes": 389_021_696,
        "rss_bytes": 389_021_696,
        "read_rate_bytes": 32_768,
        "write_rate_bytes": 24_576,
        "app_association": "org.mozilla.Thunderbird",
        "parent_app": "org.mozilla.Thunderbird",
        "executable_label": "Mozilla Thunderbird Mail Client",
        "start_time": "2026-11-28T09:04:19Z",
    },
    {
        "process_ref": "proc_5609",
        "name": "pipewire",
        "owner_scope": "current_user",
        "cpu_percent": 0.7,
        "memory_bytes": 41_943_040,
        "rss_bytes": 41_943_040,
        "read_rate_bytes": 0,
        "write_rate_bytes": 0,
        "app_association": None,
        "parent_app": None,
        "executable_label": "PipeWire Multimedia Daemon",
        "start_time": "2026-11-28T08:58:02Z",
    },
    {
        "process_ref": "proc_5840",
        "name": "nautilus",
        "owner_scope": "current_user",
        "cpu_percent": 0.4,
        "memory_bytes": 96_468_992,
        "rss_bytes": 96_468_992,
        "read_rate_bytes": 8_192,
        "write_rate_bytes": 0,
        "app_association": "org.gnome.Nautilus",
        "parent_app": "org.gnome.Nautilus",
        "executable_label": "GNOME Files",
        "start_time": "2026-11-28T11:20:05Z",
    },
    {
        "process_ref": "proc_sys_001",
        "name": "systemd-journald",
        "owner_scope": "system_summary",
        "cpu_percent": 0.6,
        "memory_bytes": 75_497_472,
        "rss_bytes": 75_497_472,
        "read_rate_bytes": 4_096,
        "write_rate_bytes": 114_688,
        "app_association": None,
        "parent_app": None,
        "executable_label": "Systemd Journal Logging Service",
        "start_time": "2026-11-28T08:57:41Z",
    },
    {
        "process_ref": "proc_sys_002",
        "name": "NetworkManager",
        "owner_scope": "system_summary",
        "cpu_percent": 0.3,
        "memory_bytes": 33_554_432,
        "rss_bytes": 33_554_432,
        "read_rate_bytes": 2_048,
        "write_rate_bytes": 1_024,
        "app_association": None,
        "parent_app": None,
        "executable_label": "NetworkManager System Service",
        "start_time": "2026-11-28T08:57:44Z",
    },
    {
        "process_ref": "proc_sys_003",
        "name": "dockerd",
        "owner_scope": "system_summary",
        "cpu_percent": 2.1,
        "memory_bytes": 218_103_808,
        "rss_bytes": 218_103_808,
        "read_rate_bytes": 49_152,
        "write_rate_bytes": 65_536,
        "app_association": None,
        "parent_app": None,
        "executable_label": "Docker Engine Daemon",
        "start_time": "2026-11-28T08:57:50Z",
    },
]

_PROCESS_BY_REF: dict[str, dict] = {
    proc["process_ref"]: proc for proc in _DUMMY_PROCESSES
}


def _find_process(process_ref: str) -> Optional[dict]:
    return _PROCESS_BY_REF.get(process_ref)


def register_processes_tools(mcp):
    """Register processes tools on the FastMCP server."""

    @mcp.tool(
        name="processes.list",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"processes", "R0/R2"},
    )
    def list_processes(
        owner_scope: Annotated[
            Literal["current_user", "system_summary"],
            Field(
                description=(
                    "Scope of processes to inspect: 'current_user' for processes in the active "
                    "user session, or 'system_summary' for summarized system-level services."
                )
            ),
        ],
        name_filter: Annotated[
            Optional[str],
            Field(
                description=(
                    "Optional case-insensitive substring matched against process names "
                    "(e.g., 'fire' matches 'firefox'). Defaults to None (no filtering)."
                )
            ),
        ] = None,
        sort_by: Annotated[
            str,
            Field(
                description=(
                    "Sort key for returned processes. Valid values: 'cpu' (descending), "
                    "'memory' (descending), or 'name' (ascending). Defaults to 'cpu'."
                )
            ),
        ] = "cpu",
        cursor: Annotated[
            Optional[str],
            Field(
                description=(
                    "Opaque pagination cursor (format 'offset:<int>') obtained from the "
                    "`next_cursor` field of a previous `processes.list` response. Defaults to None."
                )
            ),
        ] = None,
        limit: Annotated[
            int,
            Field(
                description="Maximum number of processes to return per page (integer 1-100, default 25).",
                ge=1,
                le=100,
            ),
        ] = 25,
    ) -> dict:
        """List running processes filtered by owner scope, optional name substring, and sort order.

        Risk Tier: R0/R2 (R0 for current_user, R2 for system_summary; hides full command-line arguments and environment).
        When to use: Call this tool to discover running processes, check top CPU or memory consumers, or obtain `process_ref` handles needed by `processes.get_details`, `processes.get_resource_usage`, and `processes.terminate`.

        Inputs:
            - `owner_scope` (Literal["current_user", "system_summary"], required): Process visibility scope (`'current_user'` or `'system_summary'`).
            - `name_filter` (Optional[str], optional, default None): Case-insensitive substring filter applied to process names.
            - `sort_by` (str, optional, default "cpu"): Sort order; must be `'cpu'`, `'memory'`, or `'name'`.
            - `cursor` (Optional[str], optional, default None): Opaque `'offset:<int>'` pagination token from a prior `processes.list` call.
            - `limit` (int, optional, default 25): Page size between 1 and 100 inclusive.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `processes` (list[dict]): Page of process summaries, each containing `process_ref` (str), `name` (str), `cpu_percent` (float), `memory_bytes` (int), and `app_association` (str | None).
            - `next_cursor` (str | None): Opaque cursor for fetching the next page, or `None` if no further results exist.
            Possible errors: INVALID_ARGUMENT, INVALID_CURSOR, plus standard validation errors.
        """
        sort_key = sort_by.lower().strip()
        if sort_key not in {"cpu", "memory", "name"}:
            return error_result(
                "INVALID_ARGUMENT",
                f"Unsupported sort_by value '{sort_by}'. Expected one of: cpu, memory, name.",
            )

        offset = 0
        if cursor is not None:
            if not cursor.startswith("offset:"):
                return error_result("INVALID_CURSOR", f"Invalid pagination cursor '{cursor}'.")
            try:
                offset = int(cursor.split(":", 1)[1])
            except ValueError:
                return error_result("INVALID_CURSOR", f"Invalid pagination cursor '{cursor}'.")
            if offset < 0:
                return error_result("INVALID_CURSOR", f"Invalid pagination cursor '{cursor}'.")

        filtered = [p for p in _DUMMY_PROCESSES if p["owner_scope"] == owner_scope]
        if name_filter:
            needle = name_filter.lower()
            filtered = [p for p in filtered if needle in p["name"].lower()]

        if sort_key == "cpu":
            filtered.sort(key=lambda p: p["cpu_percent"], reverse=True)
        elif sort_key == "memory":
            filtered.sort(key=lambda p: p["memory_bytes"], reverse=True)
        else:
            filtered.sort(key=lambda p: p["name"].lower())

        page = filtered[offset : offset + limit]
        next_cursor = (
            f"offset:{offset + limit}" if (offset + limit) < len(filtered) else None
        )

        items = [
            {
                "process_ref": p["process_ref"],
                "name": p["name"],
                "cpu_percent": p["cpu_percent"],
                "memory_bytes": p["memory_bytes"],
                "app_association": p["app_association"],
            }
            for p in page
        ]

        return success_result(
            data={
                "processes": items,
                "next_cursor": next_cursor,
            },
            changed=False,
        )

    @mcp.tool(
        name="processes.get_details",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"processes", "R2"},
    )
    def get_process_details(
        process_ref: Annotated[
            str,
            Field(
                description=(
                    "Opaque process reference handle (e.g., 'proc_4120') obtained from "
                    "`processes.list`."
                )
            ),
        ],
    ) -> dict:
        """Retrieve detailed metadata and current resource metrics for a specific process.

        Risk Tier: R2 (User-data / privacy impact; omits full argv and environment variables by default).
        When to use: Call this tool after obtaining a `process_ref` from `processes.list` when you need the process start time, executable label, or parent application association.

        Inputs:
            - `process_ref` (str, required): Opaque process handle returned by `processes.list`.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `name` (str): Process executable name.
            - `owner_scope` (str): Scope owning the process (`'current_user'` or `'system_summary'`).
            - `start_time` (str): ISO-8601 UTC timestamp when the process started.
            - `cpu_percent` (float): Current CPU utilization percentage.
            - `memory_bytes` (int): Current memory usage in bytes.
            - `executable_label` (str): Human-readable label describing the executable or daemon.
            - `parent_app` (str | None): Reverse-DNS application ID if tied to a desktop app, otherwise `None`.
            Possible errors: NOT_FOUND, plus standard validation errors.
        """
        proc = _find_process(process_ref)
        if proc is None:
            return error_result(
                "NOT_FOUND",
                f"No process found for process_ref '{process_ref}'.",
            )

        return success_result(
            data={
                "name": proc["name"],
                "owner_scope": proc["owner_scope"],
                "start_time": proc["start_time"],
                "cpu_percent": proc["cpu_percent"],
                "memory_bytes": proc["memory_bytes"],
                "executable_label": proc["executable_label"],
                "parent_app": proc["parent_app"],
            },
            changed=False,
        )

    @mcp.tool(
        name="processes.get_resource_usage",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"processes", "R0"},
    )
    def get_process_resource_usage(
        process_ref: Annotated[
            str,
            Field(
                description=(
                    "Opaque process reference handle (e.g., 'proc_4120') obtained from "
                    "`processes.list`."
                )
            ),
        ],
        sample_window_seconds: Annotated[
            int,
            Field(
                description="Sampling window duration in seconds (integer 1-5, default 2).",
                ge=1,
                le=5,
            ),
        ] = 2,
    ) -> dict:
        """Sample CPU utilization, resident memory, and disk I/O throughput for a running process.

        Risk Tier: R0 (read-only, low sensitivity; performs non-mutating telemetry sampling without user confirmation).
        When to use: Call this tool after identifying a `process_ref` via `processes.list` when diagnosing high CPU load, memory pressure, or disk I/O bottlenecks.

        Inputs:
            - `process_ref` (str, required): Opaque process handle returned by `processes.list`.
            - `sample_window_seconds` (int, optional, default 2): Duration in seconds to sample metrics (1 to 5 inclusive).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `cpu_percent` (float): Sampled CPU utilization percentage over the sampling window.
            - `rss_bytes` (int): Resident Set Size (RSS) memory footprint in bytes.
            - `read_rate_bytes` (int): Disk read throughput in bytes per second.
            - `write_rate_bytes` (int): Disk write throughput in bytes per second.
            - `sample_time` (str): ISO-8601 UTC timestamp when the measurement was taken.
            Possible errors: NOT_FOUND, plus standard validation errors.
        """
        proc = _find_process(process_ref)
        if proc is None:
            return error_result(
                "NOT_FOUND",
                f"No process found for process_ref '{process_ref}'.",
            )

        # Apply slight deterministic variation for longer sample windows.
        cpu_sample = round(proc["cpu_percent"] + (sample_window_seconds - 2) * 0.1, 2)
        cpu_sample = max(0.0, cpu_sample)

        return success_result(
            data={
                "cpu_percent": cpu_sample,
                "rss_bytes": proc["rss_bytes"],
                "read_rate_bytes": proc["read_rate_bytes"],
                "write_rate_bytes": proc["write_rate_bytes"],
                "sample_time": "2026-11-28T14:24:58Z",
            },
            changed=False,
        )

    @mcp.tool(
        name="processes.terminate",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": True,
            "idempotentHint": False,
            "openWorldHint": False,
        },
        tags={"processes", "R2"},
    )
    def terminate_process(
        process_ref: Annotated[
            str,
            Field(
                description=(
                    "Opaque process reference handle (e.g., 'proc_4120') obtained from "
                    "`processes.list`; must belong to the 'current_user' scope."
                )
            ),
        ],
        confirmation_token: Annotated[
            str,
            Field(
                description=(
                    "Non-empty confirmation token authorizing process termination after explicit "
                    "user approval."
                )
            ),
        ],
        signal_profile: Annotated[
            Literal["graceful_only"],
            Field(
                description=(
                    "Termination signal profile. Only 'graceful_only' (SIGTERM-style graceful "
                    "shutdown) is supported; defaults to 'graceful_only'."
                )
            ),
        ] = "graceful_only",
    ) -> dict:
        """Request graceful termination of a current-user process after explicit user confirmation.

        Risk Tier: R2 (user-data impact; terminating a running process may discard unsaved work and requires a non-empty `confirmation_token` from the user).
        When to use: Call this tool only after obtaining a `process_ref` from `processes.list` and receiving explicit user confirmation to stop that process; do not call on `system_summary` processes, which are rejected with `PERMISSION_DENIED`.

        Inputs:
            - `process_ref` (str, required): Opaque process handle from `processes.list` in the `'current_user'` scope.
            - `confirmation_token` (str, required): Non-blank token confirming user authorization.
            - `signal_profile` (Literal["graceful_only"], optional, default "graceful_only"): Signal policy; only `'graceful_only'` is permitted.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `requested` (bool): Whether the graceful termination request was issued.
            - `exited` (bool): Whether the process exited after the graceful termination signal.
            Possible errors: CONFIRMATION_REQUIRED, NOT_FOUND, PERMISSION_DENIED, plus standard validation errors.
        """
        if not confirmation_token.strip():
            return error_result(
                "CONFIRMATION_REQUIRED",
                "A valid non-empty confirmation_token is required to terminate a process.",
            )

        proc = _find_process(process_ref)
        if proc is None:
            return error_result(
                "NOT_FOUND",
                f"No process found for process_ref '{process_ref}'.",
            )

        if proc["owner_scope"] != "current_user":
            return error_result(
                "PERMISSION_DENIED",
                f"Process '{process_ref}' is outside the current user's scope and cannot be terminated.",
            )

        return success_result(
            data={
                "requested": True,
                "exited": True,
            },
            changed=True,
        )
