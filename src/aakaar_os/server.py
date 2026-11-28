"""Main entry point for the Aakaar OS MCP server."""

from __future__ import annotations

from fastmcp import FastMCP

from aakaar_os.prompts.os_prompts import register_prompts
from aakaar_os.resources.os_resources import register_resources
from aakaar_os.tools.accessibility_tools import register_accessibility_tools
from aakaar_os.tools.apps_tools import register_apps_tools
from aakaar_os.tools.audio_tools import register_audio_tools
from aakaar_os.tools.bluetooth_tools import register_bluetooth_tools
from aakaar_os.tools.display_tools import register_display_tools
from aakaar_os.tools.files_tools import register_files_tools
from aakaar_os.tools.media_tools import register_media_tools
from aakaar_os.tools.network_tools import register_network_tools
from aakaar_os.tools.packages_tools import register_packages_tools
from aakaar_os.tools.power_tools import register_power_tools
from aakaar_os.tools.printers_tools import register_printers_tools
from aakaar_os.tools.processes_tools import register_processes_tools
from aakaar_os.tools.services_tools import register_services_tools
from aakaar_os.tools.system_tools import register_system_tools
from aakaar_os.tools.windows_tools import register_windows_tools

mcp = FastMCP("Aakaar OS", version="0.1.0")

register_system_tools(mcp)
register_apps_tools(mcp)
register_windows_tools(mcp)
register_files_tools(mcp)
register_processes_tools(mcp)
register_services_tools(mcp)
register_display_tools(mcp)
register_audio_tools(mcp)
register_media_tools(mcp)
register_accessibility_tools(mcp)
register_network_tools(mcp)
register_bluetooth_tools(mcp)
register_power_tools(mcp)
register_packages_tools(mcp)
register_printers_tools(mcp)
register_resources(mcp)
register_prompts(mcp)


def main() -> None:
    """Run the Aakaar OS MCP server."""
    mcp.run()


if __name__ == "__main__":
    main()
