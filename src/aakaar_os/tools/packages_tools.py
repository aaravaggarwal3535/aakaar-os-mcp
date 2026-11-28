"""Package management tools for Aakaar OS MCP server."""

from __future__ import annotations

from typing import Annotated, Optional
from pydantic import Field

from aakaar_os.types import error_result, success_result


_SAMPLE_CATALOG = [
    {
        "package_id": "org.mozilla.firefox",
        "name": "Firefox",
        "version": "133.0.3",
        "source_repo": "flathub",
        "trust_status": "verified",
        "category": "internet",
        "description": "Fast, private web browser from Mozilla.",
        "dependencies": ["org.freedesktop.Platform//24.08", "org.freedesktop.Sdk//24.08"],
    },
    {
        "package_id": "com.visualstudio.code",
        "name": "Visual Studio Code",
        "version": "1.96.2",
        "source_repo": "flathub",
        "trust_status": "verified",
        "category": "development",
        "description": "Code editing. Redefined.",
        "dependencies": ["org.freedesktop.Sdk//24.08"],
    },
    {
        "package_id": "org.gimp.GIMP",
        "name": "GNU Image Manipulation Program",
        "version": "2.10.38",
        "source_repo": "flathub",
        "trust_status": "verified",
        "category": "graphics",
        "description": "Create images and edit photographs.",
        "dependencies": ["org.gnome.Platform//47", "libgegl-0.4-0"],
    },
    {
        "package_id": "org.videolan.VLC",
        "name": "VLC",
        "version": "3.0.21",
        "source_repo": "flathub",
        "trust_status": "verified",
        "category": "multimedia",
        "description": "Open-source cross-platform multimedia player.",
        "dependencies": ["org.kde.Platform//6.7", "ffmpeg-full"],
    },
    {
        "package_id": "ripgrep",
        "name": "ripgrep",
        "version": "14.1.1-1",
        "source_repo": "ubuntu-noble-universe",
        "trust_status": "signed",
        "category": "utilities",
        "description": "Line-oriented search tool that recursively searches the current directory.",
        "dependencies": ["libc6", "libgcc-s1", "libpcre2-8-0"],
    },
    {
        "package_id": "git",
        "name": "Git",
        "version": "2.45.2-1ubuntu1",
        "source_repo": "ubuntu-noble-main",
        "trust_status": "signed",
        "category": "development",
        "description": "Fast, scalable, distributed revision control system.",
        "dependencies": ["libc6", "libcurl4t64", "libexpat1", "zlib1g"],
    },
]

_SAMPLE_INSTALLED = [
    {
        "package_id": "org.mozilla.firefox",
        "version": "133.0.0",
        "origin": "flathub",
        "category": "internet",
        "update_available": True,
    },
    {
        "package_id": "com.visualstudio.code",
        "version": "1.96.2",
        "origin": "flathub",
        "category": "development",
        "update_available": False,
    },
    {
        "package_id": "ripgrep",
        "version": "14.1.1-1",
        "origin": "ubuntu-noble-universe",
        "category": "utilities",
        "update_available": False,
    },
    {
        "package_id": "openssl",
        "version": "3.0.13-0ubuntu3.4",
        "origin": "ubuntu-noble-security",
        "category": "system",
        "update_available": True,
    },
    {
        "package_id": "linux-image-6.8.0-50-generic",
        "version": "6.8.0-50.51",
        "origin": "ubuntu-noble-security",
        "category": "system",
        "update_available": True,
    },
]

_SAMPLE_UPDATES = [
    {
        "package_id": "openssl",
        "current_version": "3.0.13-0ubuntu3.4",
        "new_version": "3.0.13-0ubuntu3.5",
        "size_bytes": 2_415_616,
        "security": True,
    },
    {
        "package_id": "linux-image-6.8.0-50-generic",
        "current_version": "6.8.0-50.51",
        "new_version": "6.8.0-51.52",
        "size_bytes": 15_728_640,
        "security": True,
    },
    {
        "package_id": "org.mozilla.firefox",
        "current_version": "133.0.0",
        "new_version": "133.0.3",
        "size_bytes": 78_643_200,
        "security": False,
    },
]


def register_packages_tools(mcp):
    """Register package management tools on the FastMCP server."""

    @mcp.tool(
        name="packages.search",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": True,
        },
        tags={"packages", "R0"},
    )
    def search(
        query: Annotated[
            str,
            Field(
                description="Case-insensitive search substring matched against package ID, name, description, or category; an empty string returns all catalog entries up to `limit`."
            ),
        ],
        repository_scope: Annotated[
            str,
            Field(
                description="Repository scope to search within (e.g. 'configured', 'flathub', 'ubuntu-noble-main'); defaults to 'configured'."
            ),
        ] = "configured",
        limit: Annotated[
            int,
            Field(
                description="Maximum number of matching packages to return, between 1 and 100 inclusive; defaults to 25.",
                ge=1,
                le=100,
            ),
        ] = 25,
    ) -> dict:
        """Search available software packages across configured repositories.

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
        """
        q = query.strip().lower()
        matches = [
            {
                "package_id": pkg["package_id"],
                "name": pkg["name"],
                "version": pkg["version"],
                "source_repo": pkg["source_repo"] if repository_scope == "configured" else repository_scope,
                "trust_status": pkg["trust_status"],
            }
            for pkg in _SAMPLE_CATALOG
            if not q
            or q in pkg["package_id"].lower()
            or q in pkg["name"].lower()
            or q in pkg["description"].lower()
            or q in pkg["category"].lower()
        ]
        if not matches and q:
            matches = [
                {
                    "package_id": f"org.aakaar.{q.replace(' ', '-')}",
                    "name": query.strip(),
                    "version": "1.4.2",
                    "source_repo": "ubuntu-noble-universe"
                    if repository_scope == "configured"
                    else repository_scope,
                    "trust_status": "signed",
                }
            ]

        return success_result(
            data={
                "packages": matches[:limit],
            },
            changed=False,
        )

    @mcp.tool(
        name="packages.get_info",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"packages", "R0"},
    )
    def get_info(
        package_id: Annotated[
            str,
            Field(
                description="Non-empty package identifier to inspect (e.g. 'org.mozilla.firefox' or 'ripgrep'), typically obtained from `packages.search` or `packages.list_installed`."
            ),
        ],
        version: Annotated[
            Optional[str],
            Field(
                description="Optional specific package version string to inspect; defaults to None (resolves to latest catalog version)."
            ),
        ] = None,
    ) -> dict:
        """Retrieve detailed metadata, dependencies, and signing trust info for a package.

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
        """
        if not package_id.strip():
            return error_result("INVALID_ARGUMENT", "package_id must not be empty.")

        matched = next((p for p in _SAMPLE_CATALOG if p["package_id"] == package_id), None)
        resolved_version = version or (matched["version"] if matched else "2.1.0-1")
        source = matched["source_repo"] if matched else "ubuntu-noble-main"
        description = (
            matched["description"]
            if matched
            else f"System software package providing {package_id}."
        )
        dependencies = matched["dependencies"] if matched else ["libc6", "libssl3t64"]
        trust_status = matched["trust_status"] if matched else "signed"

        return success_result(
            data={
                "description": description,
                "version": resolved_version,
                "source": source,
                "dependencies": dependencies,
                "trust_metadata": {
                    "trust_status": trust_status,
                    "gpg_key_id": "871920D1991BC93C",
                    "signed_by": "Aakaar OS Archive Automatic Signing Key",
                    "publisher_verified": trust_status == "verified",
                },
            },
            changed=False,
        )

    @mcp.tool(
        name="packages.list_installed",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"packages", "R0"},
    )
    def list_installed(
        query: Annotated[
            Optional[str],
            Field(
                description="Optional case-insensitive substring filter matched against installed `package_id` values; defaults to None."
            ),
        ] = None,
        category: Annotated[
            Optional[str],
            Field(
                description="Optional exact category filter (case-insensitive, e.g. 'internet', 'development', 'utilities', 'system'); defaults to None."
            ),
        ] = None,
        cursor: Annotated[
            Optional[str],
            Field(
                description="Opaque pagination cursor (`offset:<n>`) returned as `next_cursor` by a previous call; defaults to None (starts at offset 0)."
            ),
        ] = None,
        limit: Annotated[
            int,
            Field(
                description="Maximum number of installed package records to return per page, between 1 and 100 inclusive; defaults to 25.",
                ge=1,
                le=100,
            ),
        ] = 25,
    ) -> dict:
        """List software packages currently installed on the system.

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
        """
        items = _SAMPLE_INSTALLED
        if query:
            q = query.strip().lower()
            items = [pkg for pkg in items if q in pkg["package_id"].lower()]
        if category:
            c = category.strip().lower()
            items = [pkg for pkg in items if pkg["category"].lower() == c]

        offset = 0
        if cursor and cursor.startswith("offset:"):
            try:
                offset = max(0, int(cursor.split(":", 1)[1]))
            except ValueError:
                offset = 0

        page = items[offset : offset + limit]
        next_cursor = f"offset:{offset + limit}" if offset + limit < len(items) else None

        return success_result(
            data={
                "packages": [
                    {
                        "package_id": pkg["package_id"],
                        "version": pkg["version"],
                        "origin": pkg["origin"],
                        "update_available": pkg["update_available"],
                    }
                    for pkg in page
                ],
                "next_cursor": next_cursor,
            },
            changed=False,
        )

    @mcp.tool(
        name="packages.check_updates",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": True,
        },
        tags={"packages", "R0"},
    )
    def check_updates(
        include_security_only: Annotated[
            bool,
            Field(
                description="If True, `update_count` reflects only security updates; if False, it reflects all pending updates. Defaults to False."
            ),
        ] = False,
    ) -> dict:
        """Check configured repositories for pending package and security update counts.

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
        """
        security_count = sum(1 for u in _SAMPLE_UPDATES if u["security"])
        update_count = security_count if include_security_only else len(_SAMPLE_UPDATES)

        return success_result(
            data={
                "update_count": update_count,
                "security_count": security_count,
                "metadata_freshness": "fresh",
                "check_time": "2026-11-28T19:50:00+05:30",
            },
            changed=False,
        )

    @mcp.tool(
        name="packages.list_updates",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"packages", "R0"},
    )
    def list_updates(
        security_only: Annotated[
            bool,
            Field(
                description="If True, return only updates marked as security fixes; defaults to False."
            ),
        ] = False,
        cursor: Annotated[
            Optional[str],
            Field(
                description="Opaque pagination cursor (`offset:<n>`) from a previous call; defaults to None (starts at offset 0)."
            ),
        ] = None,
        limit: Annotated[
            int,
            Field(
                description="Maximum number of update items to return, between 1 and 100 inclusive; defaults to 25.",
                ge=1,
                le=100,
            ),
        ] = 25,
    ) -> dict:
        """List pending package updates with versions, sizes, and reboot hints.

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
        """
        items = [u for u in _SAMPLE_UPDATES if not security_only or u["security"]]

        offset = 0
        if cursor and cursor.startswith("offset:"):
            try:
                offset = max(0, int(cursor.split(":", 1)[1]))
            except ValueError:
                offset = 0

        page = items[offset : offset + limit]
        reboot_hint = any(u["package_id"].startswith("linux-image-") for u in page)

        return success_result(
            data={
                "updates": page,
                "reboot_required_hint": reboot_hint,
            },
            changed=False,
        )

    @mcp.tool(
        name="packages.install",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": True,
        },
        tags={"packages", "R3"},
    )
    def install(
        package_ids: Annotated[
            list[str],
            Field(
                description="Non-empty list of package identifiers to install, obtained from `packages.search` or `packages.get_info`."
            ),
        ],
        confirmation_token: Annotated[
            str,
            Field(
                description="Non-empty confirmation token obtained after explicit user approval to install the specified packages."
            ),
        ],
        allow_recommends: Annotated[
            bool,
            Field(
                description="Whether to also install recommended companion packages alongside the requested ones; defaults to False."
            ),
        ] = False,
    ) -> dict:
        """Install one or more software packages onto the system.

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
        """
        if not confirmation_token.strip():
            return error_result("CONFIRMATION_REQUIRED", "A valid confirmation_token is required.")
        if not package_ids:
            return error_result("INVALID_ARGUMENT", "package_ids must contain at least one package.")

        catalog_versions = {p["package_id"]: p["version"] for p in _SAMPLE_CATALOG}
        installed_versions = [
            {
                "package_id": pkg_id,
                "version": catalog_versions.get(pkg_id, "1.0.0"),
            }
            for pkg_id in package_ids
        ]

        return success_result(
            data={
                "task_id": "pkg_task_install_8f3a12",
                "installed_versions": installed_versions,
                "result": "completed",
                "reboot_required": any(pkg_id.startswith("linux-image-") for pkg_id in package_ids),
            },
            changed=True,
        )

    @mcp.tool(
        name="packages.remove",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": True,
            "idempotentHint": False,
            "openWorldHint": False,
        },
        tags={"packages", "R3"},
    )
    def remove(
        package_ids: Annotated[
            list[str],
            Field(
                description="Non-empty list of installed package identifiers to uninstall, typically obtained from `packages.list_installed`."
            ),
        ],
        confirmation_token: Annotated[
            str,
            Field(
                description="Non-empty confirmation token obtained after explicit user approval to remove the specified packages."
            ),
        ],
        remove_unused_deps: Annotated[
            bool,
            Field(
                description="Whether to also uninstall orphaned dependency packages no longer needed after removal; defaults to False."
            ),
        ] = False,
    ) -> dict:
        """Uninstall one or more packages and optionally orphaned dependencies.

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
        """
        if not confirmation_token.strip():
            return error_result("CONFIRMATION_REQUIRED", "A valid confirmation_token is required.")
        if not package_ids:
            return error_result("INVALID_ARGUMENT", "package_ids must contain at least one package.")

        unused_deps = ["libgegl-0.4-0", "libbabl-0.1-0"] if remove_unused_deps else []
        affected = list(dict.fromkeys([*package_ids, *unused_deps]))

        return success_result(
            data={
                "removal_plan": {
                    "requested_packages": package_ids,
                    "orphaned_dependencies": unused_deps,
                    "freed_bytes": 42_991_616 * len(package_ids),
                },
                "result": "completed",
                "affected_packages": affected,
            },
            changed=True,
        )

    @mcp.tool(
        name="packages.update_system",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": True,
        },
        tags={"packages", "R3"},
    )
    def update_system(
        confirmation_token: Annotated[
            str,
            Field(
                description="Non-empty confirmation token obtained after explicit user approval to apply pending system updates."
            ),
        ],
        update_ids: Annotated[
            Optional[list[str]],
            Field(
                description="Optional list of specific `package_id` values from `packages.list_updates` to update; defaults to None (applies all matching pending updates)."
            ),
        ] = None,
        all_security_updates_only: Annotated[
            bool,
            Field(
                description="If True, restrict updates to packages flagged as security updates; defaults to False."
            ),
        ] = False,
    ) -> dict:
        """Apply pending system or security package updates.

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
        """
        if not confirmation_token.strip():
            return error_result("CONFIRMATION_REQUIRED", "A valid confirmation_token is required.")

        candidates = _SAMPLE_UPDATES
        if all_security_updates_only:
            candidates = [u for u in candidates if u["security"]]
        if update_ids is not None:
            wanted = set(update_ids)
            candidates = [u for u in candidates if u["package_id"] in wanted]

        reboot_required = any(u["package_id"].startswith("linux-image-") for u in candidates)

        return success_result(
            data={
                "task_id": "pkg_task_update_4c9e01",
                "result_summary": {
                    "updated_count": len(candidates),
                    "updated_packages": [u["package_id"] for u in candidates],
                    "security_only": all_security_updates_only,
                },
                "failed_packages": [],
                "reboot_required": reboot_required,
            },
            changed=len(candidates) > 0,
        )
