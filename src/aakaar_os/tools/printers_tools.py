"""Printer, notification, clipboard, and screen capture tools for Aakaar OS MCP server."""

from __future__ import annotations

from typing import Annotated, Literal, Optional
from pydantic import Field

from aakaar_os.types import error_result, success_result


_SAMPLE_PRINTERS = [
    {
        "printer_id": "hp-laserjet-pro-m404",
        "name": "HP LaserJet Pro M404dn",
        "state": "idle",
        "location_label": "Studio Desk",
        "is_default": True,
    },
    {
        "printer_id": "epson-ecotank-et2850",
        "name": "Epson EcoTank ET-2850",
        "state": "idle",
        "location_label": "Home Office Shelf",
        "is_default": False,
    },
    {
        "printer_id": "cups-pdf-virtual",
        "name": "CUPS-PDF Virtual Printer",
        "state": "idle",
        "location_label": "Local PDF Output",
        "is_default": False,
    },
]

_SAMPLE_JOBS = [
    {
        "job_id": "job-4102",
        "printer_id": "hp-laserjet-pro-m404",
        "document_name": "architecture-notes.pdf",
        "state": "printing",
        "submitted_at": "2026-11-28T19:42:10+05:30",
    },
    {
        "job_id": "job-4101",
        "printer_id": "hp-laserjet-pro-m404",
        "document_name": "invoice-2026-11.pdf",
        "state": "completed",
        "submitted_at": "2026-11-28T18:15:04+05:30",
    },
    {
        "job_id": "job-4099",
        "printer_id": "epson-ecotank-et2850",
        "document_name": "diagram-poster.png",
        "state": "pending",
        "submitted_at": "2026-11-28T19:48:33+05:30",
    },
]


def register_printers_tools(mcp):
    """Register printers, notifications, clipboard, and screen capture tools on the FastMCP server."""

    @mcp.tool(
        name="printers.list",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"printers", "R0"},
    )
    def list_printers() -> dict:
        """List all configured printers along with their states and default flag.

        Risk Tier: R0 (read-only device enumeration; no state changes).
        When to use: Call first to discover valid `printer_id` handles and locate the default printer before calling `printers.get_status`, `printers.list_jobs`, or `printers.print_file`.

        Inputs:
            None (takes no arguments).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `printers` (list[dict]): Configured printers, each with `printer_id` (str), `name` (str), `state` (str), `location_label` (str), and `is_default` (bool).
            Possible errors: Standard validation errors only.
        """
        return success_result(
            data={
                "printers": _SAMPLE_PRINTERS,
            },
            changed=False,
        )

    @mcp.tool(
        name="printers.get_status",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"printers", "R0"},
    )
    def get_status(
        printer_id: Annotated[
            str,
            Field(
                description="Non-empty identifier of the printer to query (e.g. 'hp-laserjet-pro-m404'), obtained from `printers.list`."
            ),
        ],
    ) -> dict:
        """Retrieve current status, active queue depth, and error summary for a printer.

        Risk Tier: R0 (read-only printer status check; no state changes).
        When to use: Call with a `printer_id` from `printers.list` to confirm a printer is ready and check queued jobs before submitting a print job.

        Inputs:
            - `printer_id` (str, required): Non-empty printer identifier from `printers.list`.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `state` (str): Current printer state (e.g. `"idle"`, `"printing"`).
            - `queue_count` (int): Number of `"pending"` or `"printing"` jobs queued for this printer.
            - `error_summary` (Optional[str]): Error description if the printer is in an error state, otherwise `None`.
            Possible errors: INVALID_ARGUMENT, plus standard validation errors.
        """
        if not printer_id.strip():
            return error_result("INVALID_ARGUMENT", "printer_id must not be empty.")

        matched = next((p for p in _SAMPLE_PRINTERS if p["printer_id"] == printer_id), None)
        queue_count = sum(
            1
            for j in _SAMPLE_JOBS
            if j["printer_id"] == printer_id and j["state"] in {"pending", "printing"}
        )

        return success_result(
            data={
                "state": matched["state"] if matched else "idle",
                "queue_count": queue_count,
                "error_summary": None,
            },
            changed=False,
        )

    @mcp.tool(
        name="printers.list_jobs",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"printers", "R2"},
    )
    def list_jobs(
        printer_id: Annotated[
            Optional[str],
            Field(
                description="Optional `printer_id` from `printers.list` to filter jobs to a single printer; defaults to None (all printers)."
            ),
        ] = None,
        state_filter: Annotated[
            Optional[str],
            Field(
                description="Optional case-insensitive job state filter (e.g. 'pending', 'printing', 'completed'); defaults to None (all states)."
            ),
        ] = None,
        limit: Annotated[
            int,
            Field(
                description="Maximum number of print job entries to return, between 1 and 100 inclusive; defaults to 25.",
                ge=1,
                le=100,
            ),
        ] = 25,
    ) -> dict:
        """List print queue jobs, optionally filtered by printer or job state.

        Risk Tier: R2 (User-data / privacy impact; document display names can be private, scoped to current user).
        When to use: Call to check job progress or look up an exact `job_id` before calling `printers.cancel_job`.

        Inputs:
            - `printer_id` (Optional[str], optional, default=None): Printer identifier filter from `printers.list`.
            - `state_filter` (Optional[str], optional, default=None): Case-insensitive job state filter (e.g. `"pending"`, `"printing"`, `"completed"`).
            - `limit` (int, optional, default=25): Maximum jobs to return (1–100).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `jobs` (list[dict]): Matching jobs, each with `job_id` (str), `document_name` (str), `state` (str), and `submitted_at` (str).
            Possible errors: Standard validation errors only.
        """
        jobs = _SAMPLE_JOBS
        if printer_id:
            jobs = [j for j in jobs if j["printer_id"] == printer_id]
        if state_filter:
            sf = state_filter.strip().lower()
            jobs = [j for j in jobs if j["state"].lower() == sf]

        return success_result(
            data={
                "jobs": [
                    {
                        "job_id": j["job_id"],
                        "document_name": j["document_name"],
                        "state": j["state"],
                        "submitted_at": j["submitted_at"],
                    }
                    for j in jobs[:limit]
                ],
            },
            changed=False,
        )

    @mcp.tool(
        name="printers.print_file",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
        tags={"printers", "R2"},
    )
    def print_file(
        file_handle: Annotated[
            str,
            Field(
                description="Non-empty file handle (from file search/info tools) or filesystem path of the document to print."
            ),
        ],
        printer_id: Annotated[
            str,
            Field(
                description="Non-empty target `printer_id` obtained from `printers.list`."
            ),
        ],
        copies: Annotated[
            int,
            Field(
                description="Number of copies to print, between 1 and 10 inclusive; defaults to 1.",
                ge=1,
                le=10,
            ),
        ] = 1,
        duplex: Annotated[
            bool,
            Field(
                description="Whether to print double-sided (duplex); defaults to False."
            ),
        ] = False,
        page_range: Annotated[
            Optional[str],
            Field(
                description="Optional page range specification (e.g. '1-4,7'); defaults to None (all pages)."
            ),
        ] = None,
    ) -> dict:
        """Submit a document print job to a configured printer.

        Risk Tier: R2 (produces physical or virtual print output and consumes consumables; confirm target printer, file, and copy count with the user).
        When to use: Call after obtaining a valid `printer_id` from `printers.list` and confirming the document and print options; do not repeat blindly because each call queues a new job.

        Inputs:
            - `file_handle` (str, required): Non-empty file handle or path to print.
            - `printer_id` (str, required): Non-empty target printer ID from `printers.list`.
            - `copies` (int, optional, default=1): Copy count (1–10).
            - `duplex` (bool, optional, default=False): Enable double-sided printing.
            - `page_range` (Optional[str], optional, default=None): Page range string (e.g. `"1-4,7"`).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `job_id` (str): Assigned print job identifier.
            - `accepted` (bool): Whether the job was accepted into the print queue.
            - `printer` (str): Target `printer_id` that accepted the job.
            Possible errors: INVALID_ARGUMENT, plus standard validation errors.
        """
        if not file_handle.strip() or not printer_id.strip():
            return error_result("INVALID_ARGUMENT", "file_handle and printer_id must not be empty.")

        return success_result(
            data={
                "job_id": "job-4103",
                "accepted": True,
                "printer": printer_id,
            },
            changed=True,
        )

    @mcp.tool(
        name="printers.cancel_job",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": True,
            "idempotentHint": False,
            "openWorldHint": False,
        },
        tags={"printers", "R2"},
    )
    def cancel_job(
        job_id: Annotated[
            str,
            Field(
                description="Non-empty identifier of the print job to cancel (e.g. 'job-4102'), obtained from `printers.list_jobs` or `printers.print_file`."
            ),
        ],
        confirmation_token: Annotated[
            Optional[str],
            Field(
                description="Optional confirmation token for auditing or confirming cancellation of active print jobs; defaults to None."
            ),
        ] = None,
    ) -> dict:
        """Cancel a pending or actively printing print job.

        Risk Tier: R2 (destructive queue action; terminates an in-flight or queued print job, confirm if the job may belong to another user or task).
        When to use: Call with a `job_id` obtained from `printers.list_jobs` or `printers.print_file` when the user wants to abort a print job.

        Inputs:
            - `job_id` (str, required): Non-empty print job identifier.
            - `confirmation_token` (Optional[str], optional, default=None): Optional cancellation confirmation token.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `cancel_result` (str): Outcome of the cancellation request (e.g. `"cancelled"`).
            - `final_state` (str): Final state of the print job (e.g. `"cancelled"`).
            Possible errors: INVALID_ARGUMENT, plus standard validation errors.
        """
        if not job_id.strip():
            return error_result("INVALID_ARGUMENT", "job_id must not be empty.")

        return success_result(
            data={
                "cancel_result": "cancelled",
                "final_state": "cancelled",
            },
            changed=True,
        )

    @mcp.tool(
        name="notifications.send",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
        tags={"notifications", "R1"},
    )
    def send_notification(
        title: Annotated[
            str,
            Field(
                description="Non-empty heading text displayed in the desktop notification."
            ),
        ],
        body: Annotated[
            str,
            Field(
                description="Message body text displayed beneath the notification title."
            ),
        ],
        urgency: Annotated[
            Literal["low", "normal"],
            Field(
                description="Notification urgency level, either 'low' or 'normal'; defaults to 'normal'."
            ),
        ] = "normal",
        action_ids: Annotated[
            Optional[list[str]],
            Field(
                description="Optional list of action button identifiers attached to the notification; defaults to None."
            ),
        ] = None,
    ) -> dict:
        """Send a desktop notification to the active user session.

        Risk Tier: R1 (low-risk UI mutation; surfaces a visible alert in the user's desktop session without modifying files or settings).
        When to use: Call when the user requests a reminder/alert or when an asynchronous task needs to notify the user on the desktop; avoid spamming repeated notifications.

        Inputs:
            - `title` (str, required): Non-empty notification heading.
            - `body` (str, required): Notification message body.
            - `urgency` (Literal["low", "normal"], optional, default="normal"): Display urgency level.
            - `action_ids` (Optional[list[str]], optional, default=None): Optional action button IDs.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `accepted` (bool): Whether the notification daemon accepted the notification.
            - `notification_id` (str): Assigned notification identifier.
            Possible errors: INVALID_ARGUMENT, plus standard validation errors.
        """
        if not title.strip():
            return error_result("INVALID_ARGUMENT", "Notification title must not be empty.")

        return success_result(
            data={
                "accepted": True,
                "notification_id": "notif_92a4c710",
            },
            changed=True,
        )

    @mcp.tool(
        name="clipboard.read",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"clipboard", "R2"},
    )
    def clipboard_read(
        format: Annotated[
            Literal["text"],
            Field(
                description="Clipboard representation format to read; currently only 'text' is supported and defaults to 'text'."
            ),
        ] = "text",
        max_bytes: Annotated[
            int,
            Field(
                description="Maximum UTF-8 byte length to return from the clipboard, between 1 and 1048576 (1 MiB) inclusive; defaults to 4096.",
                ge=1,
                le=1_048_576,
            ),
        ] = 4096,
    ) -> dict:
        """Read current text contents from the desktop clipboard.

        Risk Tier: R2 (User-data / privacy impact; explicit user request only, never polled or logged, secrets redacted where feasible).
        When to use: Call only when the user explicitly asks to inspect, summarize, or use what is currently copied to their clipboard.

        Inputs:
            - `format` (Literal["text"], optional, default="text"): Clipboard format to read.
            - `max_bytes` (int, optional, default=4096): Byte cap on returned UTF-8 text (1–1048576).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `text` (str): Clipboard UTF-8 text content, truncated to `max_bytes` if necessary.
            - `content_type` (str): MIME type of the returned text (e.g. `"text/plain;charset=utf-8"`).
            - `truncated` (bool): Whether the clipboard payload exceeded `max_bytes` and was truncated.
            Possible errors: Standard validation errors only.
        """
        sample_text = "https://docs.python.org/3/library/asyncio.html"
        encoded = sample_text.encode("utf-8")
        truncated = len(encoded) > max_bytes
        if truncated:
            sample_text = encoded[:max_bytes].decode("utf-8", errors="ignore")

        return success_result(
            data={
                "text": sample_text,
                "content_type": "text/plain;charset=utf-8",
                "truncated": truncated,
            },
            changed=False,
        )

    @mcp.tool(
        name="clipboard.write",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": True,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"clipboard", "R2"},
    )
    def clipboard_write(
        text: Annotated[
            str,
            Field(
                description="Plain-text content to place onto the desktop clipboard (overwrites existing clipboard contents)."
            ),
        ],
        expires_after_seconds: Annotated[
            Optional[int],
            Field(
                description="Optional time-to-live in seconds (>= 1) after which clipboard content is automatically cleared; defaults to None (no automatic expiry).",
                ge=1,
            ),
        ] = None,
    ) -> dict:
        """Write text contents to the desktop clipboard, replacing prior contents.

        Risk Tier: R2 (User-data / privacy impact; explicit user request only, overwrites clipboard text without background monitoring).
        When to use: Call when the user explicitly asks to copy generated text, commands, or links to the clipboard.

        Inputs:
            - `text` (str, required): Text content to copy to the clipboard.
            - `expires_after_seconds` (Optional[int], optional, default=None): Auto-clear TTL in seconds (>= 1).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `written` (bool): Whether the text was written to the clipboard.
            - `expiry` (Optional[dict]): Auto-clear settings (`expires_after_seconds` (int) and `auto_clear` (bool)) if `expires_after_seconds` was set, otherwise `None`.
            Possible errors: Standard validation errors only.
        """
        expiry = (
            {
                "expires_after_seconds": expires_after_seconds,
                "auto_clear": True,
            }
            if expires_after_seconds is not None
            else None
        )

        return success_result(
            data={
                "written": True,
                "expiry": expiry,
            },
            changed=True,
        )

    @mcp.tool(
        name="screen.capture",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
        tags={"screen", "R2"},
    )
    def screen_capture(
        target: Annotated[
            Literal["active_window", "window", "area", "screen"],
            Field(
                description="Capture region scope; must be 'active_window', 'window', 'area', or 'screen'."
            ),
        ],
        reason: Annotated[
            str,
            Field(
                description="Non-empty human-readable explanation for why the screenshot is being captured, surfaced to the user for transparency."
            ),
        ],
        window_id: Annotated[
            Optional[str],
            Field(
                description="Window identifier required when `target` is 'window', obtained from window-listing tools; defaults to None."
            ),
        ] = None,
    ) -> dict:
        """Capture a screenshot of the screen, a selected area, or a window.

        Risk Tier: R2 (privacy-sensitive visual capture of on-screen content; must only be invoked with user awareness/request and a truthful `reason`).
        When to use: Call when the user asks to take a screenshot or inspect UI state visually; if `target` is `"window"`, obtain `window_id` from window-listing tools first.

        Inputs:
            - `target` (Literal["active_window", "window", "area", "screen"], required): Scope to capture.
            - `reason` (str, required): Non-empty justification surfaced for user transparency.
            - `window_id` (Optional[str], optional, default=None): Window ID when `target == "window"`.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `image_resource_ref` (str): Resource URI pointing to the captured PNG image.
            - `capture_time` (str): ISO 8601 timestamp when the screenshot was taken.
            - `target_scope` (dict): Capture details containing `target` (str), `window_id` (Optional[str]), and `resolution` (str).
            Possible errors: INVALID_ARGUMENT, plus standard validation errors.
        """
        if not reason.strip():
            return error_result("INVALID_ARGUMENT", "reason must not be empty.")

        return success_result(
            data={
                "image_resource_ref": "aakaar://captures/cap_20261128_195500.png",
                "capture_time": "2026-11-28T19:55:00+05:30",
                "target_scope": {
                    "target": target,
                    "window_id": window_id,
                    "resolution": "1920x1080",
                },
            },
            changed=False,
        )
