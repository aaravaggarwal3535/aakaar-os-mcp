"""Media tools for Aakaar OS MCP server."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field

from aakaar_os.types import error_result, success_result

_ACTION_TO_PLAYBACK_STATE = {
    "play": "playing",
    "pause": "paused",
    "play_pause": "paused",
    "next": "playing",
    "previous": "playing",
    "stop": "stopped",
}


def register_media_tools(mcp):
    """Register media tools on the FastMCP server."""

    @mcp.tool(
        name="media.get_current_session",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"media", "R2"},
    )
    def get_current_session() -> dict:
        """Return metadata, playback state, and supported controls for the active media session.

        Risk Tier: R2 (User-data / privacy impact; media titles can be private, request-driven only).
        When to use: Call this to inspect what media is currently playing or to obtain a valid `session_id` and `supported_controls` list before invoking `media.control`.

        Inputs:
            None (takes no arguments).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `session_id` (str): MPRIS media session identifier (e.g. `'org.mpris.MediaPlayer2.spotify'`).
            - `app_id` (str): Reverse-DNS application identifier of the player.
            - `app_name` (str): Human-readable application name.
            - `title` (str): Title of the active media track.
            - `artist` (str): Artist name for the active track.
            - `album` (str): Album name for the active track.
            - `playback_state` (str): Current playback state (`'playing'`, `'paused'`, or `'stopped'`).
            - `supported_controls` (list[str]): Playback actions supported by this session.
            Possible errors: Standard validation errors only.
        """
        return success_result(
            data={
                "session_id": "org.mpris.MediaPlayer2.spotify",
                "app_id": "com.spotify.Client",
                "app_name": "Spotify",
                "title": "Midnight City",
                "artist": "M83",
                "album": "Hurry Up, We're Dreaming",
                "playback_state": "playing",
                "supported_controls": [
                    "play",
                    "pause",
                    "play_pause",
                    "next",
                    "previous",
                    "stop",
                ],
            },
            changed=False,
        )

    @mcp.tool(
        name="media.control",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
        tags={"media", "R1"},
    )
    def control(
        session_id: Annotated[
            str,
            Field(
                description=(
                    "MPRIS media session identifier (e.g. 'org.mpris.MediaPlayer2.spotify'), "
                    "obtained from media.get_current_session. Must be non-empty."
                )
            ),
        ],
        action: Annotated[
            Literal["play", "pause", "play_pause", "next", "previous", "stop"],
            Field(
                description=(
                    "Playback control action to send to the session. Must be one of: "
                    "'play', 'pause', 'play_pause', 'next', 'previous', or 'stop'."
                )
            ),
        ],
    ) -> dict:
        """Send a playback control command to an active MPRIS media session.

        Risk Tier: R1 (Reversible user session media control; confirmation optional).
        When to use: Call this when the user asks to play, pause, skip, or stop media playback, after obtaining `session_id` and verifying `supported_controls` via `media.get_current_session`. Use `audio` tools instead to adjust system volume or mute state.

        Inputs:
            - `session_id` (str, required): Non-empty MPRIS media session identifier from `media.get_current_session`.
            - `action` (Literal['play', 'pause', 'play_pause', 'next', 'previous', 'stop'], required): Playback command to dispatch.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `session_id` (str): Identifier of the targeted media session.
            - `action` (str): Playback control command that was sent.
            - `accepted` (bool): Whether the player accepted the command.
            - `playback_state` (str): Resulting playback state (`'playing'`, `'paused'`, or `'stopped'`).
            Possible errors: INVALID_ARGUMENT (when `session_id` is empty or whitespace-only).
        """
        if not session_id.strip():
            return error_result("INVALID_ARGUMENT", "session_id must not be empty.")

        new_state = _ACTION_TO_PLAYBACK_STATE[action]
        return success_result(
            data={
                "session_id": session_id,
                "action": action,
                "accepted": True,
                "playback_state": new_state,
            },
            changed=True,
        )
