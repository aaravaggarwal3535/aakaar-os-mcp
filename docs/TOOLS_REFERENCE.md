# Aakaar OS MCP Server — Complete Tool, Resource & Prompt Reference

> Auto-generated directly from live MCP `tools/list`, `resources/list`, `resources/templates/list`, and `prompts/list`.
> **Tools:** 93 · **Resources:** 5 · **Resource Templates:** 3 · **Prompts:** 6

---

## Standard Tool Output Envelope

Every tool returns a JSON-serializable `ToolResult` envelope:

```json
{
  "status": "success | partial | needs_confirmation | input_required | failed",
  "operation_id": "op_xxxxxxxxxxxx",
  "data": { "...": "tool-specific payload" },
  "warnings": [],
  "changed": false,
  "retryable": false,
  "error": null
}
```

---

## Resources (5)

### `os://system/overview`

Read-only sanitized OS release, kernel, desktop session, uptime, and server capability limits.

When to read: Use as application-controlled context to understand the OS distribution,
active desktop environment, enabled subsystems, and global server bounds before calling tools.
Reading this resource never mutates state and never exposes serials or secrets.

Returns JSON containing:
- `server`: `{name, version, protocol_version}`
- `os`: `{name, version, pretty_name, id, kernel, architecture, hostname, uptime_seconds}`
- `desktop`: `{environment, version, session_type, compositor, locale, timezone}`
- `capabilities`: `{subsystems[], limits{max_search_results, max_log_lines, max_file_read_bytes, ...}}`

### `os://system/hardware`

Read-only sanitized CPU, memory, GPU, and connected display hardware summary.

When to read: Use to answer hardware specification questions (CPU cores, RAM size, GPU model,
monitor resolutions) without running mutating calls. Unique hardware serials are omitted.

Returns JSON containing:
- `cpu`: `{model, vendor, architecture, physical_cores, logical_processors, base_clock_mhz, max_boost_mhz}`
- `memory`: `{total_bytes, available_bytes, used_bytes, swap_total_bytes, swap_used_bytes}`
- `gpus`: list of `{id, vendor, model, driver, vram_bytes, is_primary}`
- `displays`: list of `{id, name, resolution{width, height}, refresh_rate_hz, scale, primary, connected}`

### `os://apps/catalog`

Read-only catalog of installed desktop applications, IDs, categories, and launch status.

When to read: Use to discover valid reverse-DNS `app_id` values (e.g. `'org.mozilla.firefox'`)
before calling `apps.launch` or `apps.get_details`. Never exposes raw Exec command lines.

Returns JSON containing:
- `total` (int): Number of cataloged apps.
- `apps`: list of `{app_id, name, categories[], launchable, running, package_source}`.

### `os://settings/catalog`

Read-only schema of supported OS settings, valid value types, numeric bounds, enums, and risk tiers.

When to read: Use to check allowed ranges/enums before calling setting tools (`display.set_brightness`,
`audio.set_volume`, `power.set_profile`, `accessibility.set_setting`). Reading this resource never changes settings.

Returns JSON containing:
- `settings`: list of `{key, subsystem, value_type, unit?, min?, max?, enum_values?, default, risk_tier, description}`.

### `os://security/action-policy`

Read-only action risk policy explaining R0-R3 tiers, confirmation rules, and security boundaries.

When to read: Use to understand which risk tiers require explicit user confirmation (`confirmation_token`)
and what security boundaries apply (no secrets in model context, scoped file handles, trash over permanent delete).

Returns JSON containing:
- `policy_version` (str): Policy specification version.
- `risk_tiers`: list of `{tier, label, confirmation, description, examples[]}`.
- `global_rules`: list of mandatory security invariants enforced by the OS broker.

---

## Resource Templates (3)

### `os://help/{topic_id}`

Read-only versioned help documentation for Aakaar OS features and recovery workflows.

Inputs:
    - `topic_id` (str): Topic key (e.g. `'overview'`, `'files'`, `'display'`, `'network'`, `'security'`).

Returns JSON containing:
- `topic_id` (str), `doc_version` (str), `found` (bool), and either `title`/`summary`/`tips` or `available_topics[]`.

### `os://devices/{device_id}/summary`

Read-only sanitized summary properties for a known display, audio, network, or Bluetooth device.

Inputs:
    - `device_id` (str): Opaque device ID obtained from hardware, display, audio, network, or Bluetooth list tools.

Returns JSON containing:
- `device_id` (str), `kind` (str), `name` (str), `status` (str), and sanitized `properties` (dict; never exposes secrets or hardware serials).

### `os://files/{file_handle}/metadata`

Read-only metadata for a user-selected or in-scope file handle without reading file contents.

Inputs:
    - `file_handle` (str): Opaque handle within approved directory roots (no arbitrary filesystem paths).

Returns JSON containing:
- `file_handle` (str), `name` (str), `kind` ('file'|'directory'), `mime_type` (str), `size_bytes` (int), `modified_at` (str), `permissions` (str), `scope` (str), `readable` (bool), `writable` (bool).

---

## Prompts (6)

### `os.explain_system_status(focus_area?)`

Guided diagnostic workflow to inspect and explain current Aakaar OS health in plain language.

When to use: User-invoked prompt for summarizing OS status without changing any settings.
Inputs:
    - `focus_area` (Optional[str], default=None): Specific subsystem to prioritize.
Outputs:
    List containing one user `Message` instructing the assistant to inspect `os://system/overview`,
    `os://system/hardware`, and read-only `system.*` / `processes.*` tools.

**Arguments:**
- `focus_area` (optional): Optional subsystem to emphasize (e.g. 'cpu', 'memory', 'storage', 'battery', 'thermal').

Provide a value matching the following JSON schema: {"anyOf":[{"type":"string"},{"type":"null"}],"description":"Optional subsystem to emphasize (e.g. 'cpu', 'memory', 'storage', 'battery', 'thermal')."}. Encode non-string values as JSON.

### `os.diagnose_network(interface_id?)`

Guided read-only workflow to diagnose network connectivity, DNS, and gateway reachability.

When to use: User-invoked prompt for troubleshooting Wi-Fi, Ethernet, DNS, or VPN issues. Does not auto-modify settings.
Inputs:
    - `interface_id` (Optional[str], default=None): Specific interface ID or `'current'`.
Outputs:
    List containing one user `Message` guiding read-only calls to `network.get_status`, `network.list_interfaces`, and `network.test_connectivity`.

**Arguments:**
- `interface_id` (optional): Optional interface ID (e.g. 'wlp0s20f3') or 'current'; omit to inspect all interfaces.

Provide a value matching the following JSON schema: {"anyOf":[{"type":"string"},{"type":"null"}],"description":"Optional interface ID (e.g. 'wlp0s20f3') or 'current'; omit to inspect all interfaces."}. Encode non-string values as JSON.

### `os.organize_files(directory_handle, goal)`

Guided planning workflow to propose safe, reversible file-organization steps before execution.

When to use: User-invoked prompt to plan moves, renames, or folder creation inside an approved directory handle.
Inputs:
    - `directory_handle` (str, required): Opaque handle of the target directory.
    - `goal` (str, required): Desired organization outcome.
Outputs:
    List containing one user `Message` instructing the assistant to preview all changes and ask for explicit confirmation before executing R2 file mutations.

**Arguments:**
- `directory_handle` (required): Opaque directory handle obtained from `files.search` or `files.list_directory`.

Provide a value matching the following JSON schema: {"description":"Opaque directory handle obtained from `files.search` or `files.list_directory`.","type":"string"}. Encode non-string values as JSON.
- `goal` (required): User's organization objective (e.g. 'group PDFs by quarter and move old installers to trash').

Provide a value matching the following JSON schema: {"description":"User's organization objective (e.g. 'group PDFs by quarter and move old installers to trash').","type":"string"}. Encode non-string values as JSON.

### `os.prepare_software_update(update_scope?)`

Guided pre-update check to review pending updates, battery/AC state, and disk space before R3 installation.

When to use: User-invoked prompt to build a safe update plan; installation still requires separate R3 tool calls and explicit confirmation.
Inputs:
    - `update_scope` (Optional[str], default=None): Update scope (e.g. `'security'`, `'all'`).
Outputs:
    List containing one user `Message` guiding calls to `packages.check_updates`, `packages.list_updates`, `power.get_status`, and `system.get_storage_overview`.

**Arguments:**
- `update_scope` (optional): Optional scope filter such as 'security' or 'all'; omit to review all available updates.

Provide a value matching the following JSON schema: {"anyOf":[{"type":"string"},{"type":"null"}],"description":"Optional scope filter such as 'security' or 'all'; omit to review all available updates."}. Encode non-string values as JSON.

### `os.configure_display(display_id)`

Guided workflow to inspect a connected display and plan reversible resolution, scaling, or brightness changes.

When to use: User-invoked prompt for tuning monitor layout, scale, refresh rate, or brightness with rollback protection.
Inputs:
    - `display_id` (str, required): Target display identifier.
Outputs:
    List containing one user `Message` instructing the assistant to inspect `display.get_configuration`, `os://settings/catalog`, and `os://devices/{display_id}/summary`.

**Arguments:**
- `display_id` (required): Opaque display ID obtained from `display.get_configuration` (e.g. 'eDP-1', 'DP-1').

Provide a value matching the following JSON schema: {"description":"Opaque display ID obtained from `display.get_configuration` (e.g. 'eDP-1', 'DP-1').","type":"string"}. Encode non-string values as JSON.

### `os.review_running_apps(app_filter?)`

Guided workflow to summarize running desktop apps, open windows, and CPU/memory footprint.

When to use: User-invoked prompt to inspect active apps and processes without exposing private window contents or process arguments.
Inputs:
    - `app_filter` (Optional[str], default=None): Optional app filter string.
Outputs:
    List containing one user `Message` guiding calls to `windows.list`, `processes.list`, and `os://apps/catalog`.

**Arguments:**
- `app_filter` (optional): Optional application name or reverse-DNS app_id filter; omit to review all running apps.

Provide a value matching the following JSON schema: {"anyOf":[{"type":"string"},{"type":"null"}],"description":"Optional application name or reverse-DNS app_id filter; omit to review all running apps."}. Encode non-string values as JSON.

---

## Tools (93)

### 01. `system.get_overview`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Return OS release, kernel, desktop session, uptime, health flags, and capability IDs.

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

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {}
}
```
</details>

### 02. `system.get_hardware_summary`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Return a summary of CPU, memory, GPU, displays, audio devices, and network interfaces.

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

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "include": {
      "anyOf": [
        {
          "items": {
            "enum": [
              "cpu",
              "memory",
              "gpu",
              "display",
              "audio",
              "network"
            ],
            "type": "string"
          },
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional list of hardware subsystems to include ('cpu', 'memory', 'gpu', 'display', 'audio', 'network'). Omit or pass None to return all subsystems."
    }
  }
}
```
</details>

### 03. `system.get_resource_usage`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Return sampled CPU, memory, swap, and GPU resource usage.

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

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "metrics": {
      "description": "Non-empty list of resource metrics to sample. Valid values (case-insensitive): 'cpu', 'memory', 'swap', 'gpu'.",
      "items": {
        "type": "string"
      },
      "minItems": 1,
      "type": "array"
    },
    "sample_window_seconds": {
      "default": 3,
      "description": "Sampling window duration in seconds, bounded between 1 and 10 (default 3).",
      "maximum": 10,
      "minimum": 1,
      "type": "integer"
    }
  },
  "required": [
    "metrics"
  ]
}
```
</details>

### 04. `system.get_storage_overview`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Return mounted filesystem capacities, usage, and read-only status.

Risk Tier: R0 (Read-only, low sensitivity; purely observational, no confirmation required).
When to use: Call to inspect disk space, filesystem types, or read-only mount status across internal or removable filesystems. To browse or modify files within user directories, use the `files` tools with opaque file handles instead.

Inputs:
    - `mount_ids` (Optional[list[str]], optional, default None): Filter to specific mount IDs obtained from a prior unfiltered `system.get_storage_overview` call; omit or pass None for all mounts.
    - `include_removable` (bool, optional, default False): Set True to include removable media mounts in addition to fixed internal mounts.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `mounts` (list[dict]): Matching mounted filesystems, each with `id` (str), `label` (str), `fs_type` (str), `capacity_bytes` (int), `used_bytes` (int), `free_bytes` (int), and `read_only` (bool).
    Possible errors: Standard validation errors only.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "mount_ids": {
      "anyOf": [
        {
          "items": {
            "type": "string"
          },
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional list of mount IDs (e.g. ['mnt_root', 'mnt_home']) to filter results; omit or pass None to return all matching mounts. Obtain mount IDs from an unfiltered call."
    },
    "include_removable": {
      "default": false,
      "description": "Whether to include removable storage mounts such as USB drives (default False).",
      "type": "boolean"
    }
  }
}
```
</details>

### 05. `system.get_battery_status`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Return battery presence, charge percentage, power state, and remaining time estimates.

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

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {}
}
```
</details>

### 06. `system.get_thermal_status`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Return thermal zone temperatures, throttling state, and optional fan speeds.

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

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "include_fans": {
      "default": false,
      "description": "Whether to include hardware fan RPM readings in the response (default False).",
      "type": "boolean"
    }
  }
}
```
</details>

### 07. `system.search_logs`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Search redacted system journal entries by query, time window, and component.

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

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "query": {
      "description": "Non-empty case-insensitive substring matched against redacted log messages and component names.",
      "minLength": 1,
      "type": "string"
    },
    "since": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional start time filter as an ISO-8601 timestamp or relative window like '1h' (default None)."
    },
    "component_ids": {
      "anyOf": [
        {
          "items": {
            "type": "string"
          },
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional list of exact component or unit IDs (e.g. ['NetworkManager', 'kernel']) to filter results (default None)."
    },
    "limit": {
      "default": 25,
      "description": "Maximum number of matching log entries to return, bounded between 1 and 100 (default 25).",
      "maximum": 100,
      "minimum": 1,
      "type": "integer"
    }
  },
  "required": [
    "query"
  ]
}
```
</details>

### 08. `apps.list_installed`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

List installed desktop applications with optional category filtering and pagination.

Risk Tier: R0 (Read-only, low sensitivity; purely observational, no confirmation required).
When to use: Call to browse installed applications or discover valid `app_id` values before calling `apps.get_details`, `apps.launch`, or `apps.open_uri`. If you already have a name or keyword to look up, `apps.search` is usually faster.

Inputs:
    - `category` (Optional[str], optional, default None): Case-insensitive category filter (e.g. `'office'`, `'network'`, `'utilities'`, `'development'`, `'graphics'`, `'audio-video'`, `'system'`).
    - `include_system` (bool, optional, default False): Set True to include system and internal portal/daemon entries.
    - `cursor` (Optional[str], optional, default None): Opaque pagination cursor returned as `next_cursor` by a previous call.
    - `limit` (int, optional, default 25): Maximum applications to return per page (1 to 100 inclusive).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `apps` (list[dict]): Page of installed applications, each with `app_id` (str), `display_name` (str), `category` (str), `icon_ref` (str), and `launchable` (bool).
    - `next_cursor` (str, present only when more pages exist): Opaque cursor string to pass to a subsequent `apps.list_installed` call.
    Possible errors: INVALID_ARGUMENT (when `cursor` has an invalid format or negative offset), plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "category": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional case-insensitive category filter, e.g. 'office', 'network', 'utilities', 'development', 'graphics', 'audio-video', or 'system' (default None)."
    },
    "include_system": {
      "default": false,
      "description": "Whether to include system and internal background applications (default False).",
      "type": "boolean"
    },
    "cursor": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Opaque pagination cursor (e.g. 'offset:25') obtained from `next_cursor` in a previous apps.list_installed response (default None)."
    },
    "limit": {
      "default": 25,
      "description": "Maximum number of applications to return per page, bounded between 1 and 100 (default 25).",
      "maximum": 100,
      "minimum": 1,
      "type": "integer"
    }
  }
}
```
</details>

### 09. `apps.search`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Search installed applications by name, ID, or keyword.

Risk Tier: R0 (Read-only, low sensitivity; purely observational, no confirmation required).
When to use: Call to resolve a user-provided app name or task keyword (e.g. 'browser', 'editor', 'firefox') into an exact `app_id` before calling `apps.get_details` or `apps.launch`. If `ambiguous` is True, clarify with the user or inspect `apps.get_details` before launching.

Inputs:
    - `query` (str, required): Non-empty case-insensitive search string matched against `display_name`, `app_id`, and application keywords.
    - `category` (Optional[str], optional, default None): Optional case-insensitive category filter to restrict matches.
    - `limit` (int, optional, default 10): Maximum number of matching applications to return (1 to 50 inclusive).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `results` (list[dict]): Matching applications (up to `limit`), each with `app_id` (str), `display_name` (str), and `match_reason` (str).
    - `ambiguous` (bool): True when more than one application matched within the returned results.
    Possible errors: INVALID_ARGUMENT (when `query` is blank/whitespace-only), plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "query": {
      "description": "Non-empty case-insensitive search query matched against application display name, app_id, or keywords.",
      "minLength": 1,
      "type": "string"
    },
    "category": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional case-insensitive category filter to narrow results (default None)."
    },
    "limit": {
      "default": 10,
      "description": "Maximum number of matching applications to return, bounded between 1 and 50 (default 10).",
      "maximum": 50,
      "minimum": 1,
      "type": "integer"
    }
  },
  "required": [
    "query"
  ]
}
```
</details>

### 10. `apps.get_details`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Retrieve detailed metadata for an installed desktop application.

Risk Tier: R0 (Read-only, low sensitivity; purely observational, no confirmation required).
When to use: Call after obtaining an `app_id` from `apps.list_installed` or `apps.search` to verify version, trust provenance (`trust_label`), `.desktop` entry ID, or whether `launch_capable` is True before launching. Do not guess `app_id` strings; search first if unknown.

Inputs:
    - `app_id` (str, required): Non-empty desktop application ID (matched case-insensitively) obtained from `apps.list_installed` or `apps.search`.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `name` (str): Human-readable display name of the application.
    - `app_id` (str): Canonical installed desktop application identifier.
    - `version` (str): Installed application version string.
    - `desktop_entry_id` (str): Associated `.desktop` entry filename.
    - `trust_label` (str): Package provenance classification (e.g. `'verified-os'`, `'verified-repo'`, `'verified-flatpak'`, `'third-party-signed'`).
    - `launch_capable` (bool): Whether the application can be directly launched.
    Possible errors: NOT_FOUND (when `app_id` is not installed), plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "app_id": {
      "description": "Installed desktop application identifier (e.g. 'org.mozilla.firefox'), matched case-insensitively. Obtain valid IDs from apps.list_installed or apps.search.",
      "minLength": 1,
      "type": "string"
    }
  },
  "required": [
    "app_id"
  ]
}
```
</details>

### 11. `apps.launch`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False`

Launch an installed desktop application, optionally with file handles or a workspace hint.

Risk Tier: R1 (Reversible user session action; launches an allowlisted desktop entry without shell commands).
When to use: Call when the user wants to start an installed application, optionally opening specific files via opaque `file_handles` from `files.search` or `files.list_directory`. Obtain `app_id` via `apps.search` or `apps.list_installed` first, and avoid launching non-launchable system components.

Inputs:
    - `app_id` (str, required): Non-empty desktop application identifier obtained from `apps.list_installed` or `apps.search`.
    - `file_handles` (Optional[list[str]], optional, default None): Optional list of opaque file handles to open with the application.
    - `workspace_hint` (Optional[str], optional, default None): Optional desktop workspace name or index hint.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `launch_state` (str): `'accepted'` when the launch is started, or `'failed'` when the target is a non-launchable system component (with `changed=False` and a warning).
    - `process_handle` (str | None): Opaque handle for the newly started process when accepted, or None if failed.
    - `display_name` (str): Human-readable display name of the application.
    Possible errors: NOT_FOUND (when `app_id` is not installed), plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "app_id": {
      "description": "Installed desktop application identifier to launch (e.g. 'org.mozilla.firefox'). Obtain valid IDs from apps.list_installed or apps.search.",
      "minLength": 1,
      "type": "string"
    },
    "file_handles": {
      "anyOf": [
        {
          "items": {
            "type": "string"
          },
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional list of opaque file handles (obtained from files.search or files.list_directory) to pass to the application on launch (default None)."
    },
    "workspace_hint": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional target workspace name or index hint where the app window should open (default None)."
    }
  },
  "required": [
    "app_id"
  ]
}
```
</details>

### 12. `apps.open_uri`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=True`

Open a URI with the default or explicitly specified desktop handler application.

Risk Tier: R1 (Reversible user session action; validates URI scheme and delegates to desktop default handler).
When to use: Call when the user asks to open a web link, `mailto:` address, or `file://` URI in a desktop application. Supported default schemes are `http`, `https`, `mailto`, and `file`; pass `handler_app_id` (from `apps.list_installed` or `apps.search`) to override the default handler or handle custom schemes.

Inputs:
    - `uri` (str, required): Non-empty URI containing a valid scheme (e.g. `'https://example.com'`).
    - `handler_app_id` (Optional[str], optional, default None): Optional explicit installed application ID to handle the URI instead of the default scheme handler.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `accepted` (bool): True if the URI was accepted for opening, or False if an explicit `handler_app_id` is non-launchable.
    - `handler` (str): Canonical `app_id` of the resolved default or explicit handler application.
    Possible errors: INVALID_ARGUMENT (when `uri` has no scheme), NOT_FOUND (when `handler_app_id` is not installed), UNSUPPORTED (when no default handler is registered for the URI scheme), plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "uri": {
      "description": "URI with a valid scheme to open using a desktop handler, e.g. 'https://example.com', 'mailto:user@example.com', or 'file:///...'.",
      "minLength": 1,
      "type": "string"
    },
    "handler_app_id": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional explicit application ID (obtained from apps.list_installed or apps.search) to handle the URI instead of the default scheme handler (default None)."
    }
  },
  "required": [
    "uri"
  ]
}
```
</details>

### 13. `windows.list`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

List open desktop windows with optional application and minimized-state filtering.

Risk Tier: R2 (User-data / privacy impact; window titles can reveal private content, return only when needed).
When to use: Call this before focusing, resizing, or closing a window to discover valid `window_id` values and current window states. Do not use this to inspect full document contents or unsanitized secrets.

Inputs:
    - `app_id` (Optional[str], optional, default=None): Reverse-DNS application ID to filter by (e.g. `'org.mozilla.firefox'`); must not be empty or whitespace-only when provided.
    - `include_minimized` (bool, optional, default=False): Set to `True` to include windows whose state is `'minimized'`.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `windows` (list[dict]): List of matching window records, each with `window_id` (str), `app_id` (str), `title_sanitized` (str), `state` (str), and `workspace` (int).
    Possible errors: INVALID_ARGUMENT (when `app_id` is empty or whitespace-only).

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "app_id": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional reverse-DNS application ID to filter windows (e.g. 'org.mozilla.firefox', 'com.visualstudio.code'), obtained from apps.search or windows.get_active. Must be non-empty if provided; defaults to None (all applications)."
    },
    "include_minimized": {
      "default": false,
      "description": "Whether to include minimized windows in the returned list. Defaults to False (minimized windows are omitted).",
      "type": "boolean"
    }
  }
}
```
</details>

### 14. `windows.get_active`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Return metadata for the currently focused desktop window.

Risk Tier: R2 (User-data / privacy impact; discloses active window context only on explicit need).
When to use: Call this to identify which application and `window_id` currently hold desktop focus before performing window actions or contextual help. Use `windows.list` instead if you need all open windows.

Inputs:
    None (takes no arguments).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `window_id` (str): Opaque identifier of the active window.
    - `app_id` (str): Reverse-DNS application identifier owning the active window.
    - `title_sanitized` (str): Privacy-sanitized window title.
    - `state` (str): Current display state (`'normal'`, `'maximized'`, `'minimized'`, or `'fullscreen'`).
    Possible errors: Standard validation errors only.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {}
}
```
</details>

### 15. `windows.focus`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Bring the specified desktop window to the foreground and give it input focus.

Risk Tier: R1 (Reversible user session focus change; no data loss; confirmation optional).
When to use: Call this when the user asks to switch to or surface an existing window after obtaining its `window_id` from `windows.list` or `windows.get_active`. To launch an application that is not yet open, use `apps.launch` instead.

Inputs:
    - `window_id` (str, required): Non-empty opaque window identifier from `windows.list` or `windows.get_active`.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `focused` (bool): Whether focus was granted to the target window.
    - `state` (str): Resulting window state (minimized windows are restored to `'normal'`; otherwise preserves current state).
    Possible errors: INVALID_ARGUMENT (when `window_id` is empty or whitespace-only).

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "window_id": {
      "description": "Opaque window identifier to bring to the foreground (e.g. 'win_01a8f3c2'), obtained from windows.list or windows.get_active. Must be non-empty.",
      "minLength": 1,
      "type": "string"
    }
  },
  "required": [
    "window_id"
  ]
}
```
</details>

### 16. `windows.set_state`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Change the display state of the specified window.

Risk Tier: R1 (Reversible user session window geometry change; confirmation optional).
When to use: Call this to minimize, maximize, restore, or fullscreen an existing window using a `window_id` obtained from `windows.list` or `windows.get_active`. Do not use this to terminate or close a window; use `windows.close` for closing.

Inputs:
    - `window_id` (str, required): Non-empty opaque window identifier from `windows.list` or `windows.get_active`.
    - `state` (Literal['minimize', 'maximize', 'restore', 'fullscreen'], required): Requested window state transition.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `new_state` (str): Normalized resulting window state (`'minimized'`, `'maximized'`, `'normal'`, or `'fullscreen'`).
    Possible errors: INVALID_ARGUMENT (when `window_id` is empty or whitespace-only).

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "window_id": {
      "description": "Opaque window identifier to update (e.g. 'win_01a8f3c2'), obtained from windows.list or windows.get_active. Must be non-empty.",
      "minLength": 1,
      "type": "string"
    },
    "state": {
      "description": "Target window state transition. Must be one of: 'minimize', 'maximize', 'restore', or 'fullscreen'.",
      "enum": [
        "minimize",
        "maximize",
        "restore",
        "fullscreen"
      ],
      "type": "string"
    }
  },
  "required": [
    "window_id",
    "state"
  ]
}
```
</details>

### 17. `windows.close`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False`

Send a graceful close request to the specified desktop window.

Risk Tier: R2 (User-data impact; closing a window may affect active workflows or prompt for unsaved work; confirmation recommended).
When to use: Call this when the user asks to close a specific window, after obtaining its `window_id` from `windows.list` or `windows.get_active` and verifying the target window. For unresponsive processes that ignore graceful close, inspect and manage via `processes` tools instead.

Inputs:
    - `window_id` (str, required): Non-empty opaque window identifier from `windows.list` or `windows.get_active`.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `result` (str): Outcome of the close request (e.g. `'close_requested'`).
    Possible errors: INVALID_ARGUMENT (when `window_id` is empty or whitespace-only).

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "window_id": {
      "description": "Opaque window identifier to close (e.g. 'win_01a8f3c2'), obtained from windows.list or windows.get_active. Must be non-empty.",
      "minLength": 1,
      "type": "string"
    }
  },
  "required": [
    "window_id"
  ]
}
```
</details>

### 18. `files.search`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Search user files by name, path, or indexed content within authorized directories.

Risk Tier: R2 (User-data / privacy impact; scoped to user-approved roots only, filenames are untrusted data).
When to use: Call this tool to locate files and obtain `file_handle` values before calling `files.get_info`, `files.read_text`, or file modification tools. Do not use arbitrary filesystem paths; only operate within indexed user directories.

Inputs:
    - `query` (str, required): Non-blank search string for filenames, paths, or indexed text (`min_length=1`).
    - `roots` (list[str] | None, optional, default `None`): Directory handles (`dh_*`) or root labels restricting search scope.
    - `file_types` (list[str] | None, optional, default `None`): Extensions/types filter (e.g., `["md", "pdf"]`).
    - `modified_after` (str | None, optional, default `None`): ISO-8601 timestamp lower bound for modification time.
    - `cursor` (str | None, optional, default `None`): Pagination cursor from a prior `files.search` response.
    - `limit` (int, optional, default `25`): Maximum results to return (`1 <= limit <= 50`).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `results` (list[dict]): Matching entries, each containing `file_handle` (str), `display_path` (str), `file_type` (str), `modified` (str), and `match_reason` (str).
    - `next_cursor` (str | None): Opaque cursor for the next page, or `None` if no further results exist.
    Possible errors: INVALID_ARGUMENT (blank `query`), plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "query": {
      "description": "Non-blank search query string for file names, paths, or indexed content (min length 1).",
      "minLength": 1,
      "type": "string"
    },
    "roots": {
      "anyOf": [
        {
          "items": {
            "type": "string"
          },
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional list of directory handles (e.g. 'dh_*', obtained from files.list_directory or prior search results) or root labels to restrict search scope. Defaults to None (all indexed user directories)."
    },
    "file_types": {
      "anyOf": [
        {
          "items": {
            "type": "string"
          },
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional list of file extensions or types to filter by (e.g. ['md', 'pdf']; case-insensitive, leading dots stripped). Defaults to None."
    },
    "modified_after": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional ISO-8601 timestamp lower bound for file modification time (e.g. '2026-11-25T00:00:00Z'). Defaults to None."
    },
    "cursor": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional opaque pagination cursor from a previous files.search response's next_cursor field. Defaults to None."
    },
    "limit": {
      "default": 25,
      "description": "Maximum number of matching file results to return per page (integer 1..50, default 25).",
      "maximum": 50,
      "minimum": 1,
      "type": "integer"
    }
  },
  "required": [
    "query"
  ]
}
```
</details>

### 19. `files.list_directory`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

List direct children of an authorized directory identified by handle.

Risk Tier: R2 (User-data / privacy impact; scoped to approved roots with symlink policy enforcement).
When to use: Call this tool to browse folder contents and discover child `file_handle` or `directory_handle` values. Obtain `directory_handle` from a parent listing, `files.search`, or `files.create_directory`; this tool does not recurse into subdirectories.

Inputs:
    - `directory_handle` (str, required): Opaque directory handle (`min_length=1`).
    - `include_hidden` (bool, optional, default `False`): Include dot-prefixed hidden files and folders if `True`.
    - `cursor` (str | None, optional, default `None`): Pagination cursor from a prior `files.list_directory` call.
    - `limit` (int, optional, default `25`): Maximum entries to return (`1 <= limit <= 100`).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `children` (list[dict]): Direct child entries, each containing `handle` (str), `name` (str), `type` (str: `"file"` or `"directory"`), `size_bytes` (int), and `modified` (str).
    - `next_cursor` (str | None): Opaque cursor for the next page, or `None` if complete.
    Possible errors: Standard validation errors only.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "directory_handle": {
      "description": "Opaque handle of the directory to list (e.g. 'dh_*', obtained from files.search, a parent files.list_directory call, or files.create_directory; min length 1).",
      "minLength": 1,
      "type": "string"
    },
    "include_hidden": {
      "default": false,
      "description": "Whether to include dot-prefixed hidden entries in the listing. Defaults to False.",
      "type": "boolean"
    },
    "cursor": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional opaque pagination cursor from a previous files.list_directory response's next_cursor field. Defaults to None."
    },
    "limit": {
      "default": 25,
      "description": "Maximum number of directory entries to return per page (integer 1..100, default 25).",
      "maximum": 100,
      "minimum": 1,
      "type": "integer"
    }
  },
  "required": [
    "directory_handle"
  ]
}
```
</details>

### 20. `files.get_info`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Return metadata, timestamps, MIME type, and permissions summary for a file or directory handle.

Risk Tier: R2 (User-data / privacy impact; scoped handle metadata only, omits owner IDs by default).
When to use: Call this before `files.read_text` to check file size, MIME type, and permissions, or when verifying an entry discovered via `files.search`, `files.list_directory`, or `files.get_recent`.

Inputs:
    - `file_handle` (str, required): Opaque file or directory handle (`min_length=1`).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `type` (str): Entry kind (`"file"` or `"directory"`).
    - `size_bytes` (int): Item size in bytes.
    - `created` (str): ISO-8601 creation timestamp.
    - `modified` (str): ISO-8601 last modification timestamp.
    - `mime_type` (str): Detected MIME type (e.g., `"text/markdown"`).
    - `permissions_summary` (str): Human-readable permissions and ownership summary.
    - `canonical_path_label` (str): Redacted display path within user directories.
    Possible errors: Standard validation errors only.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "file_handle": {
      "description": "Opaque handle of the file ('fh_*') or directory ('dh_*') to inspect, obtained from files.search, files.list_directory, or files.get_recent (min length 1).",
      "minLength": 1,
      "type": "string"
    }
  },
  "required": [
    "file_handle"
  ]
}
```
</details>

### 21. `files.read_text`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Read UTF-8 text content and the current version hash from a file handle with optional line slicing.

Risk Tier: R2 (User-data / privacy impact; explicit user intent required, never reads credential stores).
When to use: Call this tool to inspect text file contents or obtain `version_hash` prior to calling `files.update_text`. Check `files.get_info` first on unknown handles to confirm the file is text and within size limits; do not use for binary files.

Inputs:
    - `file_handle` (str, required): Opaque text file handle (`min_length=1`).
    - `max_bytes` (int, optional, default `65536`): Maximum bytes to return (`1 <= max_bytes <= 1048576`).
    - `start_line` (int | None, optional, default `None`): 1-based starting line number (`>= 1`).
    - `line_count` (int | None, optional, default `None`): Maximum lines to return from `start_line` (`1 <= line_count <= 5000`).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `content` (str): Decoded file text (possibly sliced or byte-truncated).
    - `encoding` (str): Character encoding used to decode the content (e.g., `"utf-8"`).
    - `truncated` (bool): `True` if encoded content exceeded `max_bytes` and was truncated.
    - `version_hash` (str): Current version digest (`sha256:...`) for optimistic concurrency in `files.update_text`.
    Possible errors: Standard validation errors only.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "file_handle": {
      "description": "Opaque handle ('fh_*') of the text file to read, obtained from files.search, files.list_directory, or files.get_recent (min length 1).",
      "minLength": 1,
      "type": "string"
    },
    "max_bytes": {
      "default": 65536,
      "description": "Maximum number of UTF-8 bytes to return from the file (integer 1..1048576, default 65536).",
      "maximum": 1048576,
      "minimum": 1,
      "type": "integer"
    },
    "start_line": {
      "anyOf": [
        {
          "minimum": 1,
          "type": "integer"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional 1-based starting line number for line slicing (integer >= 1). Defaults to None (start from line 1)."
    },
    "line_count": {
      "anyOf": [
        {
          "maximum": 5000,
          "minimum": 1,
          "type": "integer"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional maximum number of lines to return starting at start_line (integer 1..5000). Defaults to None (no line cap)."
    }
  },
  "required": [
    "file_handle"
  ]
}
```
</details>

### 22. `files.open`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False`

Open a file in the user's desktop session using the default MIME handler or a specified application.

Risk Tier: R1/R2 (Opens scoped file handle via portal/default desktop app; never executes arbitrary paths).
When to use: Call this when the user wants to view or edit a file in a GUI application rather than reading its text in chat. Obtain `file_handle` from `files.search` or `files.list_directory`, and optionally obtain `app_id` from `apps.search` or `os://apps/catalog`.

Inputs:
    - `file_handle` (str, required): Opaque file handle (`min_length=1`).
    - `app_id` (str | None, optional, default `None`): Desktop application ID to launch; uses default MIME handler if omitted.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `accepted` (bool): Whether the desktop open request was accepted.
    - `handler` (str): Desktop application ID assigned to open the file.
    Possible errors: Standard validation errors only.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "file_handle": {
      "description": "Opaque handle ('fh_*') of the file to open in a desktop application, obtained from files.search, files.list_directory, or files.get_recent (min length 1).",
      "minLength": 1,
      "type": "string"
    },
    "app_id": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional desktop application ID (e.g. 'org.gnome.TextEditor', obtainable from apps.search or os://apps/catalog). Defaults to None (system default MIME handler)."
    }
  },
  "required": [
    "file_handle"
  ]
}
```
</details>

### 23. `files.create_directory`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False`

Create a new subdirectory inside an existing authorized parent directory.

Risk Tier: R2 (User-data impact; modifies filesystem structure—recommend user confirmation unless explicitly requested).
When to use: Call this to create a new folder before moving, copying, or creating files inside it. Obtain `parent_handle` via `files.list_directory` or `files.search`; `new_name` must be a single path segment without separators or traversal tokens.

Inputs:
    - `parent_handle` (str, required): Opaque parent directory handle (`min_length=1`).
    - `new_name` (str, required): Single-segment name for the new directory (`min_length=1`; no `/`, `\`, `.`, or `..`).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `directory_handle` (str): Opaque handle (`dh_*`) of the newly created directory.
    - `display_path` (str): Redacted display path of the created directory.
    Possible errors: INVALID_ARGUMENT (`new_name` contains path separators or is `.` / `..`), plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "parent_handle": {
      "description": "Opaque handle ('dh_*') of the existing parent directory, obtained from files.list_directory, files.search, or files.create_directory (min length 1).",
      "minLength": 1,
      "type": "string"
    },
    "new_name": {
      "description": "Single-segment name of the new subdirectory to create (min length 1; must not contain '/', '\\', '.', or '..').",
      "minLength": 1,
      "type": "string"
    }
  },
  "required": [
    "parent_handle",
    "new_name"
  ]
}
```
</details>

### 24. `files.create_text`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False`

Create a new text file with initial content inside an authorized parent directory.

Risk Tier: R2 (User-data impact; writes a new file to user storage—confirm with user unless explicitly requested).
When to use: Call this when creating a brand-new text file after obtaining `parent_handle` from `files.list_directory` or `files.search`. Do not use this to modify existing files; use `files.update_text` instead.

Inputs:
    - `parent_handle` (str, required): Opaque parent directory handle (`min_length=1`).
    - `filename` (str, required): Single-segment filename (`min_length=1`; no `/`, `\`, `.`, or `..`).
    - `content` (str, required): Text content to write.
    - `encoding` (str, optional, default `"utf-8"`): Valid Python character encoding name.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `file_handle` (str): Opaque handle (`fh_*`) of the created file.
    - `byte_count` (int): Number of encoded bytes written.
    - `hash` (str): Content digest in `sha256:<hex>` format.
    Possible errors: INVALID_ARGUMENT (`filename` is not a single path segment or `encoding` is unsupported), plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "parent_handle": {
      "description": "Opaque handle ('dh_*') of the parent directory, obtained from files.list_directory, files.search, or files.create_directory (min length 1).",
      "minLength": 1,
      "type": "string"
    },
    "filename": {
      "description": "Single-segment filename for the new text file (min length 1; must not contain '/', '\\', '.', or '..').",
      "minLength": 1,
      "type": "string"
    },
    "content": {
      "description": "Initial text content to encode and write into the new file.",
      "type": "string"
    },
    "encoding": {
      "default": "utf-8",
      "description": "Character encoding name used to encode content (e.g. 'utf-8', 'latin-1'). Defaults to 'utf-8'.",
      "type": "string"
    }
  },
  "required": [
    "parent_handle",
    "filename",
    "content"
  ]
}
```
</details>

### 25. `files.update_text`

**Annotations:** `readOnlyHint=False, destructiveHint=True, idempotentHint=False, openWorldHint=False`

Update an existing text file using optimistic version hash verification.

Risk Tier: R2 (User-data impact; mutates or overwrites existing file content—recommend user confirmation, especially for `replace` mode).
When to use: Always call `files.read_text` first to inspect the file and retrieve its `version_hash` to pass as `expected_version_hash`. Prefer `patch` or `append` over `replace` for targeted edits; creates a backup snapshot handle.

Inputs:
    - `file_handle` (str, required): Opaque file handle (`min_length=1`).
    - `content_or_patch` (str, required): Replacement content, appended text, or unified patch matching `mode`.
    - `expected_version_hash` (str, required): Current `sha256:...` version hash for concurrency verification (`min_length=1`).
    - `mode` (Literal["replace", "append", "patch"], required): How `content_or_patch` is applied.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `new_version_hash` (str): Updated content version hash (`sha256:...`).
    - `changed_bytes` (int): Byte length of `content_or_patch` applied.
    - `backup_handle` (str): Opaque handle (`fh_bak_*`) of the pre-update backup copy.
    Possible errors: Standard validation errors only.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "file_handle": {
      "description": "Opaque handle ('fh_*') of the existing text file to update, obtained from files.search, files.list_directory, or files.create_text (min length 1).",
      "minLength": 1,
      "type": "string"
    },
    "content_or_patch": {
      "description": "Full replacement text (mode='replace'), text to append (mode='append'), or unified diff patch (mode='patch').",
      "type": "string"
    },
    "expected_version_hash": {
      "description": "Expected current version hash ('sha256:...') obtained from files.read_text (or hash from files.create_text) for optimistic concurrency control (min length 1).",
      "minLength": 1,
      "type": "string"
    },
    "mode": {
      "description": "Update mode: 'replace' overwrites entire content, 'append' adds to the end, or 'patch' applies a unified patch.",
      "enum": [
        "replace",
        "append",
        "patch"
      ],
      "type": "string"
    }
  },
  "required": [
    "file_handle",
    "content_or_patch",
    "expected_version_hash",
    "mode"
  ]
}
```
</details>

### 26. `files.copy`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False`

Copy a file or directory to an authorized destination directory.

Risk Tier: R2 (User-data impact; duplicates data in user storage—non-destructive as existing targets are never overwritten).
When to use: Call this when duplicating a file or folder while preserving the original item. Obtain `source_handle` and `destination_parent_handle` from `files.search` or `files.list_directory`; use `files.move` instead if relocating.

Inputs:
    - `source_handle` (str, required): Opaque source file or directory handle (`min_length=1`).
    - `destination_parent_handle` (str, required): Opaque destination parent directory handle (`min_length=1`).
    - `new_name` (str | None, optional, default `None`): Single-segment target name (no `/`, `\`, `.`, or `..`).
    - `conflict_policy` (Literal["fail", "rename"], optional, default `"fail"`): Collision behavior (`"fail"` or `"rename"`).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `destination_handle` (str): Opaque handle of the newly created copy.
    - `copied_bytes` (int): Total bytes copied.
    - `verified` (bool): Whether post-copy integrity verification succeeded.
    Possible errors: INVALID_ARGUMENT (`new_name` is not a single path segment), plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "source_handle": {
      "description": "Opaque handle of the source file ('fh_*') or directory ('dh_*') to copy, obtained from files.search or files.list_directory (min length 1).",
      "minLength": 1,
      "type": "string"
    },
    "destination_parent_handle": {
      "description": "Opaque handle ('dh_*') of the destination parent directory, obtained from files.list_directory, files.search, or files.create_directory (min length 1).",
      "minLength": 1,
      "type": "string"
    },
    "new_name": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional single-segment name for the copied item at the destination (must not contain '/', '\\', '.', or '..'). Defaults to None (keep source name)."
    },
    "conflict_policy": {
      "default": "fail",
      "description": "Naming conflict policy at destination: 'fail' aborts on collision, 'rename' auto-renames the copy. Defaults to 'fail'.",
      "enum": [
        "fail",
        "rename"
      ],
      "type": "string"
    }
  },
  "required": [
    "source_handle",
    "destination_parent_handle"
  ]
}
```
</details>

### 27. `files.move`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False`

Move a file or directory to another authorized directory, optionally renaming it.

Risk Tier: R2 (User-data impact; relocates user files—recommend confirming organization plans before moving items).
When to use: Call this to relocate files or directories between folders after obtaining handles from `files.search` or `files.list_directory`. For renaming within the same directory without moving, prefer `files.rename`.

Inputs:
    - `source_handle` (str, required): Opaque source file or directory handle (`min_length=1`).
    - `destination_parent_handle` (str, required): Opaque destination directory handle (`min_length=1`).
    - `new_name` (str | None, optional, default `None`): Single-segment destination name (no `/`, `\`, `.`, or `..`).
    - `conflict_policy` (Literal["fail", "rename"], optional, default `"fail"`): Collision behavior (`"fail"` or `"rename"`).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `new_handle` (str): Updated opaque handle for the item at its new location.
    - `move_result` (str): Outcome status string (e.g., `"moved"`).
    Possible errors: INVALID_ARGUMENT (`new_name` is not a single path segment), plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "source_handle": {
      "description": "Opaque handle of the file ('fh_*') or directory ('dh_*') to move, obtained from files.search or files.list_directory (min length 1).",
      "minLength": 1,
      "type": "string"
    },
    "destination_parent_handle": {
      "description": "Opaque handle ('dh_*') of the destination parent directory, obtained from files.list_directory, files.search, or files.create_directory (min length 1).",
      "minLength": 1,
      "type": "string"
    },
    "new_name": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional single-segment name at the destination directory (must not contain '/', '\\', '.', or '..'). Defaults to None (keep current name)."
    },
    "conflict_policy": {
      "default": "fail",
      "description": "Naming conflict policy at destination: 'fail' aborts on collision, 'rename' auto-renames the moved item. Defaults to 'fail'.",
      "enum": [
        "fail",
        "rename"
      ],
      "type": "string"
    }
  },
  "required": [
    "source_handle",
    "destination_parent_handle"
  ]
}
```
</details>

### 28. `files.rename`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False`

Rename a file or directory within its current parent directory.

Risk Tier: R2 (User-data impact; alters item name in place—recommend user confirmation if part of bulk reorganization).
When to use: Call this when changing only the name of an item in its existing folder, using a `file_handle` from `files.search` or `files.list_directory`. Use `files.move` instead if changing parent directories.

Inputs:
    - `file_handle` (str, required): Opaque file or directory handle (`min_length=1`).
    - `new_name` (str, required): Single-segment replacement name (`min_length=1`; no `/`, `\`, `.`, or `..`).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `new_name` (str): Applied item name.
    - `updated_handle` (str): Updated opaque handle (`fh_*`) after renaming.
    - `path_label` (str): Redacted display path reflecting the new name.
    Possible errors: INVALID_ARGUMENT (`new_name` is not a single path segment), plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "file_handle": {
      "description": "Opaque handle of the file ('fh_*') or directory ('dh_*') to rename, obtained from files.search or files.list_directory (min length 1).",
      "minLength": 1,
      "type": "string"
    },
    "new_name": {
      "description": "New single-segment filename or directory name (min length 1; must not contain '/', '\\', '.', or '..').",
      "minLength": 1,
      "type": "string"
    }
  },
  "required": [
    "file_handle",
    "new_name"
  ]
}
```
</details>

### 29. `files.move_to_trash`

**Annotations:** `readOnlyHint=False, destructiveHint=True, idempotentHint=False, openWorldHint=False`

Move a file or directory to desktop trash instead of permanent deletion.

Risk Tier: R2 (Destructive user-data impact; explicit user confirmation required via `confirmation_token`, reversible via `files.restore_from_trash`).
When to use: Call this only after obtaining explicit user confirmation and a valid `confirmation_token` to delete a user file or directory safely to XDG Trash. Obtain `file_handle` from `files.search`, `files.list_directory`, or `files.get_info`.

Inputs:
    - `file_handle` (str, required): Opaque file or directory handle (`min_length=1`).
    - `confirmation_token` (str, required): Non-blank confirmation token approved by the user (`min_length=1`).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `trash_item_id` (str): Opaque trash item ID (`trash_*`) usable with `files.restore_from_trash`.
    - `original_location_label` (str): Redacted display path of the item's former location.
    - `restore_available` (bool): Whether the trashed item can be restored.
    Possible errors: INVALID_ARGUMENT (blank `confirmation_token`), plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "file_handle": {
      "description": "Opaque handle of the file ('fh_*') or directory ('dh_*') to move to trash, obtained from files.search or files.list_directory (min length 1).",
      "minLength": 1,
      "type": "string"
    },
    "confirmation_token": {
      "description": "Non-blank user-approved confirmation token authorizing moving the item to desktop trash (min length 1).",
      "minLength": 1,
      "type": "string"
    }
  },
  "required": [
    "file_handle",
    "confirmation_token"
  ]
}
```
</details>

### 30. `files.list_trash`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

List items currently stored in the user's desktop trash.

Risk Tier: R2 (User-data / privacy impact; exposes private deleted-file metadata).
When to use: Call this tool to inspect trashed files and obtain `trash_item_id` values before calling `files.restore_from_trash`.

Inputs:
    - `cursor` (str | None, optional, default `None`): Pagination cursor from a prior `files.list_trash` response.
    - `limit` (int, optional, default `25`): Maximum number of trash entries to return (`1 <= limit <= 100`).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `items` (list[dict]): Trashed entries, each containing `trash_item_id` (str), `display_name` (str), `former_path` (str), and `deleted_at` (str).
    - `next_cursor` (str | None): Opaque cursor for the next page, or `None` if complete.
    Possible errors: Standard validation errors only.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "cursor": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional opaque pagination cursor from a previous files.list_trash response's next_cursor field. Defaults to None."
    },
    "limit": {
      "default": 25,
      "description": "Maximum number of trash items to return per page (integer 1..100, default 25).",
      "maximum": 100,
      "minimum": 1,
      "type": "integer"
    }
  }
}
```
</details>

### 31. `files.restore_from_trash`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False`

Restore a trashed item to its original path or a specified destination directory.

Risk Tier: R2 (User-data impact; restores a file or folder back into active user directories without overwriting existing targets).
When to use: Call this after obtaining `trash_item_id` from `files.list_trash` (or `files.move_to_trash`), optionally providing `destination_parent_handle` from `files.list_directory` or `files.search` if the original folder no longer exists or a new target is desired.

Inputs:
    - `trash_item_id` (str, required): Opaque trash item ID (`min_length=1`).
    - `destination_parent_handle` (str | None, optional, default `None`): Target parent directory handle (`dh_*`), or `None` to restore to the former path.
    - `conflict_policy` (Literal["fail", "rename"], optional, default `"fail"`): Collision behavior (`"fail"` or `"rename"`).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `restored_handle` (str): Opaque handle (`fh_*`) of the restored item.
    - `restored_path` (str): Redacted display path where the item was restored.
    - `status` (str): Restoration outcome string (e.g., `"restored"`).
    Possible errors: Standard validation errors only.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "trash_item_id": {
      "description": "Opaque identifier ('trash_*') of the trashed item to restore, obtained from files.list_trash or files.move_to_trash (min length 1).",
      "minLength": 1,
      "type": "string"
    },
    "destination_parent_handle": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional destination directory handle ('dh_*', obtained from files.list_directory or files.search) if restoring to a different location than the original path. Defaults to None."
    },
    "conflict_policy": {
      "default": "fail",
      "description": "Naming conflict policy at the restore target: 'fail' aborts on collision, 'rename' auto-renames the restored item. Defaults to 'fail'.",
      "enum": [
        "fail",
        "rename"
      ],
      "type": "string"
    }
  },
  "required": [
    "trash_item_id"
  ]
}
```
</details>

### 32. `files.get_recent`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Return recently opened or modified user files along with their associated desktop application.

Risk Tier: R2 (User-data / privacy impact; opt-in recent desktop activity, scope-limited).
When to use: Call this when the user refers to a file they were just working on or recently opened/edited, then pass the returned `file_handle` to `files.get_info`, `files.read_text`, or `files.open`.

Inputs:
    - `kind` (Literal["opened", "modified", "all"], required): Filter by activity type.
    - `since` (str | None, optional, default `None`): Optional ISO-8601 timestamp lower bound.
    - `limit` (int, optional, default `10`): Maximum entries to return (`1 <= limit <= 50`).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `files` (list[dict]): Recent file entries, each containing `file_handle` (str), `app_association` (str), and `timestamp` (str).
    Possible errors: Standard validation errors only.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "kind": {
      "description": "Activity filter for recent files: 'opened', 'modified', or 'all'.",
      "enum": [
        "opened",
        "modified",
        "all"
      ],
      "type": "string"
    },
    "since": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional ISO-8601 timestamp lower bound to filter recent activity (e.g. '2026-11-28T00:00:00Z'). Defaults to None."
    },
    "limit": {
      "default": 10,
      "description": "Maximum number of recent file entries to return (integer 1..50, default 10).",
      "maximum": 50,
      "minimum": 1,
      "type": "integer"
    }
  },
  "required": [
    "kind"
  ]
}
```
</details>

### 33. `processes.list`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

List running processes filtered by owner scope, optional name substring, and sort order.

Risk Tier: R0/R2 (R0 for current_user, R2 for system_summary; hides full command-line arguments and environment).
When to use: Call this tool to discover running processes, check top CPU or memory consumers, or obtain `process_ref` handles needed by `processes.get_details`, `processes.get_resource_usage`, and `processes.terminate`.

Inputs:
    - `owner_scope` (Literal["current_user", "system_summary"], required): Process visibility scope (`'current_user'` or `'system_summary'`).
    - `name_filter` (Optional[str], optional, default None): Case-insensitive substring filter applied to process names.
    - `sort_by` (str, optional, default "cpu"): Sort order; must be `'cpu'`, `'memory'`, or `'name'`.
    - `cursor` (Optional[str], optional, default None): Opaque `'offset:<int>'` pagination token from a prior `processes.list` call.
    - `limit` (int, optional, default 25): Page size between 1 and 100 inclusive.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `processes` (list[dict]): Page of process summaries, each containing `process_ref` (str), `name` (str), `cpu_percent` (float), `memory_bytes` (int), and `app_association` (str | None).
    - `next_cursor` (str | None): Opaque cursor for fetching the next page, or `None` if no further results exist.
    Possible errors: INVALID_ARGUMENT, INVALID_CURSOR, plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "owner_scope": {
      "description": "Scope of processes to inspect: 'current_user' for processes in the active user session, or 'system_summary' for summarized system-level services.",
      "enum": [
        "current_user",
        "system_summary"
      ],
      "type": "string"
    },
    "name_filter": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional case-insensitive substring matched against process names (e.g., 'fire' matches 'firefox'). Defaults to None (no filtering)."
    },
    "sort_by": {
      "default": "cpu",
      "description": "Sort key for returned processes. Valid values: 'cpu' (descending), 'memory' (descending), or 'name' (ascending). Defaults to 'cpu'.",
      "type": "string"
    },
    "cursor": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Opaque pagination cursor (format 'offset:<int>') obtained from the `next_cursor` field of a previous `processes.list` response. Defaults to None."
    },
    "limit": {
      "default": 25,
      "description": "Maximum number of processes to return per page (integer 1-100, default 25).",
      "maximum": 100,
      "minimum": 1,
      "type": "integer"
    }
  },
  "required": [
    "owner_scope"
  ]
}
```
</details>

### 34. `processes.get_details`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Retrieve detailed metadata and current resource metrics for a specific process.

Risk Tier: R2 (User-data / privacy impact; omits full argv and environment variables by default).
When to use: Call this tool after obtaining a `process_ref` from `processes.list` when you need the process start time, executable label, or parent application association.

Inputs:
    - `process_ref` (str, required): Opaque process handle returned by `processes.list`.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `name` (str): Process executable name.
    - `owner_scope` (str): Scope owning the process (`'current_user'` or `'system_summary'`).
    - `start_time` (str): ISO-8601 UTC timestamp when the process started.
    - `cpu_percent` (float): Current CPU utilization percentage.
    - `memory_bytes` (int): Current memory usage in bytes.
    - `executable_label` (str): Human-readable label describing the executable or daemon.
    - `parent_app` (str | None): Reverse-DNS application ID if tied to a desktop app, otherwise `None`.
    Possible errors: NOT_FOUND, plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "process_ref": {
      "description": "Opaque process reference handle (e.g., 'proc_4120') obtained from `processes.list`.",
      "type": "string"
    }
  },
  "required": [
    "process_ref"
  ]
}
```
</details>

### 35. `processes.get_resource_usage`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Sample CPU utilization, resident memory, and disk I/O throughput for a running process.

Risk Tier: R0 (read-only, low sensitivity; performs non-mutating telemetry sampling without user confirmation).
When to use: Call this tool after identifying a `process_ref` via `processes.list` when diagnosing high CPU load, memory pressure, or disk I/O bottlenecks.

Inputs:
    - `process_ref` (str, required): Opaque process handle returned by `processes.list`.
    - `sample_window_seconds` (int, optional, default 2): Duration in seconds to sample metrics (1 to 5 inclusive).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `cpu_percent` (float): Sampled CPU utilization percentage over the sampling window.
    - `rss_bytes` (int): Resident Set Size (RSS) memory footprint in bytes.
    - `read_rate_bytes` (int): Disk read throughput in bytes per second.
    - `write_rate_bytes` (int): Disk write throughput in bytes per second.
    - `sample_time` (str): ISO-8601 UTC timestamp when the measurement was taken.
    Possible errors: NOT_FOUND, plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "process_ref": {
      "description": "Opaque process reference handle (e.g., 'proc_4120') obtained from `processes.list`.",
      "type": "string"
    },
    "sample_window_seconds": {
      "default": 2,
      "description": "Sampling window duration in seconds (integer 1-5, default 2).",
      "maximum": 5,
      "minimum": 1,
      "type": "integer"
    }
  },
  "required": [
    "process_ref"
  ]
}
```
</details>

### 36. `processes.terminate`

**Annotations:** `readOnlyHint=False, destructiveHint=True, idempotentHint=False, openWorldHint=False`

Request graceful termination of a current-user process after explicit user confirmation.

Risk Tier: R2 (user-data impact; terminating a running process may discard unsaved work and requires a non-empty `confirmation_token` from the user).
When to use: Call this tool only after obtaining a `process_ref` from `processes.list` and receiving explicit user confirmation to stop that process; do not call on `system_summary` processes, which are rejected with `PERMISSION_DENIED`.

Inputs:
    - `process_ref` (str, required): Opaque process handle from `processes.list` in the `'current_user'` scope.
    - `confirmation_token` (str, required): Non-blank token confirming user authorization.
    - `signal_profile` (Literal["graceful_only"], optional, default "graceful_only"): Signal policy; only `'graceful_only'` is permitted.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `requested` (bool): Whether the graceful termination request was issued.
    - `exited` (bool): Whether the process exited after the graceful termination signal.
    Possible errors: CONFIRMATION_REQUIRED, NOT_FOUND, PERMISSION_DENIED, plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "process_ref": {
      "description": "Opaque process reference handle (e.g., 'proc_4120') obtained from `processes.list`; must belong to the 'current_user' scope.",
      "type": "string"
    },
    "confirmation_token": {
      "description": "Non-empty confirmation token authorizing process termination after explicit user approval.",
      "type": "string"
    },
    "signal_profile": {
      "const": "graceful_only",
      "default": "graceful_only",
      "description": "Termination signal profile. Only 'graceful_only' (SIGTERM-style graceful shutdown) is supported; defaults to 'graceful_only'.",
      "type": "string"
    }
  },
  "required": [
    "process_ref",
    "confirmation_token"
  ]
}
```
</details>

### 37. `services.list_user`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

List systemd user-session service units with optional state filtering and pagination.

Risk Tier: R0 (read-only, low sensitivity; inspects user service inventory without mutating state or requiring confirmation).
When to use: Call this tool to discover user systemd services, find failed or inactive units, and retrieve `unit_id` identifiers and `controllable` flags before calling `services.get_status`, `services.get_logs`, or `services.control_user`.

Inputs:
    - `state_filter` (Optional[str], optional, default None): Case-insensitive `active_state` filter such as `'active'`, `'inactive'`, or `'failed'`.
    - `cursor` (Optional[str], optional, default None): Opaque `'offset:<int>'` pagination cursor from a previous `services.list_user` response.
    - `limit` (int, optional, default 25): Maximum units to return per page (1 to 100 inclusive).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `services` (list[dict]): Page of user service summaries, each containing `unit_id` (str), `description` (str), `active_state` (str), and `controllable` (bool).
    - `next_cursor` (str | None): Opaque cursor for fetching the next page, or `None` when at the end.
    Possible errors: INVALID_CURSOR, plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "state_filter": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional case-insensitive filter on unit active_state (e.g., 'active', 'inactive', 'failed'). Defaults to None (all user units)."
    },
    "cursor": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Opaque pagination cursor (format 'offset:<int>') obtained from the `next_cursor` field of a previous `services.list_user` call. Defaults to None."
    },
    "limit": {
      "default": 25,
      "description": "Maximum number of user services to return per page (integer 1-100, default 25).",
      "maximum": 100,
      "minimum": 1,
      "type": "integer"
    }
  }
}
```
</details>

### 38. `services.get_status`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Inspect detailed lifecycle status and summary metrics for a systemd user service unit.

Risk Tier: R0 (read-only, low sensitivity; no state mutation or user confirmation required).
When to use: Call this tool after discovering a `unit_id` via `services.list_user` to check why a service failed, when it started, or its detailed sub-state before attempting recovery.

Inputs:
    - `unit_id` (str, required): Exact systemd user unit identifier from `services.list_user`.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `active_state` (str): High-level unit state (e.g., `'active'`, `'inactive'`, `'failed'`).
    - `sub_state` (str): Unit-specific sub-state (e.g., `'running'`, `'dead'`, `'failed'`).
    - `last_result` (str): Outcome of the last unit execution (e.g., `'success'`, `'exit-code'`).
    - `start_time` (str | None): ISO-8601 UTC start timestamp, or `None` if never started/inactive.
    - `status_summary` (str): Human-readable systemd status summary line.
    Possible errors: NOT_FOUND, plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "unit_id": {
      "description": "Exact systemd user unit identifier (e.g., 'pipewire.service') obtained from `services.list_user`.",
      "type": "string"
    }
  },
  "required": [
    "unit_id"
  ]
}
```
</details>

### 39. `services.control_user`

**Annotations:** `readOnlyHint=False, destructiveHint=True, idempotentHint=False, openWorldHint=False`

Start, stop, or restart a controllable systemd user service unit.

Risk Tier: R2 (disruptive to user-session background services and active workflows; confirm `'stop'` and `'restart'` actions with the user before proceeding).
When to use: Call this tool to start an inactive service or stop/restart a controllable user service whose `unit_id` and `controllable=True` status were verified via `services.list_user`; session-managed units with `controllable=False` are rejected with `PERMISSION_DENIED`.

Inputs:
    - `unit_id` (str, required): Exact systemd user unit identifier from `services.list_user`.
    - `action` (Literal["start", "stop", "restart"], required): Unit lifecycle operation to perform.
    - `confirmation_token` (Optional[str], optional, default None): Optional user confirmation token for `'stop'` or `'restart'`; if supplied, cannot be blank whitespace.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `job_id` (str): Server-assigned systemd job identifier for the queued control action.
    - `accepted` (bool): Whether the control request was accepted by the user service manager.
    - `final_status` (str): Resulting unit state (`'inactive'` for `'stop'`, `'active'` for `'start'` or `'restart'`).
    Possible errors: NOT_FOUND, PERMISSION_DENIED, INVALID_ARGUMENT, plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "unit_id": {
      "description": "Exact systemd user unit identifier (e.g., 'syncthing.service') obtained from `services.list_user`; unit must have `controllable=True`.",
      "type": "string"
    },
    "action": {
      "description": "Lifecycle action to execute on the unit: 'start', 'stop', or 'restart'.",
      "enum": [
        "start",
        "stop",
        "restart"
      ],
      "type": "string"
    },
    "confirmation_token": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional confirmation token for disruptive unit actions ('stop' or 'restart'). Must be non-blank if provided; defaults to None."
    }
  },
  "required": [
    "unit_id",
    "action"
  ]
}
```
</details>

### 40. `services.get_logs`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Retrieve redacted journal log entries for a systemd user service unit.

Risk Tier: R2 (User-data / privacy impact; redacts tokens, environment values, and personal data).
When to use: Call this tool after obtaining a `unit_id` from `services.list_user` to diagnose unit errors, timeouts, or startup behavior without exposing raw credentials or private host details.

Inputs:
    - `unit_id` (str, required): Exact systemd user unit identifier from `services.list_user`.
    - `since` (Optional[str], optional, default None): Optional ISO-8601 timestamp or relative window (e.g., `'1h'`) to filter log entries.
    - `limit` (int, optional, default 50): Maximum log entries to return (1 to 100 inclusive).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `lines` (list[dict]): Ordered redacted log entries, each containing `timestamp` (str) and `message_redacted` (str).
    - `truncated` (bool): `True` if matching log entries exceeded `limit` and were truncated, otherwise `False`.
    Possible errors: NOT_FOUND, plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "unit_id": {
      "description": "Exact systemd user unit identifier (e.g., 'backup-sync.service') obtained from `services.list_user`.",
      "type": "string"
    },
    "since": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional lower bound for log entries: either an ISO-8601 UTC timestamp (e.g., '2026-11-28T06:00:00Z') or a short relative duration (e.g., '1h'). Defaults to None."
    },
    "limit": {
      "default": 50,
      "description": "Maximum number of redacted log lines to return (integer 1-100, default 50).",
      "maximum": 100,
      "minimum": 1,
      "type": "integer"
    }
  },
  "required": [
    "unit_id"
  ]
}
```
</details>

### 41. `display.get_configuration`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Return the current connected display outputs, modes, scaling, and brightness configuration.

Risk Tier: R0 (Read-only, low sensitivity; no confirmation required).
When to use: Call this before adjusting brightness or display layout to discover valid `display_id` values, supported resolutions, refresh rates, and primary monitor status.

Inputs:
    None (takes no arguments).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `displays` (list[dict]): List of connected display records, each with `display_id` (str), `name` (str), `resolution` (str), `scale` (float), `refresh_rate` (float), `rotation` (str), `primary` (bool), and `brightness_percent` (int).
    Possible errors: Standard validation errors only.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {}
}
```
</details>

### 42. `display.set_brightness`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Set the backlight brightness percentage for a specific connected display output.

Risk Tier: R1 (Reversible user setting scoped to the current session; confirmation optional).
When to use: Call this when the user asks to dim or brighten a monitor after obtaining `display_id` from `display.get_configuration`. Do not use this for warm color temperature / Night Light settings or display scaling.

Inputs:
    - `display_id` (str, required): Non-empty display output identifier from `display.get_configuration` (e.g. `'eDP-1'`).
    - `brightness_percent` (int, required): Target brightness percentage in range `0` to `100` inclusive.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `display_id` (str): Identifier of the display whose brightness was set.
    - `applied_brightness` (int): Resulting brightness percentage applied (`0`-`100`).
    - `clamped` (bool): Whether the requested value was clamped to hardware limits.
    Possible errors: INVALID_ARGUMENT (when `display_id` is empty or whitespace-only, or `brightness_percent` is outside `0`-`100`).

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "display_id": {
      "description": "Target display output identifier (e.g. 'eDP-1', 'DP-1'), obtained from display.get_configuration. Must be non-empty.",
      "type": "string"
    },
    "brightness_percent": {
      "description": "Target backlight brightness percentage as an integer from 0 to 100 inclusive.",
      "maximum": 100,
      "minimum": 0,
      "type": "integer"
    }
  },
  "required": [
    "display_id",
    "brightness_percent"
  ]
}
```
</details>

### 43. `display.set_output_configuration`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Apply a multi-display output layout, mode, and primary monitor configuration with automatic rollback support.

Risk Tier: R2 (User-session layout change with preview/confirmation and automatic rollback safeguard).
When to use: Call this to rearrange monitors, change primary display, or set a display mode after reading current `display_id` entries via `display.get_configuration`. Use `display.set_brightness` instead for backlight changes only.

Inputs:
    - `layout` (list, required): Non-empty list of display layout entry objects referencing valid `display_id` values.
    - `primary_display_id` (str, required): Non-empty `display_id` to mark as the primary monitor.
    - `mode_id` (Optional[str], optional, default=None): Display mode string such as `'2560x1600@120Hz'`.
    - `rollback_timeout_seconds` (Optional[int], optional, default=15): Confirmation window in seconds (`1` to `300` inclusive) before automatic revert.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `applied` (bool): Whether the new output configuration was applied.
    - `primary_display_id` (str): Identifier of the configured primary display.
    - `mode_id` (str): Active display mode identifier applied.
    - `rollback_timeout_seconds` (int): Effective confirmation timeout in seconds.
    - `rollback_result` (str): Result of the rollback confirmation step (e.g. `'confirmed'`).
    Possible errors: INVALID_ARGUMENT (when `layout` is empty, `primary_display_id` is empty or whitespace-only, or `rollback_timeout_seconds` is outside `1`-`300`).

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "layout": {
      "description": "Non-empty list of display output layout dictionaries (e.g. [{'display_id': 'eDP-1', 'x': 0, 'y': 0}]), using display_id values from display.get_configuration.",
      "items": {},
      "type": "array"
    },
    "primary_display_id": {
      "description": "Display output identifier (e.g. 'eDP-1') from display.get_configuration to designate as the primary monitor. Must be non-empty.",
      "type": "string"
    },
    "mode_id": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional display mode identifier formatted as '<width>x<height>@<rate>Hz' (e.g. '2560x1600@120Hz'). Defaults to None (uses default '2560x1600@120Hz')."
    },
    "rollback_timeout_seconds": {
      "anyOf": [
        {
          "maximum": 300,
          "minimum": 1,
          "type": "integer"
        },
        {
          "type": "null"
        }
      ],
      "default": 15,
      "description": "Seconds to wait for user confirmation before automatically reverting the display configuration, from 1 to 300 inclusive. Defaults to 15."
    }
  },
  "required": [
    "layout",
    "primary_display_id"
  ]
}
```
</details>

### 44. `audio.list_devices`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

List available audio input and output devices along with default selection status.

Risk Tier: R0 (read-only, low sensitivity; no audio state is modified and no user confirmation is required).
When to use: Call this tool to inspect available speakers, headphones, or microphones and obtain `device_id` strings before calling `audio.set_volume`, `audio.set_mute`, or `audio.set_default_device`.

Inputs:
    - `direction` (Literal["output", "input", "both"], required): Audio endpoint direction filter (`'output'`, `'input'`, or `'both'`).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `devices` (list[dict]): Matching audio devices, each containing `device_id` (str), `name` (str), `direction` (`'output'` | `'input'`), `active_profile` (str), and `is_default` (bool).
    Possible errors: Standard validation errors only.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "direction": {
      "description": "Filter audio endpoints by direction: 'output' (speakers/headphones), 'input' (microphones), or 'both' (all devices).",
      "enum": [
        "output",
        "input",
        "both"
      ],
      "type": "string"
    }
  },
  "required": [
    "direction"
  ]
}
```
</details>

### 45. `audio.get_status`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Retrieve current volume percentage, mute state, and active device ID for default audio endpoint(s).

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

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "direction": {
      "default": "output",
      "description": "Audio direction to inspect: 'output', 'input', or 'both'. Defaults to 'output'.",
      "enum": [
        "output",
        "input",
        "both"
      ],
      "type": "string"
    }
  }
}
```
</details>

### 46. `audio.set_volume`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Set the volume percentage for an audio output or input device.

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

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "volume_percent": {
      "description": "Target volume percentage from 0 (silent) to 100 (maximum).",
      "maximum": 100,
      "minimum": 0,
      "type": "integer"
    },
    "device_id": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional audio device identifier obtained from `audio.list_devices`; must be non-blank if provided. Defaults to None (uses the default device for `direction`)."
    },
    "direction": {
      "default": "output",
      "description": "Audio direction ('output' or 'input') used to pick the default device when `device_id` is omitted. Defaults to 'output'.",
      "enum": [
        "output",
        "input"
      ],
      "type": "string"
    }
  },
  "required": [
    "volume_percent"
  ]
}
```
</details>

### 47. `audio.set_mute`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Mute or unmute the default output device or a specified audio device.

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

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "muted": {
      "description": "Target mute state: True to mute audio, False to unmute.",
      "type": "boolean"
    },
    "device_id": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional audio device identifier obtained from `audio.list_devices`; must be non-blank if provided. Defaults to None (uses the default output device)."
    }
  },
  "required": [
    "muted"
  ]
}
```
</details>

### 48. `audio.set_default_device`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Set the system default audio device for output playback or input capture.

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

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "device_id": {
      "description": "Non-empty audio device identifier obtained from `audio.list_devices` to promote as the system default.",
      "type": "string"
    },
    "direction": {
      "description": "Audio direction ('output' or 'input') for which the device becomes the default.",
      "enum": [
        "output",
        "input"
      ],
      "type": "string"
    }
  },
  "required": [
    "device_id",
    "direction"
  ]
}
```
</details>

### 49. `media.get_current_session`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Return metadata, playback state, and supported controls for the active media session.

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

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {}
}
```
</details>

### 50. `media.control`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False`

Send a playback control command to an active MPRIS media session.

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

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "session_id": {
      "description": "MPRIS media session identifier (e.g. 'org.mpris.MediaPlayer2.spotify'), obtained from media.get_current_session. Must be non-empty.",
      "type": "string"
    },
    "action": {
      "description": "Playback control action to send to the session. Must be one of: 'play', 'pause', 'play_pause', 'next', 'previous', or 'stop'.",
      "enum": [
        "play",
        "pause",
        "play_pause",
        "next",
        "previous",
        "stop"
      ],
      "type": "string"
    }
  },
  "required": [
    "session_id",
    "action"
  ]
}
```
</details>

### 51. `accessibility.get_settings`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Read current desktop accessibility settings and allowed options, optionally filtered by category.

Risk Tier: R0 (Read-only, low sensitivity; no confirmation required).
When to use: Call this before modifying an accessibility preference to discover valid `setting_id` values, current values, and allowed `options` for `accessibility.set_setting`.

Inputs:
    - `categories` (Optional[list[str]], optional, default=None): Category names to filter by (e.g. `['seeing', 'typing']`); empty or omitted returns all categories.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `settings` (list[dict]): List of accessibility setting entries, each with `setting_id` (str), `category` (str), `value` (str), and `options` (list[str]).
    Possible errors: Standard validation errors only.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "categories": {
      "anyOf": [
        {
          "items": {
            "type": "string"
          },
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional list of accessibility categories to filter by (case-insensitive; known categories: 'seeing', 'hearing', 'typing', 'pointing'). Defaults to None (returns all accessibility settings)."
    }
  }
}
```
</details>

### 52. `accessibility.set_setting`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Update a desktop accessibility setting to a validated string-encoded value.

Risk Tier: R1 (Reversible user accessibility preference scoped to the current session; confirmation optional).
When to use: Call this when the user asks to toggle or adjust an accessibility feature after inspecting valid `setting_id` and `options` via `accessibility.get_settings`. For monitor resolution or brightness, use `display` tools instead.

Inputs:
    - `setting_id` (str, required): Non-empty accessibility setting identifier from `accessibility.get_settings`.
    - `typed_value` (str, required): Non-empty string-encoded value allowed by the setting's `options` list.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `setting_id` (str): Identifier of the accessibility setting that was updated.
    - `new_value` (str): Applied string-encoded value.
    - `restart_required` (bool): Whether a desktop session restart is required for the change to take effect.
    Possible errors: INVALID_ARGUMENT (when `setting_id` or `typed_value` is empty/whitespace-only, or `typed_value` is not in the setting's allowed `options`).

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "setting_id": {
      "description": "Identifier of the accessibility setting to update (e.g. 'high_contrast', 'text_scaling_factor', 'cursor_size'), obtained from accessibility.get_settings. Must be non-empty.",
      "type": "string"
    },
    "typed_value": {
      "description": "String-encoded target value for the setting (e.g. 'true', '1.25', '32'), matching one of the allowed options from accessibility.get_settings. Must be non-empty.",
      "type": "string"
    }
  },
  "required": [
    "setting_id",
    "typed_value"
  ]
}
```
</details>

### 53. `network.get_status`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Return a summary of the current network connectivity, active interface, and VPN status.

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

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {}
}
```
</details>

### 54. `network.list_interfaces`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

List local network interfaces along with their link state, speed, and IP summary.

Risk Tier: R0 (Read-only / low sensitivity; no confirmation required; exposes sanitized interface metadata only).
When to use: Call this tool to discover valid `device_id` interface identifiers (such as `'wlp0s20f3'` or `'enp4s0'`) before calling `network.scan_wifi`, `network.set_wifi_enabled`, or `network.disconnect`. Set `include_virtual=True` when inspecting WireGuard, Docker bridges, or loopback interfaces.

Inputs:
    - `include_virtual` (`bool`, optional, default `False`): Include virtual, loopback, bridge, and tunnel interfaces in addition to physical interfaces.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `interfaces` (`list[dict]`): List of interface records, each with `id` (`str`), `type` (`str`), `state` (`str`, e.g. `'up'` or `'down'`), `link_speed` (`str | None`), and `ip_summary` (`str | None`, CIDR address when assigned).
    Possible errors: Standard validation errors only.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "include_virtual": {
      "default": false,
      "description": "Whether to include virtual, loopback, bridge, and tunnel interfaces (e.g. 'wg0', 'docker0', 'lo') alongside physical NICs. Defaults to False.",
      "type": "boolean"
    }
  }
}
```
</details>

### 55. `network.scan_wifi`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True`

Scan for nearby Wi-Fi networks and return their SSIDs, signal strengths, and security modes.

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

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "device_id": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional wireless interface identifier (e.g. 'wlp0s20f3'), obtained from `network.list_interfaces`. Must be non-empty if provided; defaults to None (auto-select)."
    },
    "duration_seconds": {
      "default": 5,
      "description": "Scan window duration in seconds. Valid range: 1 to 10 inclusive. Defaults to 5.",
      "maximum": 10,
      "minimum": 1,
      "type": "integer"
    },
    "limit": {
      "default": 25,
      "description": "Maximum number of discovered Wi-Fi networks to return (must be >= 1). Defaults to 25.",
      "minimum": 1,
      "type": "integer"
    }
  }
}
```
</details>

### 56. `network.set_wifi_enabled`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Enable or disable the host Wi-Fi radio.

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

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "enabled": {
      "description": "Required boolean radio state: True to enable the Wi-Fi radio, False to disable it.",
      "type": "boolean"
    },
    "device_id": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional wireless interface identifier (e.g. 'wlp0s20f3'), obtained from `network.list_interfaces`. Must be non-empty if provided; defaults to None (default Wi-Fi radio)."
    }
  },
  "required": [
    "enabled"
  ]
}
```
</details>

### 57. `network.connect_wifi`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=True`

Connect to a Wi-Fi network without accepting or exposing credentials.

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

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "ssid_or_ap_id": {
      "description": "Required target Wi-Fi SSID or access point identifier (e.g. 'Aakaar-Office-5G'), obtained from `network.scan_wifi`. Must be non-empty.",
      "type": "string"
    },
    "saved_profile_id": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional saved NetworkManager profile ID to reuse instead of deriving a profile name. Must be non-empty if provided; defaults to None."
    },
    "security_mode": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional security mode hint (e.g. 'wpa3', 'wpa2', 'open'). Never pass raw Wi-Fi passwords or PSKs. Defaults to None."
    }
  },
  "required": [
    "ssid_or_ap_id"
  ]
}
```
</details>

### 58. `network.disconnect`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Disconnect an active network connection and report remaining active connections.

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

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "connection_id": {
      "description": "Required active connection identifier to disconnect (e.g. 'conn-eth-enp4s0' or 'nm-wifi-aakaar-office-5g'), obtained from active connection or interface status. Must be non-empty.",
      "type": "string"
    },
    "device_id": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional network interface identifier (e.g. 'wlp0s20f3', 'enp4s0') obtained from `network.list_interfaces`. Must be non-empty if provided; defaults to None."
    }
  },
  "required": [
    "connection_id"
  ]
}
```
</details>

### 59. `network.get_vpn_status`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

List all configured VPN profiles and indicate which profiles are currently active.

Risk Tier: R2 (User-data / privacy impact; profile metadata may be sensitive, never exposes keys or tokens).
When to use: Call this tool before `network.connect_vpn` or `network.disconnect_vpn` to discover valid `vpn_profile_id` values and verify active tunnel state.

Inputs:
    None (takes no arguments).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `profiles` (`list[dict]`): Configured VPN profiles, each with `vpn_profile_id` (`str`), `display_name` (`str`), `active` (`bool`), and `provider_type` (`str`, e.g. `'wireguard'`, `'openvpn'`, `'tailscale'`).
    Possible errors: Standard validation errors only.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {}
}
```
</details>

### 60. `network.connect_vpn`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=True`

Activate a configured VPN profile to establish an encrypted tunnel.

Risk Tier: R2 (Alters network routing, DNS, and external tunnel connectivity; confirmation recommended; never accepts or exposes VPN keys).
When to use: Call this tool when the user asks to connect to a configured VPN. Always call `network.get_vpn_status` first to obtain a valid `vpn_profile_id`.

Inputs:
    - `vpn_profile_id` (`str`, required): Opaque identifier of the configured VPN profile to activate; must be non-empty.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `activation_state` (`str`): Resulting VPN activation state (`'activated'`).
    - `failure_detail` (`str | None`): Safe failure detail if activation failed, or `None` on success.
    Possible errors: `INVALID_ARGUMENT` (when `vpn_profile_id` is empty/whitespace) and standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "vpn_profile_id": {
      "description": "Required identifier of the configured VPN profile to activate (e.g. 'vpn-prof-corp-wg0'), obtained from `network.get_vpn_status` or `network.get_status`. Must be non-empty.",
      "type": "string"
    }
  },
  "required": [
    "vpn_profile_id"
  ]
}
```
</details>

### 61. `network.disconnect_vpn`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Disconnect an active VPN tunnel.

Risk Tier: R2 (Modifies active routing and removes tunnel encryption/access to private networks; confirmation recommended).
When to use: Call this tool when the user wants to disconnect an active VPN session. Inspect `network.get_vpn_status` or `network.get_status` first to verify which VPN connection is active.

Inputs:
    - `vpn_connection_id` (`str`, required): Identifier of the active VPN connection to tear down; must be non-empty.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `disconnected` (`bool`): Whether the active VPN tunnel was disconnected.
    Possible errors: `INVALID_ARGUMENT` (when `vpn_connection_id` is empty/whitespace) and standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "vpn_connection_id": {
      "description": "Required identifier of the active VPN connection or profile to tear down (e.g. 'vpn-prof-corp-wg0'), obtained from `network.get_vpn_status` or `network.get_status`. Must be non-empty.",
      "type": "string"
    }
  },
  "required": [
    "vpn_connection_id"
  ]
}
```
</details>

### 62. `network.test_connectivity`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True`

Run non-destructive network diagnostic checks and report per-check pass status and latency.

Risk Tier: R0 (Read-only / non-destructive diagnostics; no confirmation required; makes outbound probe checks only).
When to use: Call this tool when troubleshooting internet, DNS, gateway, or captive-portal issues after inspecting `network.get_status` and `network.list_interfaces`. Do not use it to alter network configuration.

Inputs:
    - `tests` (`list[str] | None`, optional, default `None`): Subset of diagnostic checks to run (e.g. `'gateway_ping'`, `'dns_resolution'`, `'https_reachability'`, `'captive_portal'`); runs all four standard checks when `None` or empty.
    - `timeout_seconds` (`int`, optional, default `10`): Maximum duration in seconds per check (`1 <= timeout_seconds <= 30`).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `results` (`list[dict]`): Diagnostic outcomes, each with `test` (`str`), `passed` (`bool`), `latency_ms` (`float`), and `fault_category` (`str | None`).
    Possible errors: Standard validation errors only.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "tests": {
      "anyOf": [
        {
          "items": {
            "type": "string"
          },
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional list of diagnostic check names to run (standard checks: 'gateway_ping', 'dns_resolution', 'https_reachability', 'captive_portal'). When None or empty, runs all four standard checks."
    },
    "timeout_seconds": {
      "default": 10,
      "description": "Per-check timeout in seconds. Valid range: 1 to 30 inclusive. Defaults to 10.",
      "maximum": 30,
      "minimum": 1,
      "type": "integer"
    }
  }
}
```
</details>

### 63. `bluetooth.get_status`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Return power state and connected device counts for local Bluetooth adapters.

Risk Tier: R0 (Read-only / low sensitivity; no confirmation required).
When to use: Call this tool to verify whether Bluetooth hardware is powered on and to obtain local `adapter_id` values (such as `'hci0'`) before scanning or pairing devices.

Inputs:
    None (takes no arguments).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `adapters` (`list[dict]`): Local Bluetooth adapter records, each with `adapter_id` (`str`), `powered` (`bool`), and `connected_device_count` (`int`).
    Possible errors: Standard validation errors only.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {}
}
```
</details>

### 64. `bluetooth.list_devices`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

List Bluetooth devices known to the host along with their class and connection state.

Risk Tier: R2 (User-data / privacy impact; device names are untrusted input, never exposes link keys or secrets).
When to use: Call this tool to obtain opaque `device_id` values (e.g. `'bt-7C:96:D2:44:10:8E'`) for paired or cached peripherals before calling `bluetooth.connect_device`, `bluetooth.disconnect_device`, or `bluetooth.remove_pairing`. Use `bluetooth.scan_devices` to discover new nearby devices not yet in the host cache.

Inputs:
    - `paired_only` (`bool`, optional, default `True`): Return only paired devices when `True`, or include known unpaired devices when `False`.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `devices` (`list[dict]`): Known Bluetooth devices, each with `device_id` (`str`), `display_name` (`str`), `device_class` (`str`), and `connected` (`bool`).
    Possible errors: Standard validation errors only.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "paired_only": {
      "default": true,
      "description": "When True, return only paired Bluetooth devices; when False, include known unpaired devices in the cache. Defaults to True.",
      "type": "boolean"
    }
  }
}
```
</details>

### 65. `bluetooth.scan_devices`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Scan for nearby discoverable Bluetooth devices and return signal and class metadata.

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

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "adapter_id": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional local Bluetooth adapter ID (e.g. 'hci0'), obtained from `bluetooth.get_status`. Must be non-empty if provided; defaults to None (default adapter)."
    },
    "duration_seconds": {
      "default": 10,
      "description": "Discovery scan duration in seconds. Valid range: 1 to 15 inclusive. Defaults to 10.",
      "maximum": 15,
      "minimum": 1,
      "type": "integer"
    },
    "device_types": {
      "anyOf": [
        {
          "items": {
            "type": "string"
          },
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional case-insensitive substring filters matched against `device_class` (e.g. ['audio', 'input']). Defaults to None (return all discovered devices)."
    }
  }
}
```
</details>

### 66. `bluetooth.pair_device`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Pair a discovered Bluetooth device without exposing PINs or pairing secrets.

Risk Tier: R2 (Modifies persistent peripheral bonding and hardware trust state; confirmation recommended; never exposes PINs or link keys).
When to use: Call this tool to establish a pairing with a nearby device whose `device_id` was obtained from `bluetooth.scan_devices` or `bluetooth.list_devices(paired_only=False)`. After pairing, call `bluetooth.connect_device` if an active profile connection is also needed.

Inputs:
    - `device_id` (`str`, required): Opaque Bluetooth device identifier to pair; must be non-empty.
    - `adapter_id` (`str | None`, optional, default `None`): Local Bluetooth adapter ID to use; must not be whitespace-only if provided.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `pairing_state` (`str`): Resulting pairing state (`'paired'`).
    Possible errors: `INVALID_ARGUMENT` (when `device_id` is empty/whitespace or `adapter_id` is whitespace-only) and standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "device_id": {
      "description": "Required identifier of the Bluetooth device to pair (e.g. 'bt-58:E2:8F:19:C3:44'), obtained from `bluetooth.scan_devices` or `bluetooth.list_devices`. Must be non-empty.",
      "type": "string"
    },
    "adapter_id": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional local Bluetooth adapter ID (e.g. 'hci0'), obtained from `bluetooth.get_status`. Must be non-empty if provided; defaults to None (default adapter)."
    }
  },
  "required": [
    "device_id"
  ]
}
```
</details>

### 67. `bluetooth.connect_device`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Connect to a paired Bluetooth device and report the active Bluetooth profiles.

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

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "device_id": {
      "description": "Required identifier of the paired Bluetooth device to connect (e.g. 'bt-A4:C1:38:0F:6E:21'), obtained from `bluetooth.list_devices`. Must be non-empty.",
      "type": "string"
    },
    "profile": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional Bluetooth profile to activate (e.g. 'a2dp-sink', 'hfp', 'hid'). Defaults to None (connects standard audio profiles ['a2dp-sink', 'avrcp'])."
    }
  },
  "required": [
    "device_id"
  ]
}
```
</details>

### 68. `bluetooth.disconnect_device`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Disconnect an active Bluetooth device while preserving its stored pairing.

Risk Tier: R1 (Reversible peripheral disconnect; warn if disconnecting an active audio or input device).
When to use: Call this tool when the user wants to temporarily disconnect a Bluetooth peripheral without forgetting its pairing. Obtain `device_id` from `bluetooth.list_devices`; use `bluetooth.remove_pairing` only if the user explicitly wants to forget the device.

Inputs:
    - `device_id` (`str`, required): Identifier of the connected Bluetooth device to disconnect; must be non-empty.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `disconnected` (`bool`): Whether the Bluetooth device was disconnected.
    Possible errors: `INVALID_ARGUMENT` (when `device_id` is empty/whitespace) and standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "device_id": {
      "description": "Required identifier of the connected Bluetooth device to disconnect (e.g. 'bt-7C:96:D2:44:10:8E'), obtained from `bluetooth.list_devices`. Must be non-empty.",
      "type": "string"
    }
  },
  "required": [
    "device_id"
  ]
}
```
</details>

### 69. `bluetooth.remove_pairing`

**Annotations:** `readOnlyHint=False, destructiveHint=True, idempotentHint=True, openWorldHint=False`

Remove a stored Bluetooth pairing and forget the device after explicit confirmation.

Risk Tier: R2 (Destructive user-data/connectivity action; permanently deletes stored pairing keys so the device must be re-paired; requires explicit user confirmation and `confirmation_token`).
When to use: Call this tool only when the user explicitly asks to forget or unpair a Bluetooth device, after obtaining `device_id` from `bluetooth.list_devices` and collecting user confirmation. Use `bluetooth.disconnect_device` instead if the user only wants to disconnect temporarily.

Inputs:
    - `device_id` (`str`, required): Identifier of the paired Bluetooth device to forget; must be non-empty.
    - `confirmation_token` (`str`, required): Non-empty confirmation token authorizing removal of the pairing.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `removed` (`bool`): Whether the stored pairing was removed.
    Possible errors: `INVALID_ARGUMENT` (when `device_id` or `confirmation_token` is empty/whitespace) and standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "device_id": {
      "description": "Required identifier of the paired Bluetooth device to forget (e.g. 'bt-A4:C1:38:0F:6E:21'), obtained from `bluetooth.list_devices`. Must be non-empty.",
      "type": "string"
    },
    "confirmation_token": {
      "description": "Required non-empty confirmation token authorizing permanent removal of the stored Bluetooth pairing and bonding keys.",
      "type": "string"
    }
  },
  "required": [
    "device_id",
    "confirmation_token"
  ]
}
```
</details>

### 70. `session.lock_screen`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Lock the active desktop session screen immediately.

Risk Tier: R1 (reversible local session state change; locks display without closing apps or losing data).
When to use: Call when the user asks to lock their screen or secure an unattended workstation; do not use to end a session (use `session.log_out` instead).

Inputs:
    None (takes no arguments).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `accepted` (bool): Whether the screen lock request was accepted by the session manager.
    Possible errors: Standard validation errors only.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {}
}
```
</details>

### 71. `session.log_out`

**Annotations:** `readOnlyHint=False, destructiveHint=True, idempotentHint=False, openWorldHint=False`

Log out of the active user desktop session and close all session processes.

Risk Tier: R3 (destructive session termination; closes all running GUI applications and unsaved work, requiring explicit user confirmation).
When to use: Call only after the user explicitly confirms logging out and supplies a `confirmation_token`; check `power.get_status` first if unsure whether `log_out` is permitted.

Inputs:
    - `confirmation_token` (str, required): Non-empty confirmation token authorizing session termination.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `result` (str): Session manager outcome, either `"accepted"` or `"blocked_by_session_manager"`.
    Possible errors: CONFIRMATION_REQUIRED, plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "confirmation_token": {
      "description": "Non-empty confirmation token obtained after explicit user approval to terminate the current desktop session (pass a non-whitespace string; 'simulate_blocked' tests session-manager refusal).",
      "type": "string"
    }
  },
  "required": [
    "confirmation_token"
  ]
}
```
</details>

### 72. `power.get_status`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Retrieve current power source, sleep availability, and permitted power actions.

Risk Tier: R0 (read-only system status query; no state changes or privacy impact).
When to use: Call before attempting suspend, restart, shutdown, or logout actions to verify whether sleep is supported and which power actions are allowed.

Inputs:
    None (takes no arguments).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `power_source` (str): Active power source identifier (e.g. `"ac"`, `"battery"`).
    - `sleep_available` (bool): Whether system suspend-to-RAM is supported and available.
    - `allowed_actions` (list[str]): List of permitted session and power action names.
    Possible errors: Standard validation errors only.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {}
}
```
</details>

### 73. `power.set_profile`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Set the active system power and thermal performance profile.

Risk Tier: R1 (low-risk, reversible system configuration change; adjusts performance/battery trade-offs without data loss).
When to use: Call when the user wants to switch between battery saving, balanced operation, or maximum performance; avoid changing profiles silently during unrelated tasks.

Inputs:
    - `profile` (Literal["power-saver", "balanced", "performance"], required): Power profile to activate.
    - `confirmation_token` (Optional[str], optional, default=None): Optional policy confirmation token.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `applied_profile` (str): The power profile that was applied.
    - `current_profile` (str): The active system power profile after the update.
    Possible errors: Standard validation errors only.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "profile": {
      "description": "Target system power profile; must be one of 'power-saver', 'balanced', or 'performance'.",
      "enum": [
        "power-saver",
        "balanced",
        "performance"
      ],
      "type": "string"
    },
    "confirmation_token": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional confirmation token for auditing or policy enforcement when switching power profiles; defaults to None."
    }
  },
  "required": [
    "profile"
  ]
}
```
</details>

### 74. `power.suspend`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Suspend the system to RAM (sleep mode).

Risk Tier: R3 (Privileged / disruptive power transition; requires confirmation and warns that remote tasks stop).
When to use: Call `power.get_status` first to verify `sleep_available` is true and `"suspend"` is in `allowed_actions`, then call when the user asks to put the system to sleep.

Inputs:
    - `confirmation_token` (Optional[str], optional, default=None): Optional confirmation token for suspending the host.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `accepted` (bool): Whether the suspend request was accepted.
    Possible errors: Standard validation errors only.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "confirmation_token": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional confirmation token acknowledging that suspending pauses active tasks and drops transient network connections; defaults to None."
    }
  }
}
```
</details>

### 75. `power.restart`

**Annotations:** `readOnlyHint=False, destructiveHint=True, idempotentHint=False, openWorldHint=False`

Initiate an immediate or delayed system restart.

Risk Tier: R3 (destructive system reboot; terminates all running processes and user sessions, requiring explicit user confirmation).
When to use: Call only when the user explicitly requests a reboot (e.g., after kernel/system updates) and provides confirmation; verify `"restart"` is allowed via `power.get_status` first.

Inputs:
    - `confirmation_token` (str, required): Non-empty confirmation token authorizing system restart.
    - `delay_seconds` (int, optional, default=0): Countdown in seconds before rebooting (0–300).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `result` (str): `"scheduled"` if `delay_seconds > 0`, otherwise `"accepted"`.
    - `cancel_window` (dict): Cancellation metadata with `cancellable` (bool), `delay_seconds` (int), and `expires_in_seconds` (int).
    Possible errors: CONFIRMATION_REQUIRED, plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "confirmation_token": {
      "description": "Non-empty confirmation token obtained after explicit user approval to reboot the machine.",
      "type": "string"
    },
    "delay_seconds": {
      "default": 0,
      "description": "Delay in seconds before the restart executes, between 0 (immediate) and 300 inclusive; defaults to 0.",
      "maximum": 300,
      "minimum": 0,
      "type": "integer"
    }
  },
  "required": [
    "confirmation_token"
  ]
}
```
</details>

### 76. `power.shutdown`

**Annotations:** `readOnlyHint=False, destructiveHint=True, idempotentHint=False, openWorldHint=False`

Initiate an immediate or delayed system shutdown.

Risk Tier: R3 (destructive power-off; terminates all running processes and turns off the machine, requiring explicit user confirmation).
When to use: Call only when the user explicitly asks to shut down the system and provides confirmation; use `power.restart` for reboots or `power.suspend` for sleep.

Inputs:
    - `confirmation_token` (str, required): Non-empty confirmation token authorizing system shutdown.
    - `delay_seconds` (int, optional, default=0): Countdown in seconds before shutting down (0–300).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `result` (str): `"scheduled"` if `delay_seconds > 0`, otherwise `"accepted"`.
    - `cancel_window` (dict): Cancellation metadata with `cancellable` (bool), `delay_seconds` (int), and `expires_in_seconds` (int).
    Possible errors: CONFIRMATION_REQUIRED, plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "confirmation_token": {
      "description": "Non-empty confirmation token obtained after explicit user approval to power off the machine.",
      "type": "string"
    },
    "delay_seconds": {
      "default": 0,
      "description": "Delay in seconds before power-off executes, between 0 (immediate) and 300 inclusive; defaults to 0.",
      "maximum": 300,
      "minimum": 0,
      "type": "integer"
    }
  },
  "required": [
    "confirmation_token"
  ]
}
```
</details>

### 77. `packages.search`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True`

Search available software packages across configured repositories.

Risk Tier: R0 (read-only repository catalog query; no system changes).
When to use: Call first to discover exact `package_id` values and trust status before calling `packages.get_info` or `packages.install`.

Inputs:
    - `query` (str, required): Search text matched against package ID, name, description, or category.
    - `repository_scope` (str, optional, default="configured"): Repository filter scope (e.g. `"configured"`, `"flathub"`).
    - `limit` (int, optional, default=25): Maximum results to return (1–100).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `packages` (list[dict]): Matching package summaries, each with `package_id` (str), `name` (str), `version` (str), `source_repo` (str), and `trust_status` (str).
    Possible errors: Standard validation errors only.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "query": {
      "description": "Case-insensitive search substring matched against package ID, name, description, or category; an empty string returns all catalog entries up to `limit`.",
      "type": "string"
    },
    "repository_scope": {
      "default": "configured",
      "description": "Repository scope to search within (e.g. 'configured', 'flathub', 'ubuntu-noble-main'); defaults to 'configured'.",
      "type": "string"
    },
    "limit": {
      "default": 25,
      "description": "Maximum number of matching packages to return, between 1 and 100 inclusive; defaults to 25.",
      "maximum": 100,
      "minimum": 1,
      "type": "integer"
    }
  },
  "required": [
    "query"
  ]
}
```
</details>

### 78. `packages.get_info`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Retrieve detailed metadata, dependencies, and signing trust info for a package.

Risk Tier: R0 (read-only package metadata lookup; makes no system modifications).
When to use: Call after obtaining a `package_id` from `packages.search` or `packages.list_installed` to verify dependencies, origin repository, and publisher trust before installing or removing.

Inputs:
    - `package_id` (str, required): Non-empty package identifier.
    - `version` (Optional[str], optional, default=None): Specific version string to inspect.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `description` (str): Summary description of the package.
    - `version` (str): Resolved package version string.
    - `source` (str): Source repository identifier.
    - `dependencies` (list[str]): Required runtime or library dependency identifiers.
    - `trust_metadata` (dict): Signing details with `trust_status` (str), `gpg_key_id` (str), `signed_by` (str), and `publisher_verified` (bool).
    Possible errors: INVALID_ARGUMENT, plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "package_id": {
      "description": "Non-empty package identifier to inspect (e.g. 'org.mozilla.firefox' or 'ripgrep'), typically obtained from `packages.search` or `packages.list_installed`.",
      "type": "string"
    },
    "version": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional specific package version string to inspect; defaults to None (resolves to latest catalog version)."
    }
  },
  "required": [
    "package_id"
  ]
}
```
</details>

### 79. `packages.list_installed`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

List software packages currently installed on the system.

Risk Tier: R0 (read-only local inventory query; no state changes).
When to use: Call to check whether a package is already installed, find its exact `package_id` before calling `packages.remove`, or inspect whether updates are flagged.

Inputs:
    - `query` (Optional[str], optional, default=None): Substring filter on `package_id`.
    - `category` (Optional[str], optional, default=None): Category filter (e.g. `"internet"`, `"development"`, `"system"`).
    - `cursor` (Optional[str], optional, default=None): Opaque `next_cursor` value from a prior response.
    - `limit` (int, optional, default=25): Page size (1–100).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `packages` (list[dict]): Installed packages, each with `package_id` (str), `version` (str), `origin` (str), and `update_available` (bool).
    - `next_cursor` (Optional[str]): Opaque cursor for the next page, or `None` if no further items remain.
    Possible errors: Standard validation errors only.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "query": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional case-insensitive substring filter matched against installed `package_id` values; defaults to None."
    },
    "category": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional exact category filter (case-insensitive, e.g. 'internet', 'development', 'utilities', 'system'); defaults to None."
    },
    "cursor": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Opaque pagination cursor (`offset:<n>`) returned as `next_cursor` by a previous call; defaults to None (starts at offset 0)."
    },
    "limit": {
      "default": 25,
      "description": "Maximum number of installed package records to return per page, between 1 and 100 inclusive; defaults to 25.",
      "maximum": 100,
      "minimum": 1,
      "type": "integer"
    }
  }
}
```
</details>

### 80. `packages.check_updates`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True`

Check configured repositories for pending package and security update counts.

Risk Tier: R0 (read-only repository update check; installs nothing).
When to use: Call to quickly summarize how many updates or security patches are pending before listing details with `packages.list_updates`.

Inputs:
    - `include_security_only` (bool, optional, default=False): Whether `update_count` counts only security updates.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `update_count` (int): Number of pending updates matching the filter.
    - `security_count` (int): Total number of pending security updates.
    - `metadata_freshness` (str): Freshness indicator of repository metadata (e.g. `"fresh"`).
    - `check_time` (str): ISO 8601 timestamp of when the check completed.
    Possible errors: Standard validation errors only.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "include_security_only": {
      "default": false,
      "description": "If True, `update_count` reflects only security updates; if False, it reflects all pending updates. Defaults to False.",
      "type": "boolean"
    }
  }
}
```
</details>

### 81. `packages.list_updates`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

List pending package updates with versions, sizes, and reboot hints.

Risk Tier: R0 (read-only update queue inspection; applies no updates).
When to use: Call after `packages.check_updates` to inspect specific pending packages, download sizes, and whether a reboot will likely be needed before calling `packages.update_system`.

Inputs:
    - `security_only` (bool, optional, default=False): Filter to security updates only.
    - `cursor` (Optional[str], optional, default=None): Opaque pagination cursor (`offset:<n>`).
    - `limit` (int, optional, default=25): Maximum items to return (1–100).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `updates` (list[dict]): Pending updates, each with `package_id` (str), `current_version` (str), `new_version` (str), `size_bytes` (int), and `security` (bool).
    - `reboot_required_hint` (bool): True if any listed update (e.g. a `linux-image-*` kernel) is expected to require a reboot.
    Possible errors: Standard validation errors only.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "security_only": {
      "default": false,
      "description": "If True, return only updates marked as security fixes; defaults to False.",
      "type": "boolean"
    },
    "cursor": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Opaque pagination cursor (`offset:<n>`) from a previous call; defaults to None (starts at offset 0)."
    },
    "limit": {
      "default": 25,
      "description": "Maximum number of update items to return, between 1 and 100 inclusive; defaults to 25.",
      "maximum": 100,
      "minimum": 1,
      "type": "integer"
    }
  }
}
```
</details>

### 82. `packages.install`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=True`

Install one or more software packages onto the system.

Risk Tier: R3 (Privileged / system-wide; requires OS administrator authorization and explicit confirmation, trusted repos only).
When to use: Call only after looking up package IDs and trust metadata via `packages.search`/`packages.get_info` and receiving user confirmation; do not use for updating already-installed packages (use `packages.update_system`).

Inputs:
    - `package_ids` (list[str], required): Non-empty list of package IDs to install.
    - `confirmation_token` (str, required): Non-empty confirmation token authorizing installation.
    - `allow_recommends` (bool, optional, default=False): Whether to install recommended companion packages.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `task_id` (str): Server-assigned package installation task identifier.
    - `installed_versions` (list[dict]): Installed entries, each with `package_id` (str) and `version` (str).
    - `result` (str): Installation outcome (e.g. `"completed"`).
    - `reboot_required` (bool): Whether a reboot is required to complete activation.
    Possible errors: CONFIRMATION_REQUIRED, INVALID_ARGUMENT, plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "package_ids": {
      "description": "Non-empty list of package identifiers to install, obtained from `packages.search` or `packages.get_info`.",
      "items": {
        "type": "string"
      },
      "type": "array"
    },
    "confirmation_token": {
      "description": "Non-empty confirmation token obtained after explicit user approval to install the specified packages.",
      "type": "string"
    },
    "allow_recommends": {
      "default": false,
      "description": "Whether to also install recommended companion packages alongside the requested ones; defaults to False.",
      "type": "boolean"
    }
  },
  "required": [
    "package_ids",
    "confirmation_token"
  ]
}
```
</details>

### 83. `packages.remove`

**Annotations:** `readOnlyHint=False, destructiveHint=True, idempotentHint=False, openWorldHint=False`

Uninstall one or more packages and optionally orphaned dependencies.

Risk Tier: R3 (destructive package removal; uninstalls software from the system and requires explicit user confirmation).
When to use: Call only after verifying the installed `package_id` values via `packages.list_installed` and getting explicit user confirmation, especially before enabling `remove_unused_deps`.

Inputs:
    - `package_ids` (list[str], required): Non-empty list of package IDs to remove.
    - `confirmation_token` (str, required): Non-empty confirmation token authorizing removal.
    - `remove_unused_deps` (bool, optional, default=False): Whether to remove orphaned dependencies.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `removal_plan` (dict): Summary with `requested_packages` (list[str]), `orphaned_dependencies` (list[str]), and `freed_bytes` (int).
    - `result` (str): Removal outcome (e.g. `"completed"`).
    - `affected_packages` (list[str]): Deduplicated list of all removed package IDs.
    Possible errors: CONFIRMATION_REQUIRED, INVALID_ARGUMENT, plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "package_ids": {
      "description": "Non-empty list of installed package identifiers to uninstall, typically obtained from `packages.list_installed`.",
      "items": {
        "type": "string"
      },
      "type": "array"
    },
    "confirmation_token": {
      "description": "Non-empty confirmation token obtained after explicit user approval to remove the specified packages.",
      "type": "string"
    },
    "remove_unused_deps": {
      "default": false,
      "description": "Whether to also uninstall orphaned dependency packages no longer needed after removal; defaults to False.",
      "type": "boolean"
    }
  },
  "required": [
    "package_ids",
    "confirmation_token"
  ]
}
```
</details>

### 84. `packages.update_system`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=True`

Apply pending system or security package updates.

Risk Tier: R3 (Privileged / system-wide; requires OS administrator authorization, confirmation, and rollback strategy).
When to use: Call after reviewing pending updates with `packages.check_updates` and `packages.list_updates` and obtaining user confirmation.

Inputs:
    - `confirmation_token` (str, required): Non-empty confirmation token authorizing system updates.
    - `update_ids` (Optional[list[str]], optional, default=None): Subset of `package_id` values to update; updates all matching pending items if omitted.
    - `all_security_updates_only` (bool, optional, default=False): Apply only security updates when True.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `task_id` (str): Server-assigned update task identifier.
    - `result_summary` (dict): Summary with `updated_count` (int), `updated_packages` (list[str]), and `security_only` (bool).
    - `failed_packages` (list[str]): Package IDs that failed to update.
    - `reboot_required` (bool): Whether a system reboot is required after the updates.
    Possible errors: CONFIRMATION_REQUIRED, plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "confirmation_token": {
      "description": "Non-empty confirmation token obtained after explicit user approval to apply pending system updates.",
      "type": "string"
    },
    "update_ids": {
      "anyOf": [
        {
          "items": {
            "type": "string"
          },
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional list of specific `package_id` values from `packages.list_updates` to update; defaults to None (applies all matching pending updates)."
    },
    "all_security_updates_only": {
      "default": false,
      "description": "If True, restrict updates to packages flagged as security updates; defaults to False.",
      "type": "boolean"
    }
  },
  "required": [
    "confirmation_token"
  ]
}
```
</details>

### 85. `printers.list`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

List all configured printers along with their states and default flag.

Risk Tier: R0 (read-only device enumeration; no state changes).
When to use: Call first to discover valid `printer_id` handles and locate the default printer before calling `printers.get_status`, `printers.list_jobs`, or `printers.print_file`.

Inputs:
    None (takes no arguments).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `printers` (list[dict]): Configured printers, each with `printer_id` (str), `name` (str), `state` (str), `location_label` (str), and `is_default` (bool).
    Possible errors: Standard validation errors only.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {}
}
```
</details>

### 86. `printers.get_status`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Retrieve current status, active queue depth, and error summary for a printer.

Risk Tier: R0 (read-only printer status check; no state changes).
When to use: Call with a `printer_id` from `printers.list` to confirm a printer is ready and check queued jobs before submitting a print job.

Inputs:
    - `printer_id` (str, required): Non-empty printer identifier from `printers.list`.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `state` (str): Current printer state (e.g. `"idle"`, `"printing"`).
    - `queue_count` (int): Number of `"pending"` or `"printing"` jobs queued for this printer.
    - `error_summary` (Optional[str]): Error description if the printer is in an error state, otherwise `None`.
    Possible errors: INVALID_ARGUMENT, plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "printer_id": {
      "description": "Non-empty identifier of the printer to query (e.g. 'hp-laserjet-pro-m404'), obtained from `printers.list`.",
      "type": "string"
    }
  },
  "required": [
    "printer_id"
  ]
}
```
</details>

### 87. `printers.list_jobs`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

List print queue jobs, optionally filtered by printer or job state.

Risk Tier: R2 (User-data / privacy impact; document display names can be private, scoped to current user).
When to use: Call to check job progress or look up an exact `job_id` before calling `printers.cancel_job`.

Inputs:
    - `printer_id` (Optional[str], optional, default=None): Printer identifier filter from `printers.list`.
    - `state_filter` (Optional[str], optional, default=None): Case-insensitive job state filter (e.g. `"pending"`, `"printing"`, `"completed"`).
    - `limit` (int, optional, default=25): Maximum jobs to return (1–100).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `jobs` (list[dict]): Matching jobs, each with `job_id` (str), `document_name` (str), `state` (str), and `submitted_at` (str).
    Possible errors: Standard validation errors only.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "printer_id": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional `printer_id` from `printers.list` to filter jobs to a single printer; defaults to None (all printers)."
    },
    "state_filter": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional case-insensitive job state filter (e.g. 'pending', 'printing', 'completed'); defaults to None (all states)."
    },
    "limit": {
      "default": 25,
      "description": "Maximum number of print job entries to return, between 1 and 100 inclusive; defaults to 25.",
      "maximum": 100,
      "minimum": 1,
      "type": "integer"
    }
  }
}
```
</details>

### 88. `printers.print_file`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False`

Submit a document print job to a configured printer.

Risk Tier: R2 (produces physical or virtual print output and consumes consumables; confirm target printer, file, and copy count with the user).
When to use: Call after obtaining a valid `printer_id` from `printers.list` and confirming the document and print options; do not repeat blindly because each call queues a new job.

Inputs:
    - `file_handle` (str, required): Non-empty file handle or path to print.
    - `printer_id` (str, required): Non-empty target printer ID from `printers.list`.
    - `copies` (int, optional, default=1): Copy count (1–10).
    - `duplex` (bool, optional, default=False): Enable double-sided printing.
    - `page_range` (Optional[str], optional, default=None): Page range string (e.g. `"1-4,7"`).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `job_id` (str): Assigned print job identifier.
    - `accepted` (bool): Whether the job was accepted into the print queue.
    - `printer` (str): Target `printer_id` that accepted the job.
    Possible errors: INVALID_ARGUMENT, plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "file_handle": {
      "description": "Non-empty file handle (from file search/info tools) or filesystem path of the document to print.",
      "type": "string"
    },
    "printer_id": {
      "description": "Non-empty target `printer_id` obtained from `printers.list`.",
      "type": "string"
    },
    "copies": {
      "default": 1,
      "description": "Number of copies to print, between 1 and 10 inclusive; defaults to 1.",
      "maximum": 10,
      "minimum": 1,
      "type": "integer"
    },
    "duplex": {
      "default": false,
      "description": "Whether to print double-sided (duplex); defaults to False.",
      "type": "boolean"
    },
    "page_range": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional page range specification (e.g. '1-4,7'); defaults to None (all pages)."
    }
  },
  "required": [
    "file_handle",
    "printer_id"
  ]
}
```
</details>

### 89. `printers.cancel_job`

**Annotations:** `readOnlyHint=False, destructiveHint=True, idempotentHint=False, openWorldHint=False`

Cancel a pending or actively printing print job.

Risk Tier: R2 (destructive queue action; terminates an in-flight or queued print job, confirm if the job may belong to another user or task).
When to use: Call with a `job_id` obtained from `printers.list_jobs` or `printers.print_file` when the user wants to abort a print job.

Inputs:
    - `job_id` (str, required): Non-empty print job identifier.
    - `confirmation_token` (Optional[str], optional, default=None): Optional cancellation confirmation token.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `cancel_result` (str): Outcome of the cancellation request (e.g. `"cancelled"`).
    - `final_state` (str): Final state of the print job (e.g. `"cancelled"`).
    Possible errors: INVALID_ARGUMENT, plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "job_id": {
      "description": "Non-empty identifier of the print job to cancel (e.g. 'job-4102'), obtained from `printers.list_jobs` or `printers.print_file`.",
      "type": "string"
    },
    "confirmation_token": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional confirmation token for auditing or confirming cancellation of active print jobs; defaults to None."
    }
  },
  "required": [
    "job_id"
  ]
}
```
</details>

### 90. `notifications.send`

**Annotations:** `readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False`

Send a desktop notification to the active user session.

Risk Tier: R1 (low-risk UI mutation; surfaces a visible alert in the user's desktop session without modifying files or settings).
When to use: Call when the user requests a reminder/alert or when an asynchronous task needs to notify the user on the desktop; avoid spamming repeated notifications.

Inputs:
    - `title` (str, required): Non-empty notification heading.
    - `body` (str, required): Notification message body.
    - `urgency` (Literal["low", "normal"], optional, default="normal"): Display urgency level.
    - `action_ids` (Optional[list[str]], optional, default=None): Optional action button IDs.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `accepted` (bool): Whether the notification daemon accepted the notification.
    - `notification_id` (str): Assigned notification identifier.
    Possible errors: INVALID_ARGUMENT, plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "title": {
      "description": "Non-empty heading text displayed in the desktop notification.",
      "type": "string"
    },
    "body": {
      "description": "Message body text displayed beneath the notification title.",
      "type": "string"
    },
    "urgency": {
      "default": "normal",
      "description": "Notification urgency level, either 'low' or 'normal'; defaults to 'normal'.",
      "enum": [
        "low",
        "normal"
      ],
      "type": "string"
    },
    "action_ids": {
      "anyOf": [
        {
          "items": {
            "type": "string"
          },
          "type": "array"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional list of action button identifiers attached to the notification; defaults to None."
    }
  },
  "required": [
    "title",
    "body"
  ]
}
```
</details>

### 91. `clipboard.read`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False`

Read current text contents from the desktop clipboard.

Risk Tier: R2 (User-data / privacy impact; explicit user request only, never polled or logged, secrets redacted where feasible).
When to use: Call only when the user explicitly asks to inspect, summarize, or use what is currently copied to their clipboard.

Inputs:
    - `format` (Literal["text"], optional, default="text"): Clipboard format to read.
    - `max_bytes` (int, optional, default=4096): Byte cap on returned UTF-8 text (1–1048576).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `text` (str): Clipboard UTF-8 text content, truncated to `max_bytes` if necessary.
    - `content_type` (str): MIME type of the returned text (e.g. `"text/plain;charset=utf-8"`).
    - `truncated` (bool): Whether the clipboard payload exceeded `max_bytes` and was truncated.
    Possible errors: Standard validation errors only.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "format": {
      "const": "text",
      "default": "text",
      "description": "Clipboard representation format to read; currently only 'text' is supported and defaults to 'text'.",
      "type": "string"
    },
    "max_bytes": {
      "default": 4096,
      "description": "Maximum UTF-8 byte length to return from the clipboard, between 1 and 1048576 (1 MiB) inclusive; defaults to 4096.",
      "maximum": 1048576,
      "minimum": 1,
      "type": "integer"
    }
  }
}
```
</details>

### 92. `clipboard.write`

**Annotations:** `readOnlyHint=False, destructiveHint=True, idempotentHint=True, openWorldHint=False`

Write text contents to the desktop clipboard, replacing prior contents.

Risk Tier: R2 (User-data / privacy impact; explicit user request only, overwrites clipboard text without background monitoring).
When to use: Call when the user explicitly asks to copy generated text, commands, or links to the clipboard.

Inputs:
    - `text` (str, required): Text content to copy to the clipboard.
    - `expires_after_seconds` (Optional[int], optional, default=None): Auto-clear TTL in seconds (>= 1).

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `written` (bool): Whether the text was written to the clipboard.
    - `expiry` (Optional[dict]): Auto-clear settings (`expires_after_seconds` (int) and `auto_clear` (bool)) if `expires_after_seconds` was set, otherwise `None`.
    Possible errors: Standard validation errors only.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "text": {
      "description": "Plain-text content to place onto the desktop clipboard (overwrites existing clipboard contents).",
      "type": "string"
    },
    "expires_after_seconds": {
      "anyOf": [
        {
          "minimum": 1,
          "type": "integer"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Optional time-to-live in seconds (>= 1) after which clipboard content is automatically cleared; defaults to None (no automatic expiry)."
    }
  },
  "required": [
    "text"
  ]
}
```
</details>

### 93. `screen.capture`

**Annotations:** `readOnlyHint=True, destructiveHint=False, idempotentHint=False, openWorldHint=False`

Capture a screenshot of the screen, a selected area, or a window.

Risk Tier: R2 (privacy-sensitive visual capture of on-screen content; must only be invoked with user awareness/request and a truthful `reason`).
When to use: Call when the user asks to take a screenshot or inspect UI state visually; if `target` is `"window"`, obtain `window_id` from window-listing tools first.

Inputs:
    - `target` (Literal["active_window", "window", "area", "screen"], required): Scope to capture.
    - `reason` (str, required): Non-empty justification surfaced for user transparency.
    - `window_id` (Optional[str], optional, default=None): Window ID when `target == "window"`.

Outputs:
    Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
    - `image_resource_ref` (str): Resource URI pointing to the captured PNG image.
    - `capture_time` (str): ISO 8601 timestamp when the screenshot was taken.
    - `target_scope` (dict): Capture details containing `target` (str), `window_id` (Optional[str]), and `resolution` (str).
    Possible errors: INVALID_ARGUMENT, plus standard validation errors.

<details><summary>JSON Input Schema</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "target": {
      "description": "Capture region scope; must be 'active_window', 'window', 'area', or 'screen'.",
      "enum": [
        "active_window",
        "window",
        "area",
        "screen"
      ],
      "type": "string"
    },
    "reason": {
      "description": "Non-empty human-readable explanation for why the screenshot is being captured, surfaced to the user for transparency.",
      "type": "string"
    },
    "window_id": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "description": "Window identifier required when `target` is 'window', obtained from window-listing tools; defaults to None."
    }
  },
  "required": [
    "target",
    "reason"
  ]
}
```
</details>
