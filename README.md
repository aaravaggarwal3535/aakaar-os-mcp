# Aakaar OS MCP Server

Local Linux desktop MCP server built with **FastMCP** (`stdio` transport). Currently implements the full **93-tool**, **8-resource/template**, and **6-prompt** surface with realistic dummy responses and complete LLM-facing documentation/schemas.

## Capabilities

- **93 typed tools** across 15 subsystems (`system`, `apps`, `windows`, `files`, `processes`, `services`, `display`, `audio`, `media`, `accessibility`, `network`, `bluetooth`, `power`/`session`, `packages`, `printers`/`notifications`/`clipboard`/`screen`)
- **5 static resources** + **3 resource templates** (`os://system/overview`, `os://system/hardware`, `os://apps/catalog`, `os://settings/catalog`, `os://security/action-policy`, `os://help/{topic_id}`, `os://devices/{device_id}/summary`, `os://files/{file_handle}/metadata`)
- **6 user-invoked prompts** (`os.explain_system_status`, `os.diagnose_network`, `os.organize_files`, `os.prepare_software_update`, `os.configure_display`, `os.review_running_apps`)
- **Full reference**: see [docs/TOOLS_REFERENCE.md](docs/TOOLS_REFERENCE.md)

## Quick Start

```powershell
# Install in editable mode
pip install -e .

# Run the MCP server (stdio)
aakaar-os
# or:
python -m aakaar_os.server
```

## Inspect & Test

```powershell
# List all tools, resources, and prompts
fastmcp list src/aakaar_os/server.py --resources --prompts

# Call a tool
fastmcp call src/aakaar_os/server.py windows.list

# Run the full test suite (all 93 tools + resources + prompts)
pytest tests -v
```
