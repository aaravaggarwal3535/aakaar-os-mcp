"""Application management tools for Aakaar OS MCP server."""

from __future__ import annotations

from typing import Annotated, Literal, Optional
from urllib.parse import urlparse
import uuid

from pydantic import Field

from aakaar_os.types import error_result, success_result


# Realistic dummy catalog of installed Linux desktop applications.
_DUMMY_APPS: list[dict] = [
    {
        "app_id": "org.mozilla.firefox",
        "display_name": "Firefox",
        "category": "network",
        "icon_ref": "icon://hicolor/scalable/apps/firefox.svg",
        "launchable": True,
        "system": False,
        "version": "132.0.2",
        "desktop_entry_id": "org.mozilla.firefox.desktop",
        "trust_label": "verified-repo",
        "keywords": ["browser", "web", "internet", "http", "https"],
    },
    {
        "app_id": "org.gnome.TextEditor",
        "display_name": "Text Editor",
        "category": "utilities",
        "icon_ref": "icon://hicolor/scalable/apps/org.gnome.TextEditor.svg",
        "launchable": True,
        "system": False,
        "version": "47.1",
        "desktop_entry_id": "org.gnome.TextEditor.desktop",
        "trust_label": "verified-os",
        "keywords": ["text", "editor", "notes", "plain", "txt"],
    },
    {
        "app_id": "org.libreoffice.Writer",
        "display_name": "LibreOffice Writer",
        "category": "office",
        "icon_ref": "icon://hicolor/scalable/apps/libreoffice-writer.svg",
        "launchable": True,
        "system": False,
        "version": "24.8.3",
        "desktop_entry_id": "libreoffice-writer.desktop",
        "trust_label": "verified-repo",
        "keywords": ["word", "document", "docx", "odt", "writer"],
    },
    {
        "app_id": "org.libreoffice.Calc",
        "display_name": "LibreOffice Calc",
        "category": "office",
        "icon_ref": "icon://hicolor/scalable/apps/libreoffice-calc.svg",
        "launchable": True,
        "system": False,
        "version": "24.8.3",
        "desktop_entry_id": "libreoffice-calc.desktop",
        "trust_label": "verified-repo",
        "keywords": ["spreadsheet", "excel", "csv", "xlsx", "calc"],
    },
    {
        "app_id": "org.gnome.Nautilus",
        "display_name": "Files",
        "category": "utilities",
        "icon_ref": "icon://hicolor/scalable/apps/org.gnome.Nautilus.svg",
        "launchable": True,
        "system": False,
        "version": "47.0",
        "desktop_entry_id": "org.gnome.Nautilus.desktop",
        "trust_label": "verified-os",
        "keywords": ["files", "file manager", "folders", "explorer"],
    },
    {
        "app_id": "org.gnome.Terminal",
        "display_name": "Terminal",
        "category": "system",
        "icon_ref": "icon://hicolor/scalable/apps/org.gnome.Terminal.svg",
        "launchable": True,
        "system": False,
        "version": "3.54.0",
        "desktop_entry_id": "org.gnome.Terminal.desktop",
        "trust_label": "verified-os",
        "keywords": ["shell", "bash", "console", "cli", "terminal"],
    },
    {
        "app_id": "org.gimp.GIMP",
        "display_name": "GNU Image Manipulation Program",
        "category": "graphics",
        "icon_ref": "icon://hicolor/scalable/apps/gimp.svg",
        "launchable": True,
        "system": False,
        "version": "2.10.38",
        "desktop_entry_id": "gimp.desktop",
        "trust_label": "verified-flatpak",
        "keywords": ["image", "photo", "editor", "graphics", "png"],
    },
    {
        "app_id": "org.videolan.VLC",
        "display_name": "VLC media player",
        "category": "audio-video",
        "icon_ref": "icon://hicolor/scalable/apps/vlc.svg",
        "launchable": True,
        "system": False,
        "version": "3.0.21",
        "desktop_entry_id": "vlc.desktop",
        "trust_label": "verified-repo",
        "keywords": ["video", "audio", "media", "player", "mp4"],
    },
    {
        "app_id": "org.mozilla.Thunderbird",
        "display_name": "Thunderbird",
        "category": "network",
        "icon_ref": "icon://hicolor/scalable/apps/thunderbird.svg",
        "launchable": True,
        "system": False,
        "version": "128.4.3",
        "desktop_entry_id": "org.mozilla.Thunderbird.desktop",
        "trust_label": "verified-repo",
        "keywords": ["email", "mail", "calendar", "mailto"],
    },
    {
        "app_id": "com.visualstudio.code",
        "display_name": "Visual Studio Code",
        "category": "development",
        "icon_ref": "icon://hicolor/scalable/apps/code.svg",
        "launchable": True,
        "system": False,
        "version": "1.95.3",
        "desktop_entry_id": "code.desktop",
        "trust_label": "third-party-signed",
        "keywords": ["ide", "code", "editor", "developer", "programming"],
    },
    {
        "app_id": "org.gnome.Settings",
        "display_name": "Settings",
        "category": "system",
        "icon_ref": "icon://hicolor/scalable/apps/org.gnome.Settings.svg",
        "launchable": True,
        "system": True,
        "version": "47.1",
        "desktop_entry_id": "org.gnome.Settings.desktop",
        "trust_label": "verified-os",
        "keywords": ["preferences", "control center", "system", "config"],
    },
    {
        "app_id": "org.freedesktop.impl.portal.desktop.gtk",
        "display_name": "XDG Desktop Portal GTK",
        "category": "system",
        "icon_ref": "icon://hicolor/scalable/apps/system-component.svg",
        "launchable": False,
        "system": True,
        "version": "1.15.1",
        "desktop_entry_id": "xdg-desktop-portal-gtk.desktop",
        "trust_label": "verified-os",
        "keywords": ["portal", "daemon", "background"],
    },
]

_APPS_BY_ID: dict[str, dict] = {app["app_id"]: app for app in _DUMMY_APPS}

_SCHEME_HANDLERS: dict[str, str] = {
    "http": "org.mozilla.firefox",
    "https": "org.mozilla.firefox",
    "mailto": "org.mozilla.Thunderbird",
    "file": "org.gnome.Nautilus",
}


def _find_app(app_id: str) -> Optional[dict]:
    """Return an app entry matching app_id (exact or case-insensitive)."""
    if app_id in _APPS_BY_ID:
        return _APPS_BY_ID[app_id]
    lowered = app_id.lower()
    for entry in _DUMMY_APPS:
        if entry["app_id"].lower() == lowered:
            return entry
    return None


def register_apps_tools(mcp):
    """Register apps tools on the FastMCP server."""

    @mcp.tool(
        name="apps.list_installed",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"apps", "R0"},
    )
    def list_installed(
        category: Annotated[
            Optional[str],
            Field(
                description=(
                    "Optional case-insensitive category filter, e.g. 'office', 'network', "
                    "'utilities', 'development', 'graphics', 'audio-video', or 'system' (default None)."
                )
            ),
        ] = None,
        include_system: Annotated[
            bool,
            Field(description="Whether to include system and internal background applications (default False)."),
        ] = False,
        cursor: Annotated[
            Optional[str],
            Field(
                description=(
                    "Opaque pagination cursor (e.g. 'offset:25') obtained from `next_cursor` "
                    "in a previous apps.list_installed response (default None)."
                )
            ),
        ] = None,
        limit: Annotated[
            int,
            Field(
                description="Maximum number of applications to return per page, bounded between 1 and 100 (default 25).",
                ge=1,
                le=100,
            ),
        ] = 25,
    ) -> dict:
        """List installed desktop applications with optional category filtering and pagination.

        Risk Tier: R0 (Read-only, low sensitivity; purely observational, no confirmation required).
        When to use: Call to browse installed applications or discover valid `app_id` values before calling `apps.get_details`, `apps.launch`, or `apps.open_uri`. If you already have a name or keyword to look up, `apps.search` is usually faster.

        Inputs:
            - `category` (Optional[str], optional, default None): Case-insensitive category filter (e.g. `'office'`, `'network'`, `'utilities'`, `'development'`, `'graphics'`, `'audio-video'`, `'system'`).
            - `include_system` (bool, optional, default False): Set True to include system and internal portal/daemon entries.
            - `cursor` (Optional[str], optional, default None): Opaque pagination cursor returned as `next_cursor` by a previous call.
            - `limit` (int, optional, default 25): Maximum applications to return per page (1 to 100 inclusive).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `apps` (list[dict]): Page of installed applications, each with `app_id` (str), `display_name` (str), `category` (str), `icon_ref` (str), and `launchable` (bool).
            - `next_cursor` (str, present only when more pages exist): Opaque cursor string to pass to a subsequent `apps.list_installed` call.
            Possible errors: INVALID_ARGUMENT (when `cursor` has an invalid format or negative offset), plus standard validation errors.
        """
        offset = 0
        if cursor is not None:
            if not cursor.startswith("offset:"):
                return error_result("INVALID_ARGUMENT", f"Invalid pagination cursor '{cursor}'.")
            try:
                offset = int(cursor.split(":", 1)[1])
                if offset < 0:
                    raise ValueError
            except ValueError:
                return error_result("INVALID_ARGUMENT", f"Invalid pagination cursor '{cursor}'.")

        filtered = [
            app
            for app in _DUMMY_APPS
            if (include_system or not app["system"])
            and (category is None or app["category"].lower() == category.lower())
        ]

        page = filtered[offset : offset + limit]
        apps_out = [
            {
                "app_id": app["app_id"],
                "display_name": app["display_name"],
                "category": app["category"],
                "icon_ref": app["icon_ref"],
                "launchable": app["launchable"],
            }
            for app in page
        ]

        next_offset = offset + len(page)
        data: dict = {"apps": apps_out}
        if next_offset < len(filtered):
            data["next_cursor"] = f"offset:{next_offset}"

        return success_result(data=data, changed=False)

    @mcp.tool(
        name="apps.search",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"apps", "R0"},
    )
    def search_apps(
        query: Annotated[
            str,
            Field(
                description="Non-empty case-insensitive search query matched against application display name, app_id, or keywords.",
                min_length=1,
            ),
        ],
        category: Annotated[
            Optional[str],
            Field(description="Optional case-insensitive category filter to narrow results (default None)."),
        ] = None,
        limit: Annotated[
            int,
            Field(
                description="Maximum number of matching applications to return, bounded between 1 and 50 (default 10).",
                ge=1,
                le=50,
            ),
        ] = 10,
    ) -> dict:
        """Search installed applications by name, ID, or keyword.

        Risk Tier: R0 (Read-only, low sensitivity; purely observational, no confirmation required).
        When to use: Call to resolve a user-provided app name or task keyword (e.g. 'browser', 'editor', 'firefox') into an exact `app_id` before calling `apps.get_details` or `apps.launch`. If `ambiguous` is True, clarify with the user or inspect `apps.get_details` before launching.

        Inputs:
            - `query` (str, required): Non-empty case-insensitive search string matched against `display_name`, `app_id`, and application keywords.
            - `category` (Optional[str], optional, default None): Optional case-insensitive category filter to restrict matches.
            - `limit` (int, optional, default 10): Maximum number of matching applications to return (1 to 50 inclusive).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `results` (list[dict]): Matching applications (up to `limit`), each with `app_id` (str), `display_name` (str), and `match_reason` (str).
            - `ambiguous` (bool): True when more than one application matched within the returned results.
            Possible errors: INVALID_ARGUMENT (when `query` is blank/whitespace-only), plus standard validation errors.
        """
        needle = query.strip().lower()
        if not needle:
            return error_result("INVALID_ARGUMENT", "Search query must not be empty.")

        matches: list[dict] = []
        for app in _DUMMY_APPS:
            if category is not None and app["category"].lower() != category.lower():
                continue

            name_lower = app["display_name"].lower()
            id_lower = app["app_id"].lower()
            reason: Optional[str] = None

            if name_lower == needle:
                reason = "display_name exact match"
            elif needle in name_lower:
                reason = "display_name substring match"
            elif needle in id_lower:
                reason = "app_id match"
            elif any(needle in kw for kw in app["keywords"]):
                reason = "keyword match"

            if reason is not None:
                matches.append(
                    {
                        "app_id": app["app_id"],
                        "display_name": app["display_name"],
                        "match_reason": reason,
                    }
                )

        truncated = matches[:limit]
        return success_result(
            data={
                "results": truncated,
                "ambiguous": len(truncated) > 1,
            },
            changed=False,
        )

    @mcp.tool(
        name="apps.get_details",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"apps", "R0"},
    )
    def get_app_details(
        app_id: Annotated[
            str,
            Field(
                description=(
                    "Installed desktop application identifier (e.g. 'org.mozilla.firefox'), matched case-insensitively. "
                    "Obtain valid IDs from apps.list_installed or apps.search."
                ),
                min_length=1,
            ),
        ],
    ) -> dict:
        """Retrieve detailed metadata for an installed desktop application.

        Risk Tier: R0 (Read-only, low sensitivity; purely observational, no confirmation required).
        When to use: Call after obtaining an `app_id` from `apps.list_installed` or `apps.search` to verify version, trust provenance (`trust_label`), `.desktop` entry ID, or whether `launch_capable` is True before launching. Do not guess `app_id` strings; search first if unknown.

        Inputs:
            - `app_id` (str, required): Non-empty desktop application ID (matched case-insensitively) obtained from `apps.list_installed` or `apps.search`.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `name` (str): Human-readable display name of the application.
            - `app_id` (str): Canonical installed desktop application identifier.
            - `version` (str): Installed application version string.
            - `desktop_entry_id` (str): Associated `.desktop` entry filename.
            - `trust_label` (str): Package provenance classification (e.g. `'verified-os'`, `'verified-repo'`, `'verified-flatpak'`, `'third-party-signed'`).
            - `launch_capable` (bool): Whether the application can be directly launched.
            Possible errors: NOT_FOUND (when `app_id` is not installed), plus standard validation errors.
        """
        app = _find_app(app_id)
        if app is None:
            return error_result("NOT_FOUND", f"Application '{app_id}' is not installed.")

        return success_result(
            data={
                "name": app["display_name"],
                "app_id": app["app_id"],
                "version": app["version"],
                "desktop_entry_id": app["desktop_entry_id"],
                "trust_label": app["trust_label"],
                "launch_capable": app["launchable"],
            },
            changed=False,
        )

    @mcp.tool(
        name="apps.launch",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
        tags={"apps", "R1"},
    )
    def launch_app(
        app_id: Annotated[
            str,
            Field(
                description=(
                    "Installed desktop application identifier to launch (e.g. 'org.mozilla.firefox'). "
                    "Obtain valid IDs from apps.list_installed or apps.search."
                ),
                min_length=1,
            ),
        ],
        file_handles: Annotated[
            Optional[list[str]],
            Field(
                description=(
                    "Optional list of opaque file handles (obtained from files.search or files.list_directory) "
                    "to pass to the application on launch (default None)."
                )
            ),
        ] = None,
        workspace_hint: Annotated[
            Optional[str],
            Field(
                description="Optional target workspace name or index hint where the app window should open (default None)."
            ),
        ] = None,
    ) -> dict:
        """Launch an installed desktop application, optionally with file handles or a workspace hint.

        Risk Tier: R1 (Reversible user session action; launches an allowlisted desktop entry without shell commands).
        When to use: Call when the user wants to start an installed application, optionally opening specific files via opaque `file_handles` from `files.search` or `files.list_directory`. Obtain `app_id` via `apps.search` or `apps.list_installed` first, and avoid launching non-launchable system components.

        Inputs:
            - `app_id` (str, required): Non-empty desktop application identifier obtained from `apps.list_installed` or `apps.search`.
            - `file_handles` (Optional[list[str]], optional, default None): Optional list of opaque file handles to open with the application.
            - `workspace_hint` (Optional[str], optional, default None): Optional desktop workspace name or index hint.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `launch_state` (str): `'accepted'` when the launch is started, or `'failed'` when the target is a non-launchable system component (with `changed=False` and a warning).
            - `process_handle` (str | None): Opaque handle for the newly started process when accepted, or None if failed.
            - `display_name` (str): Human-readable display name of the application.
            Possible errors: NOT_FOUND (when `app_id` is not installed), plus standard validation errors.
        """
        app = _find_app(app_id)
        if app is None:
            return error_result("NOT_FOUND", f"Application '{app_id}' is not installed.")

        if not app["launchable"]:
            launch_state: Literal["accepted", "failed"] = "failed"
            return success_result(
                data={
                    "launch_state": launch_state,
                    "process_handle": None,
                    "display_name": app["display_name"],
                },
                changed=False,
                warnings=[f"Application '{app['app_id']}' is a non-launchable system component."],
            )

        _ = (file_handles, workspace_hint)
        launch_state = "accepted"
        process_handle = f"proc_{uuid.uuid4().hex[:10]}"
        return success_result(
            data={
                "launch_state": launch_state,
                "process_handle": process_handle,
                "display_name": app["display_name"],
            },
            changed=True,
        )

    @mcp.tool(
        name="apps.open_uri",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": True,
        },
        tags={"apps", "R1"},
    )
    def open_uri(
        uri: Annotated[
            str,
            Field(
                description=(
                    "URI with a valid scheme to open using a desktop handler, "
                    "e.g. 'https://example.com', 'mailto:user@example.com', or 'file:///...'."
                ),
                min_length=1,
            ),
        ],
        handler_app_id: Annotated[
            Optional[str],
            Field(
                description=(
                    "Optional explicit application ID (obtained from apps.list_installed or apps.search) "
                    "to handle the URI instead of the default scheme handler (default None)."
                )
            ),
        ] = None,
    ) -> dict:
        """Open a URI with the default or explicitly specified desktop handler application.

        Risk Tier: R1 (Reversible user session action; validates URI scheme and delegates to desktop default handler).
        When to use: Call when the user asks to open a web link, `mailto:` address, or `file://` URI in a desktop application. Supported default schemes are `http`, `https`, `mailto`, and `file`; pass `handler_app_id` (from `apps.list_installed` or `apps.search`) to override the default handler or handle custom schemes.

        Inputs:
            - `uri` (str, required): Non-empty URI containing a valid scheme (e.g. `'https://example.com'`).
            - `handler_app_id` (Optional[str], optional, default None): Optional explicit installed application ID to handle the URI instead of the default scheme handler.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `accepted` (bool): True if the URI was accepted for opening, or False if an explicit `handler_app_id` is non-launchable.
            - `handler` (str): Canonical `app_id` of the resolved default or explicit handler application.
            Possible errors: INVALID_ARGUMENT (when `uri` has no scheme), NOT_FOUND (when `handler_app_id` is not installed), UNSUPPORTED (when no default handler is registered for the URI scheme), plus standard validation errors.
        """
        parsed = urlparse(uri.strip())
        if not parsed.scheme:
            return error_result("INVALID_ARGUMENT", f"URI '{uri}' is missing a valid scheme.")

        scheme = parsed.scheme.lower()
        if handler_app_id is not None:
            app = _find_app(handler_app_id)
            if app is None:
                return error_result("NOT_FOUND", f"Handler application '{handler_app_id}' is not installed.")
            if not app["launchable"]:
                return success_result(
                    data={
                        "accepted": False,
                        "handler": app["app_id"],
                    },
                    changed=False,
                )
            resolved_handler = app["app_id"]
        else:
            resolved_handler = _SCHEME_HANDLERS.get(scheme)
            if resolved_handler is None:
                return error_result("UNSUPPORTED", f"No desktop handler registered for URI scheme '{scheme}'.")

        return success_result(
            data={
                "accepted": True,
                "handler": resolved_handler,
            },
            changed=True,
        )
