"""System tools for Aakaar OS MCP server."""

from __future__ import annotations

from typing import Annotated, Literal, Optional

from pydantic import Field

from aakaar_os.types import error_result, success_result


def register_system_tools(mcp):
    """Register system tools on the FastMCP server."""

    @mcp.tool(
        name="system.get_overview",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"system", "R0"},
    )
    def get_overview() -> dict:
        """Return OS release, kernel, desktop session, uptime, health flags, and capability IDs.

        Risk Tier: R0 (Read-only, low sensitivity; purely observational, no confirmation required).
        When to use: Call at the start of diagnostics or when the user asks about OS version, kernel, desktop environment, uptime, or supported system capabilities. Do not use to inspect hardware specs or live resource load; use `system.get_hardware_summary` or `system.get_resource_usage` instead.

        Inputs:
            None (takes no arguments).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `os_release` (str): Operating system release name and version string.
            - `kernel` (str): Active Linux kernel version string.
            - `desktop_session` (str): Active desktop session type and environment name.
            - `uptime_seconds` (int): Elapsed seconds since the system last booted.
            - `health_flags` (list[str]): Active system health warning flags (empty list when healthy).
            - `capability_ids` (list[str]): Supported system capability identifiers available on this host.
            Possible errors: Standard validation errors only.
        """
        return success_result(
            data={
                "os_release": "Aakaar OS 26.04 LTS (Kaveri)",
                "kernel": "6.11.0-14-generic",
                "desktop_session": "wayland (GNOME 47)",
                "uptime_seconds": 148320,
                "health_flags": [],
                "capability_ids": [
                    "system.overview",
                    "system.hardware",
                    "system.resources",
                    "system.storage",
                    "system.battery",
                    "system.thermal",
                    "system.logs",
                ],
            },
            changed=False,
        )

    @mcp.tool(
        name="system.get_hardware_summary",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"system", "R0"},
    )
    def get_hardware_summary(
        include: Annotated[
            Optional[
                list[Literal["cpu", "memory", "gpu", "display", "audio", "network"]]
            ],
            Field(
                description=(
                    "Optional list of hardware subsystems to include "
                    "('cpu', 'memory', 'gpu', 'display', 'audio', 'network'). "
                    "Omit or pass None to return all subsystems."
                )
            ),
        ] = None,
    ) -> dict:
        """Return a summary of CPU, memory, GPU, displays, audio devices, and network interfaces.

        Risk Tier: R0 (Read-only, low sensitivity; purely observational, no confirmation required).
        When to use: Call when the user asks about physical hardware specifications, connected monitors, audio devices, or network interface hardware. Pass `include` to fetch only needed subsystems; for live utilization percentages, call `system.get_resource_usage` instead.

        Inputs:
            - `include` (Optional[list[Literal['cpu', 'memory', 'gpu', 'display', 'audio', 'network']]], optional, default None): Hardware subsystems to include in the output; omit or pass None to return all six subsystems.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `cpu` (dict, when `'cpu'` is included): CPU details with `model` (str), `cores` (int), and `threads` (int).
            - `memory` (dict, when `'memory'` is included): Physical RAM details with `total_bytes` (int) and `type` (str).
            - `gpu` (dict, when `'gpu'` is included): GPU details with `vendor` (str), `model` (str), and `vram_bytes` (int).
            - `displays` (list[dict], when `'display'` is included): Connected display summaries, each with `id` (str), `name` (str), `resolution` (str), `refresh_hz` (float), and `primary` (bool).
            - `audio_devices` (list[dict], when `'audio'` is included): Audio device summaries, each with `id` (str), `name` (str), `direction` (str), and `default` (bool).
            - `network_interfaces` (list[dict], when `'network'` is included): Network interface summaries, each with `name` (str), `type` (str), `mac` (str), `state` (str), and `speed_mbps` (int | None).
            Possible errors: Standard validation errors only.
        """
        all_sections = {
            "cpu": {
                "model": "AMD Ryzen 7 7840U w/ Radeon 780M Graphics",
                "cores": 8,
                "threads": 16,
            },
            "memory": {
                "total_bytes": 34_359_738_368,
                "type": "LPDDR5X-6400",
            },
            "gpu": {
                "vendor": "AMD",
                "model": "Radeon 780M Graphics (RDNA 3)",
                "vram_bytes": 4_294_967_296,
            },
            "display": [
                {
                    "id": "eDP-1",
                    "name": "Built-in Display",
                    "resolution": "2880x1800",
                    "refresh_hz": 120.0,
                    "primary": True,
                },
                {
                    "id": "DP-1",
                    "name": "Dell U2723QE",
                    "resolution": "3840x2160",
                    "refresh_hz": 60.0,
                    "primary": False,
                },
            ],
            "audio": [
                {
                    "id": "alsa_output.pci-0000_c3_00.6.analog-stereo",
                    "name": "Family 17h/19h HD Audio Analog Stereo",
                    "direction": "output",
                    "default": True,
                },
                {
                    "id": "alsa_input.pci-0000_c3_00.6.analog-stereo",
                    "name": "Internal Digital Microphone",
                    "direction": "input",
                    "default": True,
                },
            ],
            "network": [
                {
                    "name": "wlp2s0",
                    "type": "wifi",
                    "mac": "a4:6b:b6:3c:91:0e",
                    "state": "up",
                    "speed_mbps": 1200,
                },
                {
                    "name": "enp3s0f4u1",
                    "type": "ethernet",
                    "mac": "00:e0:4c:68:12:4a",
                    "state": "down",
                    "speed_mbps": None,
                },
            ],
        }
        key_map = {
            "cpu": "cpu",
            "memory": "memory",
            "gpu": "gpu",
            "display": "displays",
            "audio": "audio_devices",
            "network": "network_interfaces",
        }
        selected = include if include is not None else list(key_map.keys())
        data = {key_map[item]: all_sections[item] for item in selected}
        return success_result(data=data, changed=False)

    @mcp.tool(
        name="system.get_resource_usage",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"system", "R0"},
    )
    def get_resource_usage(
        metrics: Annotated[
            list[str],
            Field(
                description=(
                    "Non-empty list of resource metrics to sample. "
                    "Valid values (case-insensitive): 'cpu', 'memory', 'swap', 'gpu'."
                ),
                min_length=1,
            ),
        ],
        sample_window_seconds: Annotated[
            int,
            Field(
                description="Sampling window duration in seconds, bounded between 1 and 10 (default 3).",
                ge=1,
                le=10,
            ),
        ] = 3,
    ) -> dict:
        """Return sampled CPU, memory, swap, and GPU resource usage.

        Risk Tier: R0 (Read-only, low sensitivity; purely observational, no confirmation required).
        When to use: Call when diagnosing system performance or checking current CPU, memory, swap, or GPU utilization. For per-process consumption, use the `processes` tools instead of this system-wide sampler.

        Inputs:
            - `metrics` (list[str], required): Non-empty list of metric names to sample; valid values (case-insensitive) are `'cpu'`, `'memory'`, `'swap'`, and `'gpu'`.
            - `sample_window_seconds` (int, optional, default 3): Sampling window duration in seconds (1 to 10 inclusive).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `sample_timestamp` (str): ISO-8601 UTC timestamp of the resource sample.
            - `cpu_percent` (float, when `'cpu'` is requested): Sampled CPU utilization percentage.
            - `memory` (dict, when `'memory'` is requested): RAM usage details with `used_bytes` (int), `total_bytes` (int), and `percent` (float).
            - `swap` (dict, when `'swap'` is requested): Swap usage details with `used_bytes` (int) and `total_bytes` (int).
            - `gpu_percent` (float, when `'gpu'` is requested): Sampled GPU utilization percentage.
            Possible errors: INVALID_ARGUMENT (when `metrics` is empty after stripping or contains unsupported metric names), plus standard validation errors.
        """
        allowed = {"cpu", "memory", "swap", "gpu"}
        normalized = [m.strip().lower() for m in metrics if m.strip()]
        if not normalized:
            return error_result("INVALID_ARGUMENT", "metrics must not be empty.")
        unknown = [m for m in normalized if m not in allowed]
        if unknown:
            return error_result(
                "INVALID_ARGUMENT",
                f"Unsupported metrics requested: {', '.join(unknown)}.",
            )

        data: dict = {
            "sample_timestamp": "2026-11-28T14:24:55Z",
        }
        if "cpu" in normalized:
            data["cpu_percent"] = 24.6 if sample_window_seconds <= 5 else 23.8
        if "memory" in normalized:
            data["memory"] = {
                "used_bytes": 14_817_636_352,
                "total_bytes": 34_359_738_368,
                "percent": 43.1,
            }
        if "swap" in normalized:
            data["swap"] = {
                "used_bytes": 536_870_912,
                "total_bytes": 8_589_934_592,
            }
        if "gpu" in normalized:
            data["gpu_percent"] = 11.4
        return success_result(data=data, changed=False)

    @mcp.tool(
        name="system.get_storage_overview",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"system", "R0"},
    )
    def get_storage_overview(
        mount_ids: Annotated[
            Optional[list[str]],
            Field(
                description=(
                    "Optional list of mount IDs (e.g. ['mnt_root', 'mnt_home']) to filter results; "
                    "omit or pass None to return all matching mounts. Obtain mount IDs from an unfiltered call."
                )
            ),
        ] = None,
        include_removable: Annotated[
            bool,
            Field(description="Whether to include removable storage mounts such as USB drives (default False)."),
        ] = False,
    ) -> dict:
        """Return mounted filesystem capacities, usage, and read-only status.

        Risk Tier: R0 (Read-only, low sensitivity; purely observational, no confirmation required).
        When to use: Call to inspect disk space, filesystem types, or read-only mount status across internal or removable filesystems. To browse or modify files within user directories, use the `files` tools with opaque file handles instead.

        Inputs:
            - `mount_ids` (Optional[list[str]], optional, default None): Filter to specific mount IDs obtained from a prior unfiltered `system.get_storage_overview` call; omit or pass None for all mounts.
            - `include_removable` (bool, optional, default False): Set True to include removable media mounts in addition to fixed internal mounts.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `mounts` (list[dict]): Matching mounted filesystems, each with `id` (str), `label` (str), `fs_type` (str), `capacity_bytes` (int), `used_bytes` (int), `free_bytes` (int), and `read_only` (bool).
            Possible errors: Standard validation errors only.
        """
        mounts = [
            {
                "id": "mnt_root",
                "label": "System Root",
                "fs_type": "ext4",
                "capacity_bytes": 536_870_912_000,
                "used_bytes": 198_421_544_960,
                "free_bytes": 338_449_367_040,
                "read_only": False,
                "removable": False,
            },
            {
                "id": "mnt_home",
                "label": "Home",
                "fs_type": "btrfs",
                "capacity_bytes": 1_099_511_627_776,
                "used_bytes": 412_316_860_416,
                "free_bytes": 687_194_767_360,
                "read_only": False,
                "removable": False,
            },
            {
                "id": "mnt_efi",
                "label": "EFI System",
                "fs_type": "vfat",
                "capacity_bytes": 536_870_912,
                "used_bytes": 67_108_864,
                "free_bytes": 469_762_048,
                "read_only": False,
                "removable": False,
            },
            {
                "id": "mnt_usb_backup",
                "label": "SanDisk Extreme",
                "fs_type": "exfat",
                "capacity_bytes": 128_000_000_000,
                "used_bytes": 42_150_000_000,
                "free_bytes": 85_850_000_000,
                "read_only": False,
                "removable": True,
            },
        ]

        filtered = [
            {k: v for k, v in m.items() if k != "removable"}
            for m in mounts
            if (include_removable or not m["removable"])
            and (mount_ids is None or m["id"] in mount_ids)
        ]
        return success_result(data={"mounts": filtered}, changed=False)

    @mcp.tool(
        name="system.get_battery_status",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"system", "R0"},
    )
    def get_battery_status() -> dict:
        """Return battery presence, charge percentage, power state, and remaining time estimates.

        Risk Tier: R0 (Read-only, low sensitivity; purely observational, no confirmation required).
        When to use: Call when checking laptop battery level, AC adapter status, or remaining runtime/charging estimates. To change power profiles or trigger shutdown/restart, use the `power` tools instead.

        Inputs:
            None (takes no arguments).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `present` (bool): Whether a battery is installed in the system.
            - `percent` (int): Current battery charge percentage (0 to 100).
            - `state` (str): Current battery charge state (e.g. `'discharging'`, `'charging'`, `'full'`).
            - `ac_online` (bool): Whether external AC power is currently connected.
            - `time_to_empty_seconds` (int | None): Estimated seconds until battery depletion when discharging, or None.
            - `time_to_full_seconds` (int | None): Estimated seconds until full charge when charging, or None.
            Possible errors: Standard validation errors only.
        """
        return success_result(
            data={
                "present": True,
                "percent": 78,
                "state": "discharging",
                "ac_online": False,
                "time_to_empty_seconds": 15480,
                "time_to_full_seconds": None,
            },
            changed=False,
        )

    @mcp.tool(
        name="system.get_thermal_status",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"system", "R0"},
    )
    def get_thermal_status(
        include_fans: Annotated[
            bool,
            Field(description="Whether to include hardware fan RPM readings in the response (default False)."),
        ] = False,
    ) -> dict:
        """Return thermal zone temperatures, throttling state, and optional fan speeds.

        Risk Tier: R0 (Read-only, low sensitivity; purely observational, no confirmation required).
        When to use: Call when investigating overheating, thermal throttling, or fan noise. Set `include_fans=True` when fan RPM telemetry is needed alongside sensor temperatures.

        Inputs:
            - `include_fans` (bool, optional, default False): Set True to include `fans` RPM readings in `data`.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `zones` (list[dict]): Thermal sensor zones, each with `label` (str), `temp_celsius` (float), and `critical_celsius` (float).
            - `throttling` (bool): Whether thermal throttling is currently active.
            - `fans` (list[dict], only when `include_fans=True`): Cooling fan readings, each with `label` (str) and `rpm` (int).
            Possible errors: Standard validation errors only.
        """
        data: dict = {
            "zones": [
                {
                    "label": "CPU Package (Tctl)",
                    "temp_celsius": 54.2,
                    "critical_celsius": 100.0,
                },
                {
                    "label": "NVMe Composite",
                    "temp_celsius": 41.5,
                    "critical_celsius": 84.0,
                },
                {
                    "label": "ACPI Thermal Zone 0",
                    "temp_celsius": 46.0,
                    "critical_celsius": 105.0,
                },
            ],
            "throttling": False,
        }
        if include_fans:
            data["fans"] = [
                {"label": "CPU Fan", "rpm": 2150},
                {"label": "Chassis Fan", "rpm": 1420},
            ]
        return success_result(data=data, changed=False)

    @mcp.tool(
        name="system.search_logs",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"system", "R2"},
    )
    def search_logs(
        query: Annotated[
            str,
            Field(
                description="Non-empty case-insensitive substring matched against redacted log messages and component names.",
                min_length=1,
            ),
        ],
        since: Annotated[
            Optional[str],
            Field(
                description="Optional start time filter as an ISO-8601 timestamp or relative window like '1h' (default None)."
            ),
        ] = None,
        component_ids: Annotated[
            Optional[list[str]],
            Field(
                description="Optional list of exact component or unit IDs (e.g. ['NetworkManager', 'kernel']) to filter results (default None)."
            ),
        ] = None,
        limit: Annotated[
            int,
            Field(
                description="Maximum number of matching log entries to return, bounded between 1 and 100 (default 25).",
                ge=1,
                le=100,
            ),
        ] = 25,
    ) -> dict:
        """Search redacted system journal entries by query, time window, and component.

        Risk Tier: R2 (User-data / privacy impact; explicit bounded query with tokens, paths, and personal data redacted).
        When to use: Call when troubleshooting system, kernel, audio, network, or desktop shell events via the system journal. For logs scoped to a specific systemd user service unit, prefer `services.get_logs`.

        Inputs:
            - `query` (str, required): Non-empty case-insensitive substring matched against `message_redacted` and `component`.
            - `since` (Optional[str], optional, default None): Optional start time filter (ISO-8601 timestamp or relative window such as `'1h'`).
            - `component_ids` (Optional[list[str]], optional, default None): Optional list of exact component names (e.g. `'NetworkManager'`, `'kernel'`) to filter by.
            - `limit` (int, optional, default 25): Maximum number of log entries to return (1 to 100 inclusive).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `entries` (list[dict]): Matching redacted journal entries (up to `limit`), each with `timestamp` (str), `component` (str), and `message_redacted` (str).
            - `truncated` (bool): Whether additional matching entries were omitted because the match count exceeded `limit`.
            Possible errors: INVALID_ARGUMENT (when `query` is blank/whitespace-only), plus standard validation errors.
        """
        needle = query.strip().lower()
        if not needle:
            return error_result("INVALID_ARGUMENT", "query must not be empty.")

        sample_entries = [
            {
                "timestamp": "2026-11-28T13:52:10Z",
                "component": "NetworkManager",
                "message_redacted": "device (wlp2s0): state change: ip-config -> activated (reason 'none', ip [REDACTED_IP])",
            },
            {
                "timestamp": "2026-11-28T13:58:44Z",
                "component": "org.gnome.Shell",
                "message_redacted": "Window manager warning: Overwriting existing binding of keysym 31 with keysym 31",
            },
            {
                "timestamp": "2026-11-28T14:03:19Z",
                "component": "pipewire",
                "message_redacted": "spa.alsa: alsa_output.pci-0000_c3_00.6.analog-stereo resumed cleanly",
            },
            {
                "timestamp": "2026-11-28T14:09:02Z",
                "component": "org.mozilla.firefox",
                "message_redacted": "Content process sandbox initialized for profile [REDACTED_PATH]",
            },
            {
                "timestamp": "2026-11-28T14:15:31Z",
                "component": "thermald",
                "message_redacted": "CPU Package temperature 54.2 C within nominal thermal envelope",
            },
            {
                "timestamp": "2026-11-28T14:19:47Z",
                "component": "upowerd",
                "message_redacted": "battery BAT0 discharging at 78 percent; estimated 4.3 hours remaining",
            },
            {
                "timestamp": "2026-11-28T14:22:05Z",
                "component": "systemd-journald",
                "message_redacted": "Runtime journal (/run/log/journal) is 64.0M, max 512.0M",
            },
            {
                "timestamp": "2026-11-28T14:24:11Z",
                "component": "kernel",
                "message_redacted": "nvme0n1: SMART health status OK, composite temp 41 C",
            },
        ]

        # Note: `since` is accepted for interface parity; dummy entries are recent.
        _ = since

        matched = [
            entry
            for entry in sample_entries
            if (component_ids is None or entry["component"] in component_ids)
            and (
                needle in entry["message_redacted"].lower()
                or needle in entry["component"].lower()
            )
        ]

        truncated = len(matched) > limit
        return success_result(
            data={
                "entries": matched[:limit],
                "truncated": truncated,
            },
            changed=False,
        )
