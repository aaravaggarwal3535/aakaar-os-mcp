"""Bluetooth tools for Aakaar OS MCP server."""

from __future__ import annotations

from typing import Annotated, Optional
from pydantic import Field

from aakaar_os.types import error_result, success_result


def register_bluetooth_tools(mcp):
    """Register bluetooth tools on the FastMCP server."""

    @mcp.tool(
        name="bluetooth.get_status",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"bluetooth", "R0"},
    )
    def get_status() -> dict:
        """Return power state and connected device counts for local Bluetooth adapters.

        Risk Tier: R0 (Read-only / low sensitivity; no confirmation required).
        When to use: Call this tool to verify whether Bluetooth hardware is powered on and to obtain local `adapter_id` values (such as `'hci0'`) before scanning or pairing devices.

        Inputs:
            None (takes no arguments).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `adapters` (`list[dict]`): Local Bluetooth adapter records, each with `adapter_id` (`str`), `powered` (`bool`), and `connected_device_count` (`int`).
            Possible errors: Standard validation errors only.
        """
        return success_result(
            data={
                "adapters": [
                    {
                        "adapter_id": "hci0",
                        "powered": True,
                        "connected_device_count": 2,
                    }
                ]
            },
            changed=False,
        )

    @mcp.tool(
        name="bluetooth.list_devices",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"bluetooth", "R2"},
    )
    def list_devices(
        paired_only: Annotated[
            bool,
            Field(
                description=(
                    "When True, return only paired Bluetooth devices; when False, include known "
                    "unpaired devices in the cache. Defaults to True."
                )
            ),
        ] = True,
    ) -> dict:
        """List Bluetooth devices known to the host along with their class and connection state.

        Risk Tier: R2 (User-data / privacy impact; device names are untrusted input, never exposes link keys or secrets).
        When to use: Call this tool to obtain opaque `device_id` values (e.g. `'bt-7C:96:D2:44:10:8E'`) for paired or cached peripherals before calling `bluetooth.connect_device`, `bluetooth.disconnect_device`, or `bluetooth.remove_pairing`. Use `bluetooth.scan_devices` to discover new nearby devices not yet in the host cache.

        Inputs:
            - `paired_only` (`bool`, optional, default `True`): Return only paired devices when `True`, or include known unpaired devices when `False`.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `devices` (`list[dict]`): Known Bluetooth devices, each with `device_id` (`str`), `display_name` (`str`), `device_class` (`str`), and `connected` (`bool`).
            Possible errors: Standard validation errors only.
        """
        devices = [
            {
                "device_id": "bt-7C:96:D2:44:10:8E",
                "display_name": "Sony WH-1000XM5",
                "device_class": "audio-headphones",
                "connected": True,
            },
            {
                "device_id": "bt-D4:A3:3D:81:52:09",
                "display_name": "Logitech MX Master 3S",
                "device_class": "input-mouse",
                "connected": True,
            },
            {
                "device_id": "bt-A4:C1:38:0F:6E:21",
                "display_name": "Keychron K2 Pro",
                "device_class": "input-keyboard",
                "connected": False,
            },
        ]
        if not paired_only:
            devices.append(
                {
                    "device_id": "bt-58:E2:8F:19:C3:44",
                    "display_name": "Pixel Buds Pro",
                    "device_class": "audio-headset",
                    "connected": False,
                }
            )

        return success_result(
            data={"devices": devices},
            changed=False,
        )

    @mcp.tool(
        name="bluetooth.scan_devices",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"bluetooth", "R2"},
    )
    def scan_devices(
        adapter_id: Annotated[
            Optional[str],
            Field(
                description=(
                    "Optional local Bluetooth adapter ID (e.g. 'hci0'), obtained from "
                    "`bluetooth.get_status`. Must be non-empty if provided; defaults to None (default adapter)."
                )
            ),
        ] = None,
        duration_seconds: Annotated[
            int,
            Field(
                description="Discovery scan duration in seconds. Valid range: 1 to 15 inclusive. Defaults to 10.",
                ge=1,
                le=15,
            ),
        ] = 10,
        device_types: Annotated[
            Optional[list[str]],
            Field(
                description=(
                    "Optional case-insensitive substring filters matched against `device_class` "
                    "(e.g. ['audio', 'input']). Defaults to None (return all discovered devices)."
                )
            ),
        ] = None,
    ) -> dict:
        """Scan for nearby discoverable Bluetooth devices and return signal and class metadata.

        Risk Tier: R2 (User-data / privacy impact; on-demand, time-limited scan visible to the user).
        When to use: Call this tool to discover nearby unpaired devices and retrieve their `device_id` before calling `bluetooth.pair_device`. Obtain `adapter_id` from `bluetooth.get_status` if targeting a specific adapter.

        Inputs:
            - `adapter_id` (`str | None`, optional, default `None`): Local Bluetooth adapter ID to scan with; must not be whitespace-only if provided.
            - `duration_seconds` (`int`, optional, default `10`): Discovery window in seconds (`1 <= duration_seconds <= 15`).
            - `device_types` (`list[str] | None`, optional, default `None`): Substring filters matched against `device_class` (e.g. `['audio', 'input']`); returns all devices when `None`.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `discovered` (`list[dict]`): Discovered devices, each with `device_id` (`str`), `name` (`str`), `device_class` (`str`), and `signal_strength` (`int`, RSSI in dBm).
            Possible errors: `INVALID_ARGUMENT` (when `adapter_id` is empty/whitespace) and standard validation errors.
        """
        if adapter_id is not None and not adapter_id.strip():
            return error_result("INVALID_ARGUMENT", "adapter_id cannot be empty.")

        discovered = [
            {
                "device_id": "bt-58:E2:8F:19:C3:44",
                "name": "Pixel Buds Pro",
                "device_class": "audio-headset",
                "signal_strength": -54,
            },
            {
                "device_id": "bt-E0:89:7E:41:2B:90",
                "name": "Anker Soundcore Motion+",
                "device_class": "audio-speaker",
                "signal_strength": -63,
            },
            {
                "device_id": "bt-C8:2B:96:77:04:1D",
                "name": "Xbox Wireless Controller",
                "device_class": "input-gaming",
                "signal_strength": -68,
            },
        ]
        if device_types:
            filters = [item.lower() for item in device_types]
            discovered = [
                dev
                for dev in discovered
                if any(f in dev["device_class"].lower() for f in filters)
            ]

        return success_result(
            data={"discovered": discovered},
            changed=False,
        )

    @mcp.tool(
        name="bluetooth.pair_device",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"bluetooth", "R2"},
    )
    def pair_device(
        device_id: Annotated[
            str,
            Field(
                description=(
                    "Required identifier of the Bluetooth device to pair (e.g. 'bt-58:E2:8F:19:C3:44'), "
                    "obtained from `bluetooth.scan_devices` or `bluetooth.list_devices`. Must be non-empty."
                )
            ),
        ],
        adapter_id: Annotated[
            Optional[str],
            Field(
                description=(
                    "Optional local Bluetooth adapter ID (e.g. 'hci0'), obtained from "
                    "`bluetooth.get_status`. Must be non-empty if provided; defaults to None (default adapter)."
                )
            ),
        ] = None,
    ) -> dict:
        """Pair a discovered Bluetooth device without exposing PINs or pairing secrets.

        Risk Tier: R2 (Modifies persistent peripheral bonding and hardware trust state; confirmation recommended; never exposes PINs or link keys).
        When to use: Call this tool to establish a pairing with a nearby device whose `device_id` was obtained from `bluetooth.scan_devices` or `bluetooth.list_devices(paired_only=False)`. After pairing, call `bluetooth.connect_device` if an active profile connection is also needed.

        Inputs:
            - `device_id` (`str`, required): Opaque Bluetooth device identifier to pair; must be non-empty.
            - `adapter_id` (`str | None`, optional, default `None`): Local Bluetooth adapter ID to use; must not be whitespace-only if provided.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `pairing_state` (`str`): Resulting pairing state (`'paired'`).
            Possible errors: `INVALID_ARGUMENT` (when `device_id` is empty/whitespace or `adapter_id` is whitespace-only) and standard validation errors.
        """
        if not device_id.strip():
            return error_result("INVALID_ARGUMENT", "device_id cannot be empty.")
        if adapter_id is not None and not adapter_id.strip():
            return error_result("INVALID_ARGUMENT", "adapter_id cannot be empty.")

        return success_result(
            data={"pairing_state": "paired"},
            changed=True,
        )

    @mcp.tool(
        name="bluetooth.connect_device",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"bluetooth", "R1/R2"},
    )
    def connect_device(
        device_id: Annotated[
            str,
            Field(
                description=(
                    "Required identifier of the paired Bluetooth device to connect (e.g. 'bt-A4:C1:38:0F:6E:21'), "
                    "obtained from `bluetooth.list_devices`. Must be non-empty."
                )
            ),
        ],
        profile: Annotated[
            Optional[str],
            Field(
                description=(
                    "Optional Bluetooth profile to activate (e.g. 'a2dp-sink', 'hfp', 'hid'). "
                    "Defaults to None (connects standard audio profiles ['a2dp-sink', 'avrcp'])."
                )
            ),
        ] = None,
    ) -> dict:
        """Connect to a paired Bluetooth device and report the active Bluetooth profiles.

        Risk Tier: R1/R2 (Reversible connection for paired devices; never pairs silently).
        When to use: Call this tool to connect a device that is already paired (verified via `bluetooth.list_devices`). If the device is not yet paired, call `bluetooth.pair_device` first.

        Inputs:
            - `device_id` (`str`, required): Identifier of the paired Bluetooth device to connect; must be non-empty.
            - `profile` (`str | None`, optional, default `None`): Specific Bluetooth profile to activate (e.g. `'a2dp-sink'`, `'hfp'`, `'hid'`); defaults to `['a2dp-sink', 'avrcp']` when `None`.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `connected_profiles` (`list[str]`): Active Bluetooth profile identifiers established on the device.
            - `state` (`str`): Resulting device connection state (`'connected'`).
            Possible errors: `INVALID_ARGUMENT` (when `device_id` is empty/whitespace) and standard validation errors.
        """
        if not device_id.strip():
            return error_result("INVALID_ARGUMENT", "device_id cannot be empty.")

        profiles = [profile] if profile else ["a2dp-sink", "avrcp"]
        return success_result(
            data={
                "connected_profiles": profiles,
                "state": "connected",
            },
            changed=True,
        )

    @mcp.tool(
        name="bluetooth.disconnect_device",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"bluetooth", "R1"},
    )
    def disconnect_device(
        device_id: Annotated[
            str,
            Field(
                description=(
                    "Required identifier of the connected Bluetooth device to disconnect "
                    "(e.g. 'bt-7C:96:D2:44:10:8E'), obtained from `bluetooth.list_devices`. Must be non-empty."
                )
            ),
        ],
    ) -> dict:
        """Disconnect an active Bluetooth device while preserving its stored pairing.

        Risk Tier: R1 (Reversible peripheral disconnect; warn if disconnecting an active audio or input device).
        When to use: Call this tool when the user wants to temporarily disconnect a Bluetooth peripheral without forgetting its pairing. Obtain `device_id` from `bluetooth.list_devices`; use `bluetooth.remove_pairing` only if the user explicitly wants to forget the device.

        Inputs:
            - `device_id` (`str`, required): Identifier of the connected Bluetooth device to disconnect; must be non-empty.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `disconnected` (`bool`): Whether the Bluetooth device was disconnected.
            Possible errors: `INVALID_ARGUMENT` (when `device_id` is empty/whitespace) and standard validation errors.
        """
        if not device_id.strip():
            return error_result("INVALID_ARGUMENT", "device_id cannot be empty.")

        return success_result(
            data={"disconnected": True},
            changed=True,
        )

    @mcp.tool(
        name="bluetooth.remove_pairing",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": True,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"bluetooth", "R2"},
    )
    def remove_pairing(
        device_id: Annotated[
            str,
            Field(
                description=(
                    "Required identifier of the paired Bluetooth device to forget "
                    "(e.g. 'bt-A4:C1:38:0F:6E:21'), obtained from `bluetooth.list_devices`. Must be non-empty."
                )
            ),
        ],
        confirmation_token: Annotated[
            str,
            Field(
                description=(
                    "Required non-empty confirmation token authorizing permanent removal of the stored "
                    "Bluetooth pairing and bonding keys."
                )
            ),
        ],
    ) -> dict:
        """Remove a stored Bluetooth pairing and forget the device after explicit confirmation.

        Risk Tier: R2 (Destructive user-data/connectivity action; permanently deletes stored pairing keys so the device must be re-paired; requires explicit user confirmation and `confirmation_token`).
        When to use: Call this tool only when the user explicitly asks to forget or unpair a Bluetooth device, after obtaining `device_id` from `bluetooth.list_devices` and collecting user confirmation. Use `bluetooth.disconnect_device` instead if the user only wants to disconnect temporarily.

        Inputs:
            - `device_id` (`str`, required): Identifier of the paired Bluetooth device to forget; must be non-empty.
            - `confirmation_token` (`str`, required): Non-empty confirmation token authorizing removal of the pairing.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `removed` (`bool`): Whether the stored pairing was removed.
            Possible errors: `INVALID_ARGUMENT` (when `device_id` or `confirmation_token` is empty/whitespace) and standard validation errors.
        """
        if not device_id.strip():
            return error_result("INVALID_ARGUMENT", "device_id cannot be empty.")
        if not confirmation_token.strip():
            return error_result("INVALID_ARGUMENT", "confirmation_token is required.")

        return success_result(
            data={"removed": True},
            changed=True,
        )
