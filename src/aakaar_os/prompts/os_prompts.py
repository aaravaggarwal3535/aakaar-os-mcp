"""MCP prompts for Aakaar OS."""

from __future__ import annotations

from typing import Annotated, Optional

from fastmcp.prompts import Message
from pydantic import Field


def register_prompts(mcp) -> None:
    """Register all OS prompt templates on the FastMCP server."""

    @mcp.prompt(name="os.explain_system_status")
    def explain_system_status(
        focus_area: Annotated[
            Optional[str],
            Field(description="Optional subsystem to emphasize (e.g. 'cpu', 'memory', 'storage', 'battery', 'thermal')."),
        ] = None,
    ) -> list[Message]:
        """Guided diagnostic workflow to inspect and explain current Aakaar OS health in plain language.

        When to use: User-invoked prompt for summarizing OS status without changing any settings.
        Inputs:
            - `focus_area` (Optional[str], default=None): Specific subsystem to prioritize.
        Outputs:
            List containing one user `Message` instructing the assistant to inspect `os://system/overview`,
            `os://system/hardware`, and read-only `system.*` / `processes.*` tools.
        """
        focus_clause = (
            f"Pay particular attention to the '{focus_area}' subsystem."
            if focus_area
            else "Cover CPU, memory, thermal/power state, active services, and disk health."
        )
        return [
            Message(
                role="user",
                content=(
                    "Inspect the current Aakaar OS status using the `os://system/overview` and "
                    "`os://system/hardware` resources along with read-only system and process tools. "
                    f"{focus_clause} Summarize key metrics clearly, highlight any anomalies or resource "
                    "bottlenecks, and suggest safe next steps if needed."
                ),
            )
        ]

    @mcp.prompt(name="os.diagnose_network")
    def diagnose_network(
        interface_id: Annotated[
            Optional[str],
            Field(description="Optional interface ID (e.g. 'wlp0s20f3') or 'current'; omit to inspect all interfaces."),
        ] = None,
    ) -> list[Message]:
        """Guided read-only workflow to diagnose network connectivity, DNS, and gateway reachability.

        When to use: User-invoked prompt for troubleshooting Wi-Fi, Ethernet, DNS, or VPN issues. Does not auto-modify settings.
        Inputs:
            - `interface_id` (Optional[str], default=None): Specific interface ID or `'current'`.
        Outputs:
            List containing one user `Message` guiding read-only calls to `network.get_status`, `network.list_interfaces`, and `network.test_connectivity`.
        """
        target = (
            f"Focus diagnostics on network interface '{interface_id}'."
            if interface_id
            else "Inspect all active network interfaces and select the primary uplink."
        )
        return [
            Message(
                role="user",
                content=(
                    "Diagnose network health on Aakaar OS using read-only network tools. "
                    f"{target} Check interface link state, IP/DNS configuration, gateway reachability, "
                    "and signal quality (if wireless). Do not modify network settings or expose "
                    "credentials; present findings and ranked remediation options."
                ),
            )
        ]

    @mcp.prompt(name="os.organize_files")
    def organize_files(
        directory_handle: Annotated[
            str,
            Field(description="Opaque directory handle obtained from `files.search` or `files.list_directory`."),
        ],
        goal: Annotated[
            str,
            Field(description="User's organization objective (e.g. 'group PDFs by quarter and move old installers to trash')."),
        ],
    ) -> list[Message]:
        """Guided planning workflow to propose safe, reversible file-organization steps before execution.

        When to use: User-invoked prompt to plan moves, renames, or folder creation inside an approved directory handle.
        Inputs:
            - `directory_handle` (str, required): Opaque handle of the target directory.
            - `goal` (str, required): Desired organization outcome.
        Outputs:
            List containing one user `Message` instructing the assistant to preview all changes and ask for explicit confirmation before executing R2 file mutations.
        """
        return [
            Message(
                role="user",
                content=(
                    f"Inspect the contents of directory handle '{directory_handle}' using read-only "
                    "file listing and metadata tools/resources. Propose an organization plan that "
                    f"achieves the user's goal: \"{goal}\". Group proposed moves, renames, or archival "
                    "actions clearly, verify against `os://security/action-policy`, and wait for "
                    "explicit user confirmation before making any file changes."
                ),
            )
        ]

    @mcp.prompt(name="os.prepare_software_update")
    def prepare_software_update(
        update_scope: Annotated[
            Optional[str],
            Field(description="Optional scope filter such as 'security' or 'all'; omit to review all available updates."),
        ] = None,
    ) -> list[Message]:
        """Guided pre-update check to review pending updates, battery/AC state, and disk space before R3 installation.

        When to use: User-invoked prompt to build a safe update plan; installation still requires separate R3 tool calls and explicit confirmation.
        Inputs:
            - `update_scope` (Optional[str], default=None): Update scope (e.g. `'security'`, `'all'`).
        Outputs:
            List containing one user `Message` guiding calls to `packages.check_updates`, `packages.list_updates`, `power.get_status`, and `system.get_storage_overview`.
        """
        scope_clause = (
            f"Limit the update review to scope '{update_scope}'."
            if update_scope
            else "Review all pending system packages, Flatpaks, and security updates."
        )
        return [
            Message(
                role="user",
                content=(
                    "Prepare a pre-update readiness report for Aakaar OS. "
                    f"{scope_clause} Check available package updates, battery/AC power state, "
                    "available disk space, and running applications that may need a restart. "
                    "Do not install updates automatically; present a concise summary and ask for "
                    "confirmation before applying any R3 package changes."
                ),
            )
        ]

    @mcp.prompt(name="os.configure_display")
    def configure_display(
        display_id: Annotated[
            str,
            Field(description="Opaque display ID obtained from `display.get_configuration` (e.g. 'eDP-1', 'DP-1')."),
        ],
    ) -> list[Message]:
        """Guided workflow to inspect a connected display and plan reversible resolution, scaling, or brightness changes.

        When to use: User-invoked prompt for tuning monitor layout, scale, refresh rate, or brightness with rollback protection.
        Inputs:
            - `display_id` (str, required): Target display identifier.
        Outputs:
            List containing one user `Message` instructing the assistant to inspect `display.get_configuration`, `os://settings/catalog`, and `os://devices/{display_id}/summary`.
        """
        return [
            Message(
                role="user",
                content=(
                    f"Inspect display '{display_id}' using display tools and `os://settings/catalog` "
                    f"plus `os://devices/{display_id}/summary`. Report its current resolution, "
                    "refresh rate, scaling factor, orientation, and brightness/Night Light state. "
                    "Recommend optimal settings and confirm any layout or scaling changes with the user."
                ),
            )
        ]

    @mcp.prompt(name="os.review_running_apps")
    def review_running_apps(
        app_filter: Annotated[
            Optional[str],
            Field(description="Optional application name or reverse-DNS app_id filter; omit to review all running apps."),
        ] = None,
    ) -> list[Message]:
        """Guided workflow to summarize running desktop apps, open windows, and CPU/memory footprint.

        When to use: User-invoked prompt to inspect active apps and processes without exposing private window contents or process arguments.
        Inputs:
            - `app_filter` (Optional[str], default=None): Optional app filter string.
        Outputs:
            List containing one user `Message` guiding calls to `windows.list`, `processes.list`, and `os://apps/catalog`.
        """
        filter_clause = (
            f"Filter results to applications matching '{app_filter}'."
            if app_filter
            else "Include all running GUI applications and open windows."
        )
        return [
            Message(
                role="user",
                content=(
                    "Review currently running applications, open windows, and resource usage on "
                    f"Aakaar OS. {filter_clause} Cross-reference with `os://apps/catalog` and "
                    "summarize memory/CPU footprint, window states, and any unresponsive or idle "
                    "apps that the user might want to focus or close."
                ),
            )
        ]
