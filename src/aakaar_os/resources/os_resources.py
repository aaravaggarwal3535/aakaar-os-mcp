"""MCP resources for Aakaar OS."""

from __future__ import annotations

import json
from typing import Annotated

from pydantic import Field

from aakaar_os.config import (
    DEFAULT_PAGINATION_LIMIT,
    MAX_COPIES_PRINT,
    MAX_FILE_READ_BYTES,
    MAX_LOG_LINES,
    MAX_SAMPLE_WINDOW_SECONDS,
    MAX_SEARCH_RESULTS,
    PROTOCOL_VERSION,
    SERVER_NAME,
    SERVER_VERSION,
    RiskTier,
)


def register_resources(mcp) -> None:
    """Register all OS resources and resource templates on the FastMCP server."""

    @mcp.resource("os://system/overview", mime_type="application/json")
    def get_system_overview() -> str:
        """Read-only sanitized OS release, kernel, desktop session, uptime, and server capability limits.

        When to read: Use as application-controlled context to understand the OS distribution,
        active desktop environment, enabled subsystems, and global server bounds before calling tools.
        Reading this resource never mutates state and never exposes serials or secrets.

        Returns JSON containing:
        - `server`: `{name, version, protocol_version}`
        - `os`: `{name, version, pretty_name, id, kernel, architecture, hostname, uptime_seconds}`
        - `desktop`: `{environment, version, session_type, compositor, locale, timezone}`
        - `capabilities`: `{subsystems[], limits{max_search_results, max_log_lines, max_file_read_bytes, ...}}`
        """
        payload = {
            "server": {
                "name": SERVER_NAME,
                "version": SERVER_VERSION,
                "protocol_version": PROTOCOL_VERSION,
            },
            "os": {
                "name": "Aakaar OS",
                "version": "24.04 LTS",
                "pretty_name": "Aakaar OS 24.04.1 LTS (Jammy/Noble Desktop)",
                "id": "aakaar",
                "kernel": "6.8.0-49-generic",
                "architecture": "x86_64",
                "hostname": "aakaar-workstation",
                "uptime_seconds": 184320,
            },
            "desktop": {
                "environment": "GNOME",
                "version": "46.2",
                "session_type": "wayland",
                "compositor": "mutter",
                "locale": "en_US.UTF-8",
                "timezone": "UTC",
            },
            "capabilities": {
                "subsystems": [
                    "system",
                    "apps",
                    "windows",
                    "files",
                    "processes",
                    "services",
                    "display",
                    "audio",
                    "media",
                    "accessibility",
                    "network",
                    "bluetooth",
                    "power",
                    "packages",
                    "printers",
                ],
                "limits": {
                    "max_search_results": MAX_SEARCH_RESULTS,
                    "max_log_lines": MAX_LOG_LINES,
                    "max_file_read_bytes": MAX_FILE_READ_BYTES,
                    "max_sample_window_seconds": MAX_SAMPLE_WINDOW_SECONDS,
                    "max_copies_print": MAX_COPIES_PRINT,
                    "default_pagination_limit": DEFAULT_PAGINATION_LIMIT,
                },
            },
        }
        return json.dumps(payload, indent=2)

    @mcp.resource("os://system/hardware", mime_type="application/json")
    def get_system_hardware() -> str:
        """Read-only sanitized CPU, memory, GPU, and connected display hardware summary.

        When to read: Use to answer hardware specification questions (CPU cores, RAM size, GPU model,
        monitor resolutions) without running mutating calls. Unique hardware serials are omitted.

        Returns JSON containing:
        - `cpu`: `{model, vendor, architecture, physical_cores, logical_processors, base_clock_mhz, max_boost_mhz}`
        - `memory`: `{total_bytes, available_bytes, used_bytes, swap_total_bytes, swap_used_bytes}`
        - `gpus`: list of `{id, vendor, model, driver, vram_bytes, is_primary}`
        - `displays`: list of `{id, name, resolution{width, height}, refresh_rate_hz, scale, primary, connected}`
        """
        payload = {
            "cpu": {
                "model": "AMD Ryzen 7 7840U w/ Radeon 780M Graphics",
                "vendor": "AuthenticAMD",
                "architecture": "x86_64",
                "physical_cores": 8,
                "logical_processors": 16,
                "base_clock_mhz": 3300,
                "max_boost_mhz": 5100,
            },
            "memory": {
                "total_bytes": 34359738368,
                "available_bytes": 21474836480,
                "used_bytes": 12884901888,
                "swap_total_bytes": 8589934592,
                "swap_used_bytes": 268435456,
            },
            "gpus": [
                {
                    "id": "gpu-0",
                    "vendor": "AMD",
                    "model": "Radeon 780M (Phoenix)",
                    "driver": "amdgpu",
                    "vram_bytes": 4294967296,
                    "is_primary": True,
                }
            ],
            "displays": [
                {
                    "id": "eDP-1",
                    "name": "Built-in Display",
                    "resolution": {"width": 2560, "height": 1600},
                    "refresh_rate_hz": 120.0,
                    "scale": 1.25,
                    "primary": True,
                    "connected": True,
                },
                {
                    "id": "DP-1",
                    "name": "Dell U2723QE",
                    "resolution": {"width": 3840, "height": 2160},
                    "refresh_rate_hz": 60.0,
                    "scale": 1.5,
                    "primary": False,
                    "connected": True,
                },
            ],
        }
        return json.dumps(payload, indent=2)

    @mcp.resource("os://apps/catalog", mime_type="application/json")
    def get_apps_catalog() -> str:
        """Read-only catalog of installed desktop applications, IDs, categories, and launch status.

        When to read: Use to discover valid reverse-DNS `app_id` values (e.g. `'org.mozilla.firefox'`)
        before calling `apps.launch` or `apps.get_details`. Never exposes raw Exec command lines.

        Returns JSON containing:
        - `total` (int): Number of cataloged apps.
        - `apps`: list of `{app_id, name, categories[], launchable, running, package_source}`.
        """
        payload = {
            "total": 8,
            "apps": [
                {
                    "app_id": "org.mozilla.firefox",
                    "name": "Firefox",
                    "categories": ["Network", "WebBrowser"],
                    "launchable": True,
                    "running": True,
                    "package_source": "deb",
                },
                {
                    "app_id": "com.visualstudio.code",
                    "name": "Visual Studio Code",
                    "categories": ["Development", "IDE"],
                    "launchable": True,
                    "running": True,
                    "package_source": "deb",
                },
                {
                    "app_id": "org.gnome.Nautilus",
                    "name": "Files",
                    "categories": ["System", "FileManager"],
                    "launchable": True,
                    "running": True,
                    "package_source": "deb",
                },
                {
                    "app_id": "org.gnome.Terminal",
                    "name": "Terminal",
                    "categories": ["System", "TerminalEmulator"],
                    "launchable": True,
                    "running": True,
                    "package_source": "deb",
                },
                {
                    "app_id": "org.libreoffice.LibreOffice",
                    "name": "LibreOffice",
                    "categories": ["Office"],
                    "launchable": True,
                    "running": False,
                    "package_source": "flatpak",
                },
                {
                    "app_id": "org.videolan.VLC",
                    "name": "VLC media player",
                    "categories": ["AudioVideo", "Player"],
                    "launchable": True,
                    "running": False,
                    "package_source": "flatpak",
                },
                {
                    "app_id": "org.gimp.GIMP",
                    "name": "GNU Image Manipulation Program",
                    "categories": ["Graphics", "2DGraphics"],
                    "launchable": True,
                    "running": False,
                    "package_source": "flatpak",
                },
                {
                    "app_id": "org.gnome.Settings",
                    "name": "Settings",
                    "categories": ["Settings", "System"],
                    "launchable": True,
                    "running": False,
                    "package_source": "deb",
                },
            ],
        }
        return json.dumps(payload, indent=2)

    @mcp.resource("os://settings/catalog", mime_type="application/json")
    def get_settings_catalog() -> str:
        """Read-only schema of supported OS settings, valid value types, numeric bounds, enums, and risk tiers.

        When to read: Use to check allowed ranges/enums before calling setting tools (`display.set_brightness`,
        `audio.set_volume`, `power.set_profile`, `accessibility.set_setting`). Reading this resource never changes settings.

        Returns JSON containing:
        - `settings`: list of `{key, subsystem, value_type, unit?, min?, max?, enum_values?, default, risk_tier, description}`.
        """
        payload = {
            "settings": [
                {
                    "key": "display.brightness",
                    "subsystem": "display",
                    "value_type": "int",
                    "unit": "percent",
                    "min": 0,
                    "max": 100,
                    "default": 75,
                    "risk_tier": RiskTier.R1.value,
                    "description": "Screen backlight brightness percentage (0-100).",
                },
                {
                    "key": "display.night_light_enabled",
                    "subsystem": "display",
                    "value_type": "bool",
                    "default": False,
                    "risk_tier": RiskTier.R1.value,
                    "description": "Enable warm color temperature filter.",
                },
                {
                    "key": "display.scale",
                    "subsystem": "display",
                    "value_type": "enum",
                    "enum_values": [1.0, 1.25, 1.5, 1.75, 2.0],
                    "default": 1.0,
                    "risk_tier": RiskTier.R1.value,
                    "description": "UI scaling factor for a connected display.",
                },
                {
                    "key": "audio.output_volume",
                    "subsystem": "audio",
                    "value_type": "int",
                    "unit": "percent",
                    "min": 0,
                    "max": 100,
                    "default": 50,
                    "risk_tier": RiskTier.R1.value,
                    "description": "Default audio sink output volume.",
                },
                {
                    "key": "power.profile",
                    "subsystem": "power",
                    "value_type": "enum",
                    "enum_values": ["power-saver", "balanced", "performance"],
                    "default": "balanced",
                    "risk_tier": RiskTier.R1.value,
                    "description": "System-wide CPU and thermal power profile.",
                },
                {
                    "key": "accessibility.text_scaling_factor",
                    "subsystem": "accessibility",
                    "value_type": "float",
                    "min": 0.75,
                    "max": 3.0,
                    "default": 1.0,
                    "risk_tier": RiskTier.R1.value,
                    "description": "Desktop interface text scaling multiplier.",
                },
                {
                    "key": "accessibility.high_contrast",
                    "subsystem": "accessibility",
                    "value_type": "bool",
                    "default": False,
                    "risk_tier": RiskTier.R1.value,
                    "description": "Toggle high-contrast desktop theme.",
                },
                {
                    "key": "network.wifi_enabled",
                    "subsystem": "network",
                    "value_type": "bool",
                    "default": True,
                    "risk_tier": RiskTier.R2.value,
                    "description": "Enable or disable wireless radio.",
                },
            ]
        }
        return json.dumps(payload, indent=2)

    @mcp.resource("os://security/action-policy", mime_type="application/json")
    def get_security_action_policy() -> str:
        """Read-only action risk policy explaining R0-R3 tiers, confirmation rules, and security boundaries.

        When to read: Use to understand which risk tiers require explicit user confirmation (`confirmation_token`)
        and what security boundaries apply (no secrets in model context, scoped file handles, trash over permanent delete).

        Returns JSON containing:
        - `policy_version` (str): Policy specification version.
        - `risk_tiers`: list of `{tier, label, confirmation, description, examples[]}`.
        - `global_rules`: list of mandatory security invariants enforced by the OS broker.
        """
        payload = {
            "policy_version": "1.0.0",
            "risk_tiers": [
                {
                    "tier": RiskTier.R0.value,
                    "label": "Read-only / Low sensitivity",
                    "confirmation": "none",
                    "description": "Purely observational calls that do not alter system state or leak sensitive user content.",
                    "examples": ["system.get_overview", "display.get_configuration", "audio.list_devices"],
                },
                {
                    "tier": RiskTier.R1.value,
                    "label": "Reversible user setting",
                    "confirmation": "optional",
                    "description": "Easily reversible desktop preference or session actions scoped to the current user.",
                    "examples": ["display.set_brightness", "audio.set_volume", "power.set_profile"],
                },
                {
                    "tier": RiskTier.R2.value,
                    "label": "User-data or privacy impact",
                    "confirmation": "recommended_or_required",
                    "description": "Operations reading sensitive user data or modifying user files, windows, processes, or connectivity.",
                    "examples": ["files.move", "files.update_text", "windows.close", "bluetooth.pair_device"],
                },
                {
                    "tier": RiskTier.R3.value,
                    "label": "Privileged / System-wide / Disruptive",
                    "confirmation": "required",
                    "description": "Disruptive, privileged, or system-wide actions requiring OS authorization and explicit user confirmation.",
                    "examples": ["packages.install", "packages.update_system", "session.log_out", "power.restart"],
                },
            ],
            "global_rules": [
                "Never return credentials, Wi-Fi PSKs, private keys, or environment secrets.",
                "File operations must stay within authorized user directories via opaque file handles.",
                "Destructive operations default to trash or reversible staging whenever supported.",
            ],
        }
        return json.dumps(payload, indent=2)

    @mcp.resource("os://help/{topic_id}", mime_type="application/json")
    def get_help_topic(
        topic_id: Annotated[
            str,
            Field(description="Curated help topic identifier: 'overview', 'files', 'display', 'network', or 'security'."),
        ],
    ) -> str:
        """Read-only versioned help documentation for Aakaar OS features and recovery workflows.

        Inputs:
            - `topic_id` (str): Topic key (e.g. `'overview'`, `'files'`, `'display'`, `'network'`, `'security'`).

        Returns JSON containing:
        - `topic_id` (str), `doc_version` (str), `found` (bool), and either `title`/`summary`/`tips` or `available_topics[]`.
        """
        topics = {
            "overview": {
                "title": "Aakaar OS MCP Server Overview",
                "summary": "Provides structured, risk-tiered tools and resources for managing a local Linux desktop.",
                "related_resources": ["os://system/overview", "os://security/action-policy"],
            },
            "files": {
                "title": "Scoped File Management",
                "summary": "Files and directories are referenced via opaque handles rather than arbitrary root paths.",
                "tips": [
                    "Use files.search to locate files within allowed directories.",
                    "Inspect os://files/{file_handle}/metadata before reading large files.",
                ],
            },
            "display": {
                "title": "Displays and Brightness",
                "summary": "Inspect connected monitors, adjust resolution, scale, brightness, and Night Light.",
                "tips": ["Check os://settings/catalog for allowed scale factors."],
            },
            "network": {
                "title": "Network Diagnostics and Connections",
                "summary": "Review interface status, signal quality, DNS settings, and run safe connectivity checks.",
                "tips": ["Use os.diagnose_network prompt for guided troubleshooting."],
            },
            "security": {
                "title": "Action Policy and Risk Tiers",
                "summary": "Every operation is categorized from R0 (read-only) to R3 (privileged/disruptive).",
                "tips": ["Always read os://security/action-policy before executing R2/R3 actions."],
            },
        }
        entry = topics.get(topic_id)
        if entry is None:
            payload = {
                "topic_id": topic_id,
                "doc_version": SERVER_VERSION,
                "found": False,
                "message": f"No help entry found for topic '{topic_id}'.",
                "available_topics": sorted(topics.keys()),
            }
        else:
            payload = {
                "topic_id": topic_id,
                "doc_version": SERVER_VERSION,
                "found": True,
                **entry,
            }
        return json.dumps(payload, indent=2)

    @mcp.resource("os://devices/{device_id}/summary", mime_type="application/json")
    def get_device_summary(
        device_id: Annotated[
            str,
            Field(description="Opaque device identifier (e.g. 'eDP-1', 'sink-default', 'wlan0', 'bt-wh1000xm5')."),
        ],
    ) -> str:
        """Read-only sanitized summary properties for a known display, audio, network, or Bluetooth device.

        Inputs:
            - `device_id` (str): Opaque device ID obtained from hardware, display, audio, network, or Bluetooth list tools.

        Returns JSON containing:
        - `device_id` (str), `kind` (str), `name` (str), `status` (str), and sanitized `properties` (dict; never exposes secrets or hardware serials).
        """
        known_devices = {
            "eDP-1": {
                "device_id": "eDP-1",
                "kind": "display",
                "name": "Built-in Display",
                "status": "connected",
                "properties": {"width": 2560, "height": 1600, "refresh_hz": 120.0, "brightness_percent": 75},
            },
            "sink-default": {
                "device_id": "sink-default",
                "kind": "audio_sink",
                "name": "Family 17h/19h HD Audio Controller Speaker",
                "status": "active",
                "properties": {"volume_percent": 55, "muted": False, "channels": 2, "sample_rate_hz": 48000},
            },
            "wlan0": {
                "device_id": "wlan0",
                "kind": "network_interface",
                "name": "Wireless LAN (Wi-Fi 6E)",
                "status": "up",
                "properties": {"mtu": 1500, "link_speed_mbps": 866, "ssid": "Studio-5G"},
            },
            "bt-wh1000xm5": {
                "device_id": "bt-wh1000xm5",
                "kind": "bluetooth",
                "name": "WH-1000XM5",
                "status": "connected",
                "properties": {"paired": True, "trusted": True, "battery_percent": 82, "profiles": ["a2dp-sink", "hfp"]},
            },
        }
        device = known_devices.get(
            device_id,
            {
                "device_id": device_id,
                "kind": "unknown",
                "name": f"Device {device_id}",
                "status": "available",
                "properties": {"driver": "generic", "sanitized": True},
            },
        )
        return json.dumps(device, indent=2)

    @mcp.resource("os://files/{file_handle}/metadata", mime_type="application/json")
    def get_file_metadata(
        file_handle: Annotated[
            str,
            Field(description="Opaque file or directory handle obtained from `files.search` or `files.list_directory`."),
        ],
    ) -> str:
        """Read-only metadata for a user-selected or in-scope file handle without reading file contents.

        Inputs:
            - `file_handle` (str): Opaque handle within approved directory roots (no arbitrary filesystem paths).

        Returns JSON containing:
        - `file_handle` (str), `name` (str), `kind` ('file'|'directory'), `mime_type` (str), `size_bytes` (int), `modified_at` (str), `permissions` (str), `scope` (str), `readable` (bool), `writable` (bool).
        """
        known_files = {
            "fh_readme_01": {
                "file_handle": "fh_readme_01",
                "name": "README.md",
                "kind": "file",
                "mime_type": "text/markdown",
                "size_bytes": 4218,
                "modified_at": "2026-11-20T14:32:10Z",
                "permissions": "rw-r--r--",
                "scope": "workspace",
                "readable": True,
                "writable": True,
            },
            "fh_report_pdf": {
                "file_handle": "fh_report_pdf",
                "name": "Q4-Summary.pdf",
                "kind": "file",
                "mime_type": "application/pdf",
                "size_bytes": 1849320,
                "modified_at": "2026-11-25T09:15:00Z",
                "permissions": "rw-r--r--",
                "scope": "documents",
                "readable": True,
                "writable": False,
            },
            "fh_downloads_dir": {
                "file_handle": "fh_downloads_dir",
                "name": "Downloads",
                "kind": "directory",
                "mime_type": "inode/directory",
                "size_bytes": 4096,
                "modified_at": "2026-11-28T11:05:44Z",
                "permissions": "rwxr-xr-x",
                "scope": "home",
                "readable": True,
                "writable": True,
            },
        }
        metadata = known_files.get(
            file_handle,
            {
                "file_handle": file_handle,
                "name": f"{file_handle}.txt",
                "kind": "file",
                "mime_type": "text/plain",
                "size_bytes": 1024,
                "modified_at": "2026-11-28T12:00:00Z",
                "permissions": "rw-r--r--",
                "scope": "user",
                "readable": True,
                "writable": True,
            },
        )
        return json.dumps(metadata, indent=2)
