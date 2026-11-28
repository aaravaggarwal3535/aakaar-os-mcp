"""End-to-end smoke tests verifying all 93 hollow tools, 8 resources, and 6 prompts."""

from __future__ import annotations

import json
import pytest
from fastmcp import Client

from aakaar_os.server import mcp

EXPECTED_TOOL_COUNT = 93

# Sample valid arguments for every tool (tools not listed take {} / defaults).
SAMPLE_TOOL_ARGS: dict[str, dict] = {
    "system.get_resource_usage": {"metrics": ["cpu", "memory"], "sample_window_seconds": 2},
    "system.search_logs": {"query": "error", "limit": 10},
    "apps.search": {"query": "firefox"},
    "apps.get_details": {"app_id": "org.mozilla.firefox"},
    "apps.launch": {"app_id": "org.mozilla.firefox"},
    "apps.open_uri": {"uri": "https://example.com"},
    "windows.focus": {"window_id": "win_01"},
    "windows.set_state": {"window_id": "win_01", "state": "maximize"},
    "windows.close": {"window_id": "win_01"},
    "files.search": {"query": "notes"},
    "files.list_directory": {"directory_handle": "fh_docs_01"},
    "files.get_info": {"file_handle": "fh_readme_01"},
    "files.read_text": {"file_handle": "fh_readme_01"},
    "files.open": {"file_handle": "fh_readme_01"},
    "files.create_directory": {"parent_handle": "fh_docs_01", "new_name": "archive"},
    "files.create_text": {"parent_handle": "fh_docs_01", "filename": "note.txt", "content": "hello"},
    "files.update_text": {
        "file_handle": "fh_readme_01",
        "content_or_patch": "updated",
        "expected_version_hash": "sha256:abc123",
        "mode": "replace",
    },
    "files.copy": {
        "source_handle": "fh_readme_01",
        "destination_parent_handle": "fh_docs_01",
        "conflict_policy": "fail",
    },
    "files.move": {
        "source_handle": "fh_readme_01",
        "destination_parent_handle": "fh_docs_01",
        "conflict_policy": "rename",
    },
    "files.rename": {"file_handle": "fh_readme_01", "new_name": "README2.md"},
    "files.move_to_trash": {"file_handle": "fh_readme_01", "confirmation_token": "tok_test_01"},
    "files.restore_from_trash": {"trash_item_id": "trash_01"},
    "files.get_recent": {"kind": "all"},
    "processes.list": {"owner_scope": "current_user"},
    "processes.get_details": {"process_ref": "proc_4120"},
    "processes.get_resource_usage": {"process_ref": "proc_4120"},
    "processes.terminate": {"process_ref": "proc_4120", "confirmation_token": "tok_test_02"},
    "services.get_status": {"unit_id": "pipewire.service"},
    "services.control_user": {"unit_id": "syncthing.service", "action": "restart", "confirmation_token": "tok_test_03"},
    "services.get_logs": {"unit_id": "pipewire.service"},
    "display.set_brightness": {"display_id": "eDP-1", "brightness_percent": 75},
    "display.set_output_configuration": {
        "layout": [{"display_id": "eDP-1", "x": 0, "y": 0}],
        "primary_display_id": "eDP-1",
    },
    "audio.list_devices": {"direction": "both"},
    "audio.set_volume": {"volume_percent": 50},
    "audio.set_mute": {"muted": False},
    "audio.set_default_device": {"device_id": "sink-default", "direction": "output"},
    "media.control": {"session_id": "mpris_spotify", "action": "play_pause"},
    "accessibility.set_setting": {"setting_id": "high_contrast", "typed_value": "true"},
    "network.set_wifi_enabled": {"enabled": True},
    "network.connect_wifi": {"ssid_or_ap_id": "Studio-5G"},
    "network.disconnect": {"connection_id": "conn_wifi_01"},
    "network.connect_vpn": {"vpn_profile_id": "vpn_work"},
    "network.disconnect_vpn": {"vpn_connection_id": "vpn_conn_01"},
    "bluetooth.pair_device": {"device_id": "bt_01"},
    "bluetooth.connect_device": {"device_id": "bt_01"},
    "bluetooth.disconnect_device": {"device_id": "bt_01"},
    "bluetooth.remove_pairing": {"device_id": "bt_01", "confirmation_token": "tok_test_04"},
    "session.log_out": {"confirmation_token": "tok_test_05"},
    "power.set_profile": {"profile": "balanced"},
    "power.restart": {"confirmation_token": "tok_test_06"},
    "power.shutdown": {"confirmation_token": "tok_test_07"},
    "packages.search": {"query": "ripgrep"},
    "packages.get_info": {"package_id": "ripgrep"},
    "packages.install": {"package_ids": ["ripgrep"], "confirmation_token": "tok_test_08"},
    "packages.remove": {"package_ids": ["ripgrep"], "confirmation_token": "tok_test_09"},
    "packages.update_system": {"confirmation_token": "tok_test_10"},
    "printers.get_status": {"printer_id": "hp-laserjet-pro-m404"},
    "printers.print_file": {"file_handle": "fh_report_pdf", "printer_id": "hp-laserjet-pro-m404"},
    "printers.cancel_job": {"job_id": "job-4102", "confirmation_token": "tok_test_11"},
    "notifications.send": {"title": "Test", "body": "Hello from Aakaar OS"},
    "clipboard.write": {"text": "copied text"},
    "screen.capture": {"target": "active_window", "reason": "user asked to inspect UI"},
}


@pytest.mark.asyncio
async def test_catalog_counts() -> None:
    async with Client(mcp) as client:
        tools = await client.list_tools()
        resources = await client.list_resources()
        templates = await client.list_resource_templates()
        prompts = await client.list_prompts()

        assert len(tools) == EXPECTED_TOOL_COUNT
        assert len(resources) == 5
        assert len(templates) == 3
        assert len(prompts) == 6


@pytest.mark.asyncio
async def test_all_tools_callable_with_envelope() -> None:
    async with Client(mcp) as client:
        tools = await client.list_tools()
        for tool in tools:
            args = SAMPLE_TOOL_ARGS.get(tool.name, {})
            result = await client.call_tool(tool.name, args)
            assert not result.is_error, f"Tool {tool.name} returned MCP error: {result}"

            # FastMCP populates structured_content or text content
            payload = result.structured_content
            if payload is None and result.content:
                payload = json.loads(result.content[0].text)
            assert isinstance(payload, dict), f"Tool {tool.name} did not return dict payload"
            assert payload.get("status") == "success", f"Tool {tool.name} failed: {payload}"
            assert "operation_id" in payload
            assert isinstance(payload.get("data"), dict)


@pytest.mark.asyncio
async def test_resources_and_prompts_readable() -> None:
    async with Client(mcp) as client:
        for uri in [
            "os://system/overview",
            "os://system/hardware",
            "os://apps/catalog",
            "os://settings/catalog",
            "os://security/action-policy",
            "os://help/overview",
            "os://devices/eDP-1/summary",
            "os://files/fh_readme_01/metadata",
        ]:
            res = await client.read_resource(uri)
            assert len(res) >= 1
            parsed = json.loads(res[0].text)
            assert isinstance(parsed, dict)

        prompt_res = await client.get_prompt("os.explain_system_status", {"focus_area": "cpu"})
        assert len(prompt_res.messages) == 1
