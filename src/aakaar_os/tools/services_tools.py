"""User systemd service tools for Aakaar OS MCP server."""

from __future__ import annotations

from typing import Annotated, Literal, Optional

from pydantic import Field

from aakaar_os.types import error_result, success_result


_DUMMY_SERVICES: list[dict] = [
    {
        "unit_id": "pipewire.service",
        "description": "PipeWire Multimedia Service",
        "active_state": "active",
        "sub_state": "running",
        "last_result": "success",
        "start_time": "2026-11-28T08:58:02Z",
        "status_summary": "Active (running) since 2026-11-28T08:58:02Z; processing 2 audio streams.",
        "controllable": True,
    },
    {
        "unit_id": "pipewire-pulse.service",
        "description": "PipeWire PulseAudio Compatibility Daemon",
        "active_state": "active",
        "sub_state": "running",
        "last_result": "success",
        "start_time": "2026-11-28T08:58:03Z",
        "status_summary": "Active (running); PulseAudio socket bound on /run/user/1000/pulse/native.",
        "controllable": True,
    },
    {
        "unit_id": "wireplumber.service",
        "description": "Multimedia Service Session Manager",
        "active_state": "active",
        "sub_state": "running",
        "last_result": "success",
        "start_time": "2026-11-28T08:58:03Z",
        "status_summary": "Active (running); default sink set to Built-in Audio Analog Stereo.",
        "controllable": True,
    },
    {
        "unit_id": "xdg-desktop-portal.service",
        "description": "Portal service for sandboxed desktop applications",
        "active_state": "active",
        "sub_state": "running",
        "last_result": "success",
        "start_time": "2026-11-28T08:58:10Z",
        "status_summary": "Active (running); GNOME and GTK portal backends registered.",
        "controllable": False,
    },
    {
        "unit_id": "gnome-keyring-daemon.service",
        "description": "GNOME Keyring Secret and SSH Agent",
        "active_state": "active",
        "sub_state": "running",
        "last_result": "success",
        "start_time": "2026-11-28T08:58:01Z",
        "status_summary": "Active (running); default login keyring unlocked.",
        "controllable": False,
    },
    {
        "unit_id": "syncthing.service",
        "description": "Syncthing - Open Source Continuous File Synchronization",
        "active_state": "inactive",
        "sub_state": "dead",
        "last_result": "success",
        "start_time": None,
        "status_summary": "Inactive (dead); stopped cleanly by user request.",
        "controllable": True,
    },
    {
        "unit_id": "tracker-miner-fs-3.service",
        "description": "Tracker file system data miner",
        "active_state": "active",
        "sub_state": "running",
        "last_result": "success",
        "start_time": "2026-11-28T08:58:18Z",
        "status_summary": "Active (running); indexed 18,420 files in ~/Documents and ~/Pictures.",
        "controllable": True,
    },
    {
        "unit_id": "backup-sync.service",
        "description": "Periodic encrypted user backup helper",
        "active_state": "failed",
        "sub_state": "failed",
        "last_result": "exit-code",
        "start_time": "2026-11-28T06:00:01Z",
        "status_summary": "Failed with result 'exit-code' (status=1/FAILURE); remote target unreachable.",
        "controllable": True,
    },
]

_SERVICE_BY_ID: dict[str, dict] = {
    svc["unit_id"]: svc for svc in _DUMMY_SERVICES
}

_DUMMY_LOGS: dict[str, list[dict]] = {
    "pipewire.service": [
        {
            "timestamp": "2026-11-28T08:58:02Z",
            "message_redacted": "Started PipeWire Multimedia Service for user [REDACTED_UID].",
        },
        {
            "timestamp": "2026-11-28T09:12:14Z",
            "message_redacted": "spa.alsa: Opened PCM device hw:0,0 (48000 Hz, 2 channels).",
        },
        {
            "timestamp": "2026-11-28T13:45:09Z",
            "message_redacted": "pw.node: Client org.mozilla.firefox connected audio stream #19.",
        },
    ],
    "backup-sync.service": [
        {
            "timestamp": "2026-11-28T06:00:01Z",
            "message_redacted": "Starting Periodic encrypted user backup helper...",
        },
        {
            "timestamp": "2026-11-28T06:00:04Z",
            "message_redacted": "Connecting to backup repository sftp://[REDACTED_HOST]/vault with key [REDACTED_KEY_ID].",
        },
        {
            "timestamp": "2026-11-28T06:00:19Z",
            "message_redacted": "ERROR: Connection timed out after 15s; aborting snapshot.",
        },
        {
            "timestamp": "2026-11-28T06:00:19Z",
            "message_redacted": "Main process exited, code=exited, status=1/FAILURE.",
        },
    ],
}


def _find_service(unit_id: str) -> Optional[dict]:
    return _SERVICE_BY_ID.get(unit_id)


def register_services_tools(mcp):
    """Register services tools on the FastMCP server."""

    @mcp.tool(
        name="services.list_user",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"services", "R0"},
    )
    def list_user_services(
        state_filter: Annotated[
            Optional[str],
            Field(
                description=(
                    "Optional case-insensitive filter on unit active_state (e.g., 'active', "
                    "'inactive', 'failed'). Defaults to None (all user units)."
                )
            ),
        ] = None,
        cursor: Annotated[
            Optional[str],
            Field(
                description=(
                    "Opaque pagination cursor (format 'offset:<int>') obtained from the "
                    "`next_cursor` field of a previous `services.list_user` call. Defaults to None."
                )
            ),
        ] = None,
        limit: Annotated[
            int,
            Field(
                description="Maximum number of user services to return per page (integer 1-100, default 25).",
                ge=1,
                le=100,
            ),
        ] = 25,
    ) -> dict:
        """List systemd user-session service units with optional state filtering and pagination.

        Risk Tier: R0 (read-only, low sensitivity; inspects user service inventory without mutating state or requiring confirmation).
        When to use: Call this tool to discover user systemd services, find failed or inactive units, and retrieve `unit_id` identifiers and `controllable` flags before calling `services.get_status`, `services.get_logs`, or `services.control_user`.

        Inputs:
            - `state_filter` (Optional[str], optional, default None): Case-insensitive `active_state` filter such as `'active'`, `'inactive'`, or `'failed'`.
            - `cursor` (Optional[str], optional, default None): Opaque `'offset:<int>'` pagination cursor from a previous `services.list_user` response.
            - `limit` (int, optional, default 25): Maximum units to return per page (1 to 100 inclusive).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `services` (list[dict]): Page of user service summaries, each containing `unit_id` (str), `description` (str), `active_state` (str), and `controllable` (bool).
            - `next_cursor` (str | None): Opaque cursor for fetching the next page, or `None` when at the end.
            Possible errors: INVALID_CURSOR, plus standard validation errors.
        """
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

        filtered = _DUMMY_SERVICES
        if state_filter:
            target_state = state_filter.lower().strip()
            filtered = [s for s in filtered if s["active_state"].lower() == target_state]

        page = filtered[offset : offset + limit]
        next_cursor = (
            f"offset:{offset + limit}" if (offset + limit) < len(filtered) else None
        )

        items = [
            {
                "unit_id": s["unit_id"],
                "description": s["description"],
                "active_state": s["active_state"],
                "controllable": s["controllable"],
            }
            for s in page
        ]

        return success_result(
            data={
                "services": items,
                "next_cursor": next_cursor,
            },
            changed=False,
        )

    @mcp.tool(
        name="services.get_status",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"services", "R0"},
    )
    def get_service_status(
        unit_id: Annotated[
            str,
            Field(
                description=(
                    "Exact systemd user unit identifier (e.g., 'pipewire.service') obtained "
                    "from `services.list_user`."
                )
            ),
        ],
    ) -> dict:
        """Inspect detailed lifecycle status and summary metrics for a systemd user service unit.

        Risk Tier: R0 (read-only, low sensitivity; no state mutation or user confirmation required).
        When to use: Call this tool after discovering a `unit_id` via `services.list_user` to check why a service failed, when it started, or its detailed sub-state before attempting recovery.

        Inputs:
            - `unit_id` (str, required): Exact systemd user unit identifier from `services.list_user`.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `active_state` (str): High-level unit state (e.g., `'active'`, `'inactive'`, `'failed'`).
            - `sub_state` (str): Unit-specific sub-state (e.g., `'running'`, `'dead'`, `'failed'`).
            - `last_result` (str): Outcome of the last unit execution (e.g., `'success'`, `'exit-code'`).
            - `start_time` (str | None): ISO-8601 UTC start timestamp, or `None` if never started/inactive.
            - `status_summary` (str): Human-readable systemd status summary line.
            Possible errors: NOT_FOUND, plus standard validation errors.
        """
        svc = _find_service(unit_id)
        if svc is None:
            return error_result(
                "NOT_FOUND",
                f"User service unit '{unit_id}' was not found.",
            )

        return success_result(
            data={
                "active_state": svc["active_state"],
                "sub_state": svc["sub_state"],
                "last_result": svc["last_result"],
                "start_time": svc["start_time"],
                "status_summary": svc["status_summary"],
            },
            changed=False,
        )

    @mcp.tool(
        name="services.control_user",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": True,
            "idempotentHint": False,
            "openWorldHint": False,
        },
        tags={"services", "R2"},
    )
    def control_user_service(
        unit_id: Annotated[
            str,
            Field(
                description=(
                    "Exact systemd user unit identifier (e.g., 'syncthing.service') obtained "
                    "from `services.list_user`; unit must have `controllable=True`."
                )
            ),
        ],
        action: Annotated[
            Literal["start", "stop", "restart"],
            Field(
                description=(
                    "Lifecycle action to execute on the unit: 'start', 'stop', or 'restart'."
                )
            ),
        ],
        confirmation_token: Annotated[
            Optional[str],
            Field(
                description=(
                    "Optional confirmation token for disruptive unit actions ('stop' or "
                    "'restart'). Must be non-blank if provided; defaults to None."
                )
            ),
        ] = None,
    ) -> dict:
        """Start, stop, or restart a controllable systemd user service unit.

        Risk Tier: R2 (disruptive to user-session background services and active workflows; confirm `'stop'` and `'restart'` actions with the user before proceeding).
        When to use: Call this tool to start an inactive service or stop/restart a controllable user service whose `unit_id` and `controllable=True` status were verified via `services.list_user`; session-managed units with `controllable=False` are rejected with `PERMISSION_DENIED`.

        Inputs:
            - `unit_id` (str, required): Exact systemd user unit identifier from `services.list_user`.
            - `action` (Literal["start", "stop", "restart"], required): Unit lifecycle operation to perform.
            - `confirmation_token` (Optional[str], optional, default None): Optional user confirmation token for `'stop'` or `'restart'`; if supplied, cannot be blank whitespace.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `job_id` (str): Server-assigned systemd job identifier for the queued control action.
            - `accepted` (bool): Whether the control request was accepted by the user service manager.
            - `final_status` (str): Resulting unit state (`'inactive'` for `'stop'`, `'active'` for `'start'` or `'restart'`).
            Possible errors: NOT_FOUND, PERMISSION_DENIED, INVALID_ARGUMENT, plus standard validation errors.
        """
        svc = _find_service(unit_id)
        if svc is None:
            return error_result(
                "NOT_FOUND",
                f"User service unit '{unit_id}' was not found.",
            )

        if not svc["controllable"]:
            return error_result(
                "PERMISSION_DENIED",
                f"User service unit '{unit_id}' is managed by the desktop session and cannot be controlled directly.",
            )

        if action in {"stop", "restart"} and confirmation_token is not None and not confirmation_token.strip():
            return error_result(
                "INVALID_ARGUMENT",
                "confirmation_token cannot be blank when provided.",
            )

        final_status = "inactive" if action == "stop" else "active"
        job_id = f"job_user_{abs(hash((unit_id, action))) % 9000 + 1000}"

        return success_result(
            data={
                "job_id": job_id,
                "accepted": True,
                "final_status": final_status,
            },
            changed=True,
        )

    @mcp.tool(
        name="services.get_logs",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"services", "R2"},
    )
    def get_service_logs(
        unit_id: Annotated[
            str,
            Field(
                description=(
                    "Exact systemd user unit identifier (e.g., 'backup-sync.service') obtained "
                    "from `services.list_user`."
                )
            ),
        ],
        since: Annotated[
            Optional[str],
            Field(
                description=(
                    "Optional lower bound for log entries: either an ISO-8601 UTC timestamp "
                    "(e.g., '2026-11-28T06:00:00Z') or a short relative duration (e.g., '1h'). "
                    "Defaults to None."
                )
            ),
        ] = None,
        limit: Annotated[
            int,
            Field(
                description="Maximum number of redacted log lines to return (integer 1-100, default 50).",
                ge=1,
                le=100,
            ),
        ] = 50,
    ) -> dict:
        """Retrieve redacted journal log entries for a systemd user service unit.

        Risk Tier: R2 (User-data / privacy impact; redacts tokens, environment values, and personal data).
        When to use: Call this tool after obtaining a `unit_id` from `services.list_user` to diagnose unit errors, timeouts, or startup behavior without exposing raw credentials or private host details.

        Inputs:
            - `unit_id` (str, required): Exact systemd user unit identifier from `services.list_user`.
            - `since` (Optional[str], optional, default None): Optional ISO-8601 timestamp or relative window (e.g., `'1h'`) to filter log entries.
            - `limit` (int, optional, default 50): Maximum log entries to return (1 to 100 inclusive).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `lines` (list[dict]): Ordered redacted log entries, each containing `timestamp` (str) and `message_redacted` (str).
            - `truncated` (bool): `True` if matching log entries exceeded `limit` and were truncated, otherwise `False`.
            Possible errors: NOT_FOUND, plus standard validation errors.
        """
        svc = _find_service(unit_id)
        if svc is None:
            return error_result(
                "NOT_FOUND",
                f"User service unit '{unit_id}' was not found.",
            )

        base_lines = _DUMMY_LOGS.get(
            unit_id,
            [
                {
                    "timestamp": svc["start_time"] or "2026-11-28T08:58:10Z",
                    "message_redacted": f"Unit {unit_id} entered state '{svc['active_state']}' ({svc['sub_state']}).",
                },
                {
                    "timestamp": "2026-11-28T12:15:00Z",
                    "message_redacted": f"{svc['description']} heartbeat OK for user [REDACTED_USER].",
                },
            ],
        )

        if since:
            filtered = [line for line in base_lines if line["timestamp"] >= since]
            # Fall back to base_lines if since is a relative duration like '1h'
            if not filtered and not since[0].isdigit():
                filtered = base_lines
            elif not filtered and len(since) <= 4:
                filtered = base_lines
        else:
            filtered = base_lines

        sliced = filtered[:limit]
        truncated = len(filtered) > limit

        return success_result(
            data={
                "lines": sliced,
                "truncated": truncated,
            },
            changed=False,
        )
