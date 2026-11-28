"""Audio tools for Aakaar OS MCP server."""

from __future__ import annotations

from typing import Annotated, Literal, Optional

from pydantic import Field

from aakaar_os.types import error_result, success_result

_DEFAULT_OUTPUT_DEVICE_ID = "alsa_output.pci-0000_00_1f.3.analog-stereo"
_DEFAULT_INPUT_DEVICE_ID = "alsa_input.pci-0000_00_1f.3.analog-stereo"

_DUMMY_AUDIO_DEVICES = [
    {
        "device_id": _DEFAULT_OUTPUT_DEVICE_ID,
        "name": "Built-in Audio Analog Stereo",
        "direction": "output",
        "active_profile": "output:analog-stereo",
        "is_default": True,
    },
    {
        "device_id": "bluez_output.88_C9_E8_14_2A_7B.1",
        "name": "Sony WH-1000XM5",
        "direction": "output",
        "active_profile": "a2dp-sink",
        "is_default": False,
    },
    {
        "device_id": _DEFAULT_INPUT_DEVICE_ID,
        "name": "Built-in Audio Analog Microphone",
        "direction": "input",
        "active_profile": "input:analog-stereo",
        "is_default": True,
    },
    {
        "device_id": "alsa_input.usb-Blue_Microphones_Yeti_Stereo_Microphone-00.analog-stereo",
        "name": "Blue Yeti Stereo Microphone",
        "direction": "input",
        "active_profile": "input:analog-stereo",
        "is_default": False,
    },
]


def register_audio_tools(mcp):
    """Register audio tools on the FastMCP server."""

    @mcp.tool(
        name="audio.list_devices",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"audio", "R0"},
    )
    def list_devices(
        direction: Annotated[
            Literal["output", "input", "both"],
            Field(
                description=(
                    "Filter audio endpoints by direction: 'output' (speakers/headphones), "
                    "'input' (microphones), or 'both' (all devices)."
                )
            ),
        ],
    ) -> dict:
        """List available audio input and output devices along with default selection status.

        Risk Tier: R0 (read-only, low sensitivity; no audio state is modified and no user confirmation is required).
        When to use: Call this tool to inspect available speakers, headphones, or microphones and obtain `device_id` strings before calling `audio.set_volume`, `audio.set_mute`, or `audio.set_default_device`.

        Inputs:
            - `direction` (Literal["output", "input", "both"], required): Audio endpoint direction filter (`'output'`, `'input'`, or `'both'`).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `devices` (list[dict]): Matching audio devices, each containing `device_id` (str), `name` (str), `direction` (`'output'` | `'input'`), `active_profile` (str), and `is_default` (bool).
            Possible errors: Standard validation errors only.
        """
        if direction == "both":
            devices = list(_DUMMY_AUDIO_DEVICES)
        else:
            devices = [d for d in _DUMMY_AUDIO_DEVICES if d["direction"] == direction]

        return success_result(
            data={"devices": devices},
            changed=False,
        )

    @mcp.tool(
        name="audio.get_status",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"audio", "R0"},
    )
    def get_status(
        direction: Annotated[
            Literal["output", "input", "both"],
            Field(
                description=(
                    "Audio direction to inspect: 'output', 'input', or 'both'. Defaults to 'output'."
                )
            ),
        ] = "output",
    ) -> dict:
        """Retrieve current volume percentage, mute state, and active device ID for default audio endpoint(s).

        Risk Tier: R0 (read-only, low sensitivity; inspects audio state without changing settings or requiring confirmation).
        When to use: Call this tool to check the current volume or mute status of the default speaker or microphone before adjusting levels or verifying a change.

        Inputs:
            - `direction` (Literal["output", "input", "both"], optional, default "output"): Which default endpoint(s) to query (`'output'`, `'input'`, or `'both'`).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `volume_percent` (int): Current volume percentage (0-100) for the queried endpoint (or default output when `direction='both'`).
            - `muted` (bool): Whether the queried endpoint (or default output when `direction='both'`) is muted.
            - `device_id` (str): Identifier of the active default device (or default output when `direction='both'`).
            - `output` (dict, present only when `direction='both'`): Default output status `{volume_percent: int, muted: bool, device_id: str}`.
            - `input` (dict, present only when `direction='both'`): Default input status `{volume_percent: int, muted: bool, device_id: str}`.
            Possible errors: Standard validation errors only.
        """
        if direction == "input":
            return success_result(
                data={
                    "volume_percent": 80,
                    "muted": False,
                    "device_id": _DEFAULT_INPUT_DEVICE_ID,
                },
                changed=False,
            )

        if direction == "both":
            return success_result(
                data={
                    "volume_percent": 65,
                    "muted": False,
                    "device_id": _DEFAULT_OUTPUT_DEVICE_ID,
                    "output": {
                        "volume_percent": 65,
                        "muted": False,
                        "device_id": _DEFAULT_OUTPUT_DEVICE_ID,
                    },
                    "input": {
                        "volume_percent": 80,
                        "muted": False,
                        "device_id": _DEFAULT_INPUT_DEVICE_ID,
                    },
                },
                changed=False,
            )

        return success_result(
            data={
                "volume_percent": 65,
                "muted": False,
                "device_id": _DEFAULT_OUTPUT_DEVICE_ID,
            },
            changed=False,
        )

    @mcp.tool(
        name="audio.set_volume",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"audio", "R1"},
    )
    def set_volume(
        volume_percent: Annotated[
            int,
            Field(
                description="Target volume percentage from 0 (silent) to 100 (maximum).",
                ge=0,
                le=100,
            ),
        ],
        device_id: Annotated[
            Optional[str],
            Field(
                description=(
                    "Optional audio device identifier obtained from `audio.list_devices`; must be "
                    "non-blank if provided. Defaults to None (uses the default device for `direction`)."
                )
            ),
        ] = None,
        direction: Annotated[
            Literal["output", "input"],
            Field(
                description=(
                    "Audio direction ('output' or 'input') used to pick the default device when "
                    "`device_id` is omitted. Defaults to 'output'."
                )
            ),
        ] = "output",
    ) -> dict:
        """Set the volume percentage for an audio output or input device.

        Risk Tier: R1 (reversible user setting; safely adjusts volume without destructive effects or confirmation prompts).
        When to use: Call this tool to raise, lower, or set a specific volume on the default output/input device, or pass a `device_id` from `audio.list_devices` to target a specific endpoint.

        Inputs:
            - `volume_percent` (int, required): Target volume level between 0 and 100 inclusive.
            - `device_id` (Optional[str], optional, default None): Non-empty device ID from `audio.list_devices`, or `None` to target the default device.
            - `direction` (Literal["output", "input"], optional, default "output"): Endpoint direction when `device_id` is `None`.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `applied_volume` (int): The volume percentage applied to the target device.
            - `device_id` (str): Identifier of the audio device whose volume was updated.
            Possible errors: INVALID_ARGUMENT, plus standard validation errors.
        """
        if device_id is not None and not device_id.strip():
            return error_result("INVALID_ARGUMENT", "device_id must not be empty.")

        target_device = device_id or (
            _DEFAULT_OUTPUT_DEVICE_ID if direction == "output" else _DEFAULT_INPUT_DEVICE_ID
        )
        return success_result(
            data={
                "applied_volume": volume_percent,
                "device_id": target_device,
            },
            changed=True,
        )

    @mcp.tool(
        name="audio.set_mute",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"audio", "R1"},
    )
    def set_mute(
        muted: Annotated[
            bool,
            Field(description="Target mute state: True to mute audio, False to unmute."),
        ],
        device_id: Annotated[
            Optional[str],
            Field(
                description=(
                    "Optional audio device identifier obtained from `audio.list_devices`; must be "
                    "non-blank if provided. Defaults to None (uses the default output device)."
                )
            ),
        ] = None,
    ) -> dict:
        """Mute or unmute the default output device or a specified audio device.

        Risk Tier: R1 (reversible user setting; toggles mute state without data loss or confirmation required).
        When to use: Call this tool to mute or unmute system audio output, or specify a `device_id` obtained from `audio.list_devices` to mute/unmute a specific device such as a microphone.

        Inputs:
            - `muted` (bool, required): `True` to mute the device, `False` to unmute.
            - `device_id` (Optional[str], optional, default None): Non-empty device ID from `audio.list_devices`, or `None` for the default output device.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `muted` (bool): Resulting mute state (`True` or `False`).
            - `device_id` (str): Identifier of the audio device whose mute state was updated.
            Possible errors: INVALID_ARGUMENT, plus standard validation errors.
        """
        if device_id is not None and not device_id.strip():
            return error_result("INVALID_ARGUMENT", "device_id must not be empty.")

        target_device = device_id or _DEFAULT_OUTPUT_DEVICE_ID
        return success_result(
            data={
                "muted": muted,
                "device_id": target_device,
            },
            changed=True,
        )

    @mcp.tool(
        name="audio.set_default_device",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"audio", "R1"},
    )
    def set_default_device(
        device_id: Annotated[
            str,
            Field(
                description=(
                    "Non-empty audio device identifier obtained from `audio.list_devices` to "
                    "promote as the system default."
                )
            ),
        ],
        direction: Annotated[
            Literal["output", "input"],
            Field(
                description=(
                    "Audio direction ('output' or 'input') for which the device becomes the default."
                )
            ),
        ],
    ) -> dict:
        """Set the system default audio device for output playback or input capture.

        Risk Tier: R1 (reversible user setting; switches audio routing without destructive impact or confirmation required).
        When to use: Call this tool after retrieving valid `device_id` values from `audio.list_devices` when the user wants to switch speakers, headphones, or microphones.

        Inputs:
            - `device_id` (str, required): Non-empty device ID from `audio.list_devices` matching the chosen `direction`.
            - `direction` (Literal["output", "input"], required): Audio direction (`'output'` or `'input'`) to assign.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `new_default_device` (str): Identifier of the newly assigned default audio device.
            - `direction` (str): Audio direction updated (`'output'` or `'input'`).
            - `status` (str): Application outcome string (`'applied'`).
            Possible errors: INVALID_ARGUMENT, plus standard validation errors.
        """
        if not device_id.strip():
            return error_result("INVALID_ARGUMENT", "device_id must not be empty.")

        return success_result(
            data={
                "new_default_device": device_id,
                "direction": direction,
                "status": "applied",
            },
            changed=True,
        )
