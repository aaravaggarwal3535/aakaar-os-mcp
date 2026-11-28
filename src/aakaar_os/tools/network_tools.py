"""Network tools for Aakaar OS MCP server."""

from __future__ import annotations

from typing import Annotated, Optional
from pydantic import Field

from aakaar_os.types import error_result, success_result


def register_network_tools(mcp):
    """Register network tools on the FastMCP server."""

    @mcp.tool(
        name="network.get_status",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"network", "R0"},
    )
    def get_status() -> dict:
        """Return a summary of the current network connectivity, active interface, and VPN status.

        Risk Tier: R0 (Read-only / low sensitivity; no confirmation required; never exposes credentials or private keys).
        When to use: Call this tool first when diagnosing connectivity or checking whether Wi-Fi and VPN are currently active. Do not use it to probe external hosts; use `network.test_connectivity` for reachability checks.

        Inputs:
            None (takes no arguments).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `connected` (`bool`): Whether the host currently has an active network connection.
            - `interface_label` (`str`): Identifier of the active primary network interface (e.g. `'wlp0s20f3'`).
            - `network_type` (`str`): Medium of the active connection (e.g. `'wifi'`, `'ethernet'`).
            - `signal_quality` (`int`): Wireless link signal quality on a 0-100 scale.
            - `vpn_summary` (`dict`): Active VPN summary containing `active` (`bool`), `profile_id` (`str`), `display_name` (`str`), and `provider_type` (`str`).
            Possible errors: Standard validation errors only.
        """
        return success_result(
            data={
                "connected": True,
                "interface_label": "wlp0s20f3",
                "network_type": "wifi",
                "signal_quality": 84,
                "vpn_summary": {
                    "active": True,
                    "profile_id": "vpn-prof-corp-wg0",
                    "display_name": "Aakaar Corp WireGuard",
                    "provider_type": "wireguard",
                },
            },
            changed=False,
        )

    @mcp.tool(
        name="network.list_interfaces",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"network", "R0"},
    )
    def list_interfaces(
        include_virtual: Annotated[
            bool,
            Field(
                description=(
                    "Whether to include virtual, loopback, bridge, and tunnel interfaces "
                    "(e.g. 'wg0', 'docker0', 'lo') alongside physical NICs. Defaults to False."
                )
            ),
        ] = False,
    ) -> dict:
        """List local network interfaces along with their link state, speed, and IP summary.

        Risk Tier: R0 (Read-only / low sensitivity; no confirmation required; exposes sanitized interface metadata only).
        When to use: Call this tool to discover valid `device_id` interface identifiers (such as `'wlp0s20f3'` or `'enp4s0'`) before calling `network.scan_wifi`, `network.set_wifi_enabled`, or `network.disconnect`. Set `include_virtual=True` when inspecting WireGuard, Docker bridges, or loopback interfaces.

        Inputs:
            - `include_virtual` (`bool`, optional, default `False`): Include virtual, loopback, bridge, and tunnel interfaces in addition to physical interfaces.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `interfaces` (`list[dict]`): List of interface records, each with `id` (`str`), `type` (`str`), `state` (`str`, e.g. `'up'` or `'down'`), `link_speed` (`str | None`), and `ip_summary` (`str | None`, CIDR address when assigned).
            Possible errors: Standard validation errors only.
        """
        interfaces = [
            {
                "id": "wlp0s20f3",
                "type": "wifi",
                "state": "up",
                "link_speed": "866 Mbps",
                "ip_summary": "192.168.1.42/24",
            },
            {
                "id": "enp4s0",
                "type": "ethernet",
                "state": "down",
                "link_speed": "0 Mbps",
                "ip_summary": None,
            },
        ]
        if include_virtual:
            interfaces.extend(
                [
                    {
                        "id": "wg0",
                        "type": "wireguard",
                        "state": "up",
                        "link_speed": "1000 Mbps",
                        "ip_summary": "10.66.0.14/32",
                    },
                    {
                        "id": "docker0",
                        "type": "bridge",
                        "state": "up",
                        "link_speed": "10000 Mbps",
                        "ip_summary": "172.17.0.1/16",
                    },
                    {
                        "id": "lo",
                        "type": "loopback",
                        "state": "up",
                        "link_speed": None,
                        "ip_summary": "127.0.0.1/8",
                    },
                ]
            )
        return success_result(
            data={"interfaces": interfaces},
            changed=False,
        )

    @mcp.tool(
        name="network.scan_wifi",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": True,
        },
        tags={"network", "R2"},
    )
    def scan_wifi(
        device_id: Annotated[
            Optional[str],
            Field(
                description=(
                    "Optional wireless interface identifier (e.g. 'wlp0s20f3'), obtained from "
                    "`network.list_interfaces`. Must be non-empty if provided; defaults to None (auto-select)."
                )
            ),
        ] = None,
        duration_seconds: Annotated[
            int,
            Field(
                description="Scan window duration in seconds. Valid range: 1 to 10 inclusive. Defaults to 5.",
                ge=1,
                le=10,
            ),
        ] = 5,
        limit: Annotated[
            int,
            Field(
                description="Maximum number of discovered Wi-Fi networks to return (must be >= 1). Defaults to 25.",
                ge=1,
            ),
        ] = 25,
    ) -> dict:
        """Scan for nearby Wi-Fi networks and return their SSIDs, signal strengths, and security modes.

        Risk Tier: R2 (User-data / privacy impact; on-demand Wi-Fi scan only, never retains scan history or passphrases).
        When to use: Call this tool to discover available SSIDs and security types before calling `network.connect_wifi`, or to inspect local wireless signal levels. Obtain `device_id` from `network.list_interfaces` if targeting a specific wireless adapter.

        Inputs:
            - `device_id` (`str | None`, optional, default `None`): Wireless interface identifier to scan with; must not be whitespace-only if provided.
            - `duration_seconds` (`int`, optional, default `5`): Scan duration in seconds (`1 <= duration_seconds <= 10`).
            - `limit` (`int`, optional, default `25`): Maximum number of discovered network entries to return (`limit >= 1`).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `networks` (`list[dict]`): Discovered Wi-Fi access points (up to `limit`), each with `ssid` (`str`), `signal_strength` (`int`, RSSI in dBm), `security_type` (`str`), and `connected` (`bool`).
            Possible errors: `INVALID_ARGUMENT` (when `device_id` is empty/whitespace) and standard validation errors.
        """
        if device_id is not None and not device_id.strip():
            return error_result("INVALID_ARGUMENT", "device_id cannot be empty.")

        networks = [
            {
                "ssid": "Aakaar-Office-5G",
                "signal_strength": -51,
                "security_type": "WPA3-SAE",
                "connected": True,
            },
            {
                "ssid": "Aakaar-Guest",
                "signal_strength": -58,
                "security_type": "WPA2-PSK",
                "connected": False,
            },
            {
                "ssid": "CoffeeLab_WiFi",
                "signal_strength": -72,
                "security_type": "Open",
                "connected": False,
            },
            {
                "ssid": "StudioMesh-6E",
                "signal_strength": -79,
                "security_type": "WPA3-Enterprise",
                "connected": False,
            },
        ]
        return success_result(
            data={"networks": networks[:limit]},
            changed=False,
        )

    @mcp.tool(
        name="network.set_wifi_enabled",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"network", "R1"},
    )
    def set_wifi_enabled(
        enabled: Annotated[
            bool,
            Field(description="Required boolean radio state: True to enable the Wi-Fi radio, False to disable it."),
        ],
        device_id: Annotated[
            Optional[str],
            Field(
                description=(
                    "Optional wireless interface identifier (e.g. 'wlp0s20f3'), obtained from "
                    "`network.list_interfaces`. Must be non-empty if provided; defaults to None (default Wi-Fi radio)."
                )
            ),
        ] = None,
    ) -> dict:
        """Enable or disable the host Wi-Fi radio.

        Risk Tier: R1 (Reversible radio toggle; warns if disabling Wi-Fi drops active connectivity).
        When to use: Call this tool when the user explicitly wants to turn Wi-Fi on or off, or when resetting wireless connectivity during troubleshooting. Obtain `device_id` from `network.list_interfaces` if targeting a specific adapter.

        Inputs:
            - `enabled` (`bool`, required): Set `True` to power on the Wi-Fi radio or `False` to power it off.
            - `device_id` (`str | None`, optional, default `None`): Wireless interface identifier; must not be whitespace-only if provided.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `radio_state` (`str`): Resulting Wi-Fi radio state (`'enabled'` or `'disabled'`).
            - `connectivity_status` (`str`): Resulting wireless connectivity status (`'connected'` or `'disconnected'`).
            Possible errors: `INVALID_ARGUMENT` (when `device_id` is empty/whitespace) and standard validation errors.
        """
        if device_id is not None and not device_id.strip():
            return error_result("INVALID_ARGUMENT", "device_id cannot be empty.")

        return success_result(
            data={
                "radio_state": "enabled" if enabled else "disabled",
                "connectivity_status": "connected" if enabled else "disconnected",
            },
            changed=True,
        )

    @mcp.tool(
        name="network.connect_wifi",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": True,
        },
        tags={"network", "R2"},
    )
    def connect_wifi(
        ssid_or_ap_id: Annotated[
            str,
            Field(
                description=(
                    "Required target Wi-Fi SSID or access point identifier (e.g. 'Aakaar-Office-5G'), "
                    "obtained from `network.scan_wifi`. Must be non-empty."
                )
            ),
        ],
        saved_profile_id: Annotated[
            Optional[str],
            Field(
                description=(
                    "Optional saved NetworkManager profile ID to reuse instead of deriving a profile name. "
                    "Must be non-empty if provided; defaults to None."
                )
            ),
        ] = None,
        security_mode: Annotated[
            Optional[str],
            Field(
                description=(
                    "Optional security mode hint (e.g. 'wpa3', 'wpa2', 'open'). "
                    "Never pass raw Wi-Fi passwords or PSKs. Defaults to None."
                )
            ),
        ] = None,
    ) -> dict:
        """Connect to a Wi-Fi network without accepting or exposing credentials.

        Risk Tier: R2 (Modifies active network connectivity and traffic routing; confirmation recommended; never accepts or returns passphrases/PSKs).
        When to use: Call this tool to join a nearby Wi-Fi network discovered via `network.scan_wifi` or to activate an existing saved profile. Do not attempt to pass Wi-Fi passwords or secrets; only saved profiles or open/interactive auth flows are supported.

        Inputs:
            - `ssid_or_ap_id` (`str`, required): Target Wi-Fi SSID or access point identifier; must be non-empty.
            - `saved_profile_id` (`str | None`, optional, default `None`): Existing saved NetworkManager profile ID to reuse; must not be whitespace-only if provided.
            - `security_mode` (`str | None`, optional, default `None`): Optional security hint such as `'wpa3'`, `'wpa2'`, or `'open'`.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `connection_state` (`str`): Resulting connection state (`'connected'`).
            - `profile_id` (`str`): NetworkManager profile identifier used or created for the connection.
            - `failure_reason` (`str | None`): Safe diagnostic reason if connection failed, or `None` on success.
            Possible errors: `INVALID_ARGUMENT` (when `ssid_or_ap_id` is empty/whitespace or `saved_profile_id` is whitespace-only) and standard validation errors.
        """
        target = ssid_or_ap_id.strip()
        if not target:
            return error_result("INVALID_ARGUMENT", "ssid_or_ap_id cannot be empty.")
        if saved_profile_id is not None and not saved_profile_id.strip():
            return error_result("INVALID_ARGUMENT", "saved_profile_id cannot be empty.")

        profile_slug = target.lower().replace(" ", "-")
        profile_id = saved_profile_id or f"nm-wifi-{profile_slug}"
        return success_result(
            data={
                "connection_state": "connected",
                "profile_id": profile_id,
                "failure_reason": None,
            },
            changed=True,
        )

    @mcp.tool(
        name="network.disconnect",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"network", "R1/R2"},
    )
    def disconnect(
        connection_id: Annotated[
            str,
            Field(
                description=(
                    "Required active connection identifier to disconnect (e.g. 'conn-eth-enp4s0' or "
                    "'nm-wifi-aakaar-office-5g'), obtained from active connection or interface status. Must be non-empty."
                )
            ),
        ],
        device_id: Annotated[
            Optional[str],
            Field(
                description=(
                    "Optional network interface identifier (e.g. 'wlp0s20f3', 'enp4s0') obtained from "
                    "`network.list_interfaces`. Must be non-empty if provided; defaults to None."
                )
            ),
        ] = None,
    ) -> dict:
        """Disconnect an active network connection and report remaining active connections.

        Risk Tier: R1/R2 (Disconnects active network connection; warns if this removes remote access).
        When to use: Call this tool to tear down a specific Wi-Fi or wired connection without disabling the entire Wi-Fi radio. Obtain `device_id` from `network.list_interfaces` and `connection_id` from active connection state; use `network.disconnect_vpn` for VPN tunnels.

        Inputs:
            - `connection_id` (`str`, required): Identifier of the active network connection to disconnect; must be non-empty.
            - `device_id` (`str | None`, optional, default `None`): Network interface identifier associated with the connection; must not be whitespace-only if provided.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `disconnected` (`bool`): Whether the target connection was disconnected.
            - `remaining_connections` (`list[dict]`): Remaining active connections, each containing `connection_id` (`str`), `interface_id` (`str`), `network_type` (`str`), and `state` (`str`).
            Possible errors: `INVALID_ARGUMENT` (when `connection_id` is empty/whitespace or `device_id` is whitespace-only) and standard validation errors.
        """
        if not connection_id.strip():
            return error_result("INVALID_ARGUMENT", "connection_id cannot be empty.")
        if device_id is not None and not device_id.strip():
            return error_result("INVALID_ARGUMENT", "device_id cannot be empty.")

        remaining = [
            {
                "connection_id": "conn-eth-enp4s0",
                "interface_id": "enp4s0",
                "network_type": "ethernet",
                "state": "connected",
            }
        ]
        if connection_id == "conn-eth-enp4s0":
            remaining = []

        return success_result(
            data={
                "disconnected": True,
                "remaining_connections": remaining,
            },
            changed=True,
        )

    @mcp.tool(
        name="network.get_vpn_status",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"network", "R2"},
    )
    def get_vpn_status() -> dict:
        """List all configured VPN profiles and indicate which profiles are currently active.

        Risk Tier: R2 (User-data / privacy impact; profile metadata may be sensitive, never exposes keys or tokens).
        When to use: Call this tool before `network.connect_vpn` or `network.disconnect_vpn` to discover valid `vpn_profile_id` values and verify active tunnel state.

        Inputs:
            None (takes no arguments).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `profiles` (`list[dict]`): Configured VPN profiles, each with `vpn_profile_id` (`str`), `display_name` (`str`), `active` (`bool`), and `provider_type` (`str`, e.g. `'wireguard'`, `'openvpn'`, `'tailscale'`).
            Possible errors: Standard validation errors only.
        """
        return success_result(
            data={
                "profiles": [
                    {
                        "vpn_profile_id": "vpn-prof-corp-wg0",
                        "display_name": "Aakaar Corp WireGuard",
                        "active": True,
                        "provider_type": "wireguard",
                    },
                    {
                        "vpn_profile_id": "vpn-prof-staging-ovpn",
                        "display_name": "Staging OpenVPN",
                        "active": False,
                        "provider_type": "openvpn",
                    },
                    {
                        "vpn_profile_id": "vpn-prof-tailscale",
                        "display_name": "Tailscale Mesh",
                        "active": False,
                        "provider_type": "tailscale",
                    },
                ]
            },
            changed=False,
        )

    @mcp.tool(
        name="network.connect_vpn",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": True,
        },
        tags={"network", "R2"},
    )
    def connect_vpn(
        vpn_profile_id: Annotated[
            str,
            Field(
                description=(
                    "Required identifier of the configured VPN profile to activate (e.g. 'vpn-prof-corp-wg0'), "
                    "obtained from `network.get_vpn_status` or `network.get_status`. Must be non-empty."
                )
            ),
        ],
    ) -> dict:
        """Activate a configured VPN profile to establish an encrypted tunnel.

        Risk Tier: R2 (Alters network routing, DNS, and external tunnel connectivity; confirmation recommended; never accepts or exposes VPN keys).
        When to use: Call this tool when the user asks to connect to a configured VPN. Always call `network.get_vpn_status` first to obtain a valid `vpn_profile_id`.

        Inputs:
            - `vpn_profile_id` (`str`, required): Opaque identifier of the configured VPN profile to activate; must be non-empty.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `activation_state` (`str`): Resulting VPN activation state (`'activated'`).
            - `failure_detail` (`str | None`): Safe failure detail if activation failed, or `None` on success.
            Possible errors: `INVALID_ARGUMENT` (when `vpn_profile_id` is empty/whitespace) and standard validation errors.
        """
        if not vpn_profile_id.strip():
            return error_result("INVALID_ARGUMENT", "vpn_profile_id cannot be empty.")

        return success_result(
            data={
                "activation_state": "activated",
                "failure_detail": None,
            },
            changed=True,
        )

    @mcp.tool(
        name="network.disconnect_vpn",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"network", "R2"},
    )
    def disconnect_vpn(
        vpn_connection_id: Annotated[
            str,
            Field(
                description=(
                    "Required identifier of the active VPN connection or profile to tear down "
                    "(e.g. 'vpn-prof-corp-wg0'), obtained from `network.get_vpn_status` or `network.get_status`. "
                    "Must be non-empty."
                )
            ),
        ],
    ) -> dict:
        """Disconnect an active VPN tunnel.

        Risk Tier: R2 (Modifies active routing and removes tunnel encryption/access to private networks; confirmation recommended).
        When to use: Call this tool when the user wants to disconnect an active VPN session. Inspect `network.get_vpn_status` or `network.get_status` first to verify which VPN connection is active.

        Inputs:
            - `vpn_connection_id` (`str`, required): Identifier of the active VPN connection to tear down; must be non-empty.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `disconnected` (`bool`): Whether the active VPN tunnel was disconnected.
            Possible errors: `INVALID_ARGUMENT` (when `vpn_connection_id` is empty/whitespace) and standard validation errors.
        """
        if not vpn_connection_id.strip():
            return error_result("INVALID_ARGUMENT", "vpn_connection_id cannot be empty.")

        return success_result(
            data={"disconnected": True},
            changed=True,
        )

    @mcp.tool(
        name="network.test_connectivity",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": True,
        },
        tags={"network", "R0"},
    )
    def test_connectivity(
        tests: Annotated[
            Optional[list[str]],
            Field(
                description=(
                    "Optional list of diagnostic check names to run (standard checks: 'gateway_ping', "
                    "'dns_resolution', 'https_reachability', 'captive_portal'). When None or empty, runs all four standard checks."
                )
            ),
        ] = None,
        timeout_seconds: Annotated[
            int,
            Field(
                description="Per-check timeout in seconds. Valid range: 1 to 30 inclusive. Defaults to 10.",
                ge=1,
                le=30,
            ),
        ] = 10,
    ) -> dict:
        """Run non-destructive network diagnostic checks and report per-check pass status and latency.

        Risk Tier: R0 (Read-only / non-destructive diagnostics; no confirmation required; makes outbound probe checks only).
        When to use: Call this tool when troubleshooting internet, DNS, gateway, or captive-portal issues after inspecting `network.get_status` and `network.list_interfaces`. Do not use it to alter network configuration.

        Inputs:
            - `tests` (`list[str] | None`, optional, default `None`): Subset of diagnostic checks to run (e.g. `'gateway_ping'`, `'dns_resolution'`, `'https_reachability'`, `'captive_portal'`); runs all four standard checks when `None` or empty.
            - `timeout_seconds` (`int`, optional, default `10`): Maximum duration in seconds per check (`1 <= timeout_seconds <= 30`).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `results` (`list[dict]`): Diagnostic outcomes, each with `test` (`str`), `passed` (`bool`), `latency_ms` (`float`), and `fault_category` (`str | None`).
            Possible errors: Standard validation errors only.
        """
        default_results = {
            "gateway_ping": {
                "test": "gateway_ping",
                "passed": True,
                "latency_ms": 2.4,
                "fault_category": None,
            },
            "dns_resolution": {
                "test": "dns_resolution",
                "passed": True,
                "latency_ms": 14.8,
                "fault_category": None,
            },
            "https_reachability": {
                "test": "https_reachability",
                "passed": True,
                "latency_ms": 38.2,
                "fault_category": None,
            },
            "captive_portal": {
                "test": "captive_portal",
                "passed": True,
                "latency_ms": 21.5,
                "fault_category": None,
            },
        }

        selected = tests if tests else list(default_results.keys())
        results = [
            default_results.get(
                test_name,
                {
                    "test": test_name,
                    "passed": True,
                    "latency_ms": 19.0,
                    "fault_category": None,
                },
            )
            for test_name in selected
        ]

        return success_result(
            data={"results": results},
            changed=False,
        )
