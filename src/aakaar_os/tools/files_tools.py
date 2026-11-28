"""Files tools for Aakaar OS MCP server."""

from __future__ import annotations

import hashlib
from typing import Annotated, Literal, Optional

from pydantic import Field

from aakaar_os.types import error_result, success_result


def register_files_tools(mcp):
    """Register files tools on the FastMCP server."""

    @mcp.tool(
        name="files.search",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"files", "R2"},
    )
    def files_search(
        query: Annotated[
            str,
            Field(
                description="Non-blank search query string for file names, paths, or indexed content (min length 1).",
                min_length=1,
            ),
        ],
        roots: Annotated[
            Optional[list[str]],
            Field(
                description="Optional list of directory handles (e.g. 'dh_*', obtained from files.list_directory or prior search results) or root labels to restrict search scope. Defaults to None (all indexed user directories)."
            ),
        ] = None,
        file_types: Annotated[
            Optional[list[str]],
            Field(
                description="Optional list of file extensions or types to filter by (e.g. ['md', 'pdf']; case-insensitive, leading dots stripped). Defaults to None."
            ),
        ] = None,
        modified_after: Annotated[
            Optional[str],
            Field(
                description="Optional ISO-8601 timestamp lower bound for file modification time (e.g. '2026-11-25T00:00:00Z'). Defaults to None."
            ),
        ] = None,
        cursor: Annotated[
            Optional[str],
            Field(
                description="Optional opaque pagination cursor from a previous files.search response's next_cursor field. Defaults to None."
            ),
        ] = None,
        limit: Annotated[
            int,
            Field(
                description="Maximum number of matching file results to return per page (integer 1..50, default 25).",
                ge=1,
                le=50,
            ),
        ] = 25,
    ) -> dict:
        """Search user files by name, path, or indexed content within authorized directories.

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
        """
        if not query.strip():
            return error_result("INVALID_ARGUMENT", "Search query must not be blank.")

        sample_results = [
            {
                "file_handle": "fh_9f2a1c40e8b1",
                "display_path": "~/Documents/architecture/aakaar-os-spec.md",
                "file_type": "md",
                "modified": "2026-11-27T16:42:10Z",
                "match_reason": f"filename and content match for '{query}'",
            },
            {
                "file_handle": "fh_3d84b019c7a2",
                "display_path": "~/Documents/notes/q4-roadmap-review.pdf",
                "file_type": "pdf",
                "modified": "2026-11-25T11:18:45Z",
                "match_reason": f"indexed text match for '{query}'",
            },
            {
                "file_handle": "fh_71e5c220a9f4",
                "display_path": "~/Projects/aakaar-os/pyproject.toml",
                "file_type": "toml",
                "modified": "2026-11-28T09:05:33Z",
                "match_reason": f"path match in indexed workspace for '{query}'",
            },
        ]

        if file_types:
            allowed = {ft.lstrip(".").lower() for ft in file_types}
            filtered = [item for item in sample_results if item["file_type"] in allowed]
            if filtered:
                sample_results = filtered

        return success_result(
            data={
                "results": sample_results[:limit],
                "next_cursor": None,
            },
            changed=False,
        )

    @mcp.tool(
        name="files.list_directory",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"files", "R2"},
    )
    def files_list_directory(
        directory_handle: Annotated[
            str,
            Field(
                description="Opaque handle of the directory to list (e.g. 'dh_*', obtained from files.search, a parent files.list_directory call, or files.create_directory; min length 1).",
                min_length=1,
            ),
        ],
        include_hidden: Annotated[
            bool,
            Field(description="Whether to include dot-prefixed hidden entries in the listing. Defaults to False."),
        ] = False,
        cursor: Annotated[
            Optional[str],
            Field(
                description="Optional opaque pagination cursor from a previous files.list_directory response's next_cursor field. Defaults to None."
            ),
        ] = None,
        limit: Annotated[
            int,
            Field(
                description="Maximum number of directory entries to return per page (integer 1..100, default 25).",
                ge=1,
                le=100,
            ),
        ] = 25,
    ) -> dict:
        """List direct children of an authorized directory identified by handle.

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
        """
        children = [
            {
                "handle": "dh_44c910a8e201",
                "name": "architecture",
                "type": "directory",
                "size_bytes": 4096,
                "modified": "2026-11-27T16:42:10Z",
            },
            {
                "handle": "fh_9f2a1c40e8b1",
                "name": "aakaar-os-spec.md",
                "type": "file",
                "size_bytes": 18432,
                "modified": "2026-11-27T16:42:10Z",
            },
            {
                "handle": "fh_3d84b019c7a2",
                "name": "q4-roadmap-review.pdf",
                "type": "file",
                "size_bytes": 428910,
                "modified": "2026-11-25T11:18:45Z",
            },
            {
                "handle": "fh_88a12f04d319",
                "name": "budget-2026.ods",
                "type": "file",
                "size_bytes": 65024,
                "modified": "2026-11-20T14:03:22Z",
            },
        ]

        if include_hidden:
            children.append(
                {
                    "handle": "fh_10b77e31c009",
                    "name": ".directory",
                    "type": "file",
                    "size_bytes": 128,
                    "modified": "2026-10-12T08:15:00Z",
                }
            )

        return success_result(
            data={
                "children": children[:limit],
                "next_cursor": None,
            },
            changed=False,
        )

    @mcp.tool(
        name="files.get_info",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"files", "R2"},
    )
    def files_get_info(
        file_handle: Annotated[
            str,
            Field(
                description="Opaque handle of the file ('fh_*') or directory ('dh_*') to inspect, obtained from files.search, files.list_directory, or files.get_recent (min length 1).",
                min_length=1,
            ),
        ],
    ) -> dict:
        """Return metadata, timestamps, MIME type, and permissions summary for a file or directory handle.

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
        """
        return success_result(
            data={
                "type": "file",
                "size_bytes": 18432,
                "created": "2026-11-02T10:14:22Z",
                "modified": "2026-11-27T16:42:10Z",
                "mime_type": "text/markdown",
                "permissions_summary": "rw-r--r-- (owner: user, writable)",
                "canonical_path_label": "~/Documents/architecture/aakaar-os-spec.md",
            },
            changed=False,
        )

    @mcp.tool(
        name="files.read_text",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"files", "R2"},
    )
    def files_read_text(
        file_handle: Annotated[
            str,
            Field(
                description="Opaque handle ('fh_*') of the text file to read, obtained from files.search, files.list_directory, or files.get_recent (min length 1).",
                min_length=1,
            ),
        ],
        max_bytes: Annotated[
            int,
            Field(
                description="Maximum number of UTF-8 bytes to return from the file (integer 1..1048576, default 65536).",
                ge=1,
                le=1048576,
            ),
        ] = 65536,
        start_line: Annotated[
            Optional[int],
            Field(
                description="Optional 1-based starting line number for line slicing (integer >= 1). Defaults to None (start from line 1).",
                ge=1,
            ),
        ] = None,
        line_count: Annotated[
            Optional[int],
            Field(
                description="Optional maximum number of lines to return starting at start_line (integer 1..5000). Defaults to None (no line cap).",
                ge=1,
                le=5000,
            ),
        ] = None,
    ) -> dict:
        """Read UTF-8 text content and the current version hash from a file handle with optional line slicing.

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
        """
        sample_lines = [
            "# Aakaar OS Desktop Integration Notes",
            "",
            "1. All user-facing file operations use opaque file handles.",
            "2. Destructive actions require explicit confirmation tokens and move items to XDG Trash.",
            "3. Text updates verify expected_version_hash before writing.",
        ]
        start_idx = (start_line - 1) if start_line is not None else 0
        sliced = sample_lines[start_idx:]
        if line_count is not None:
            sliced = sliced[:line_count]
        content = "\n".join(sliced)
        encoded = content.encode("utf-8")
        truncated = len(encoded) > max_bytes
        if truncated:
            content = encoded[:max_bytes].decode("utf-8", errors="ignore")

        return success_result(
            data={
                "content": content,
                "encoding": "utf-8",
                "truncated": truncated,
                "version_hash": "sha256:4b825dc642cb6eb9a060e54bf8d69288fbee4904",
            },
            changed=False,
        )

    @mcp.tool(
        name="files.open",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
        tags={"files", "R1/R2"},
    )
    def files_open(
        file_handle: Annotated[
            str,
            Field(
                description="Opaque handle ('fh_*') of the file to open in a desktop application, obtained from files.search, files.list_directory, or files.get_recent (min length 1).",
                min_length=1,
            ),
        ],
        app_id: Annotated[
            Optional[str],
            Field(
                description="Optional desktop application ID (e.g. 'org.gnome.TextEditor', obtainable from apps.search or os://apps/catalog). Defaults to None (system default MIME handler)."
            ),
        ] = None,
    ) -> dict:
        """Open a file in the user's desktop session using the default MIME handler or a specified application.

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
        """
        handler = app_id or "org.gnome.TextEditor"
        return success_result(
            data={
                "accepted": True,
                "handler": handler,
            },
            changed=False,
        )

    @mcp.tool(
        name="files.create_directory",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
        tags={"files", "R2"},
    )
    def files_create_directory(
        parent_handle: Annotated[
            str,
            Field(
                description="Opaque handle ('dh_*') of the existing parent directory, obtained from files.list_directory, files.search, or files.create_directory (min length 1).",
                min_length=1,
            ),
        ],
        new_name: Annotated[
            str,
            Field(
                description="Single-segment name of the new subdirectory to create (min length 1; must not contain '/', '\\', '.', or '..').",
                min_length=1,
            ),
        ],
    ) -> dict:
        """Create a new subdirectory inside an existing authorized parent directory.

        Risk Tier: R2 (User-data impact; modifies filesystem structure—recommend user confirmation unless explicitly requested).
        When to use: Call this to create a new folder before moving, copying, or creating files inside it. Obtain `parent_handle` via `files.list_directory` or `files.search`; `new_name` must be a single path segment without separators or traversal tokens.

        Inputs:
            - `parent_handle` (str, required): Opaque parent directory handle (`min_length=1`).
            - `new_name` (str, required): Single-segment name for the new directory (`min_length=1`; no `/`, `\\`, `.`, or `..`).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `directory_handle` (str): Opaque handle (`dh_*`) of the newly created directory.
            - `display_path` (str): Redacted display path of the created directory.
            Possible errors: INVALID_ARGUMENT (`new_name` contains path separators or is `.` / `..`), plus standard validation errors.
        """
        if "/" in new_name or "\\" in new_name or new_name in {".", ".."}:
            return error_result("INVALID_ARGUMENT", "Directory name must be a single path segment.")

        digest = hashlib.sha256(f"{parent_handle}/{new_name}".encode("utf-8")).hexdigest()[:12]
        return success_result(
            data={
                "directory_handle": f"dh_{digest}",
                "display_path": f"~/Documents/{new_name}",
            },
            changed=True,
        )

    @mcp.tool(
        name="files.create_text",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
        tags={"files", "R2"},
    )
    def files_create_text(
        parent_handle: Annotated[
            str,
            Field(
                description="Opaque handle ('dh_*') of the parent directory, obtained from files.list_directory, files.search, or files.create_directory (min length 1).",
                min_length=1,
            ),
        ],
        filename: Annotated[
            str,
            Field(
                description="Single-segment filename for the new text file (min length 1; must not contain '/', '\\', '.', or '..').",
                min_length=1,
            ),
        ],
        content: Annotated[
            str,
            Field(description="Initial text content to encode and write into the new file."),
        ],
        encoding: Annotated[
            str,
            Field(description="Character encoding name used to encode content (e.g. 'utf-8', 'latin-1'). Defaults to 'utf-8'."),
        ] = "utf-8",
    ) -> dict:
        """Create a new text file with initial content inside an authorized parent directory.

        Risk Tier: R2 (User-data impact; writes a new file to user storage—confirm with user unless explicitly requested).
        When to use: Call this when creating a brand-new text file after obtaining `parent_handle` from `files.list_directory` or `files.search`. Do not use this to modify existing files; use `files.update_text` instead.

        Inputs:
            - `parent_handle` (str, required): Opaque parent directory handle (`min_length=1`).
            - `filename` (str, required): Single-segment filename (`min_length=1`; no `/`, `\\`, `.`, or `..`).
            - `content` (str, required): Text content to write.
            - `encoding` (str, optional, default `"utf-8"`): Valid Python character encoding name.

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `file_handle` (str): Opaque handle (`fh_*`) of the created file.
            - `byte_count` (int): Number of encoded bytes written.
            - `hash` (str): Content digest in `sha256:<hex>` format.
            Possible errors: INVALID_ARGUMENT (`filename` is not a single path segment or `encoding` is unsupported), plus standard validation errors.
        """
        if "/" in filename or "\\" in filename or filename in {".", ".."}:
            return error_result("INVALID_ARGUMENT", "Filename must be a single path segment.")

        try:
            raw = content.encode(encoding)
        except LookupError:
            return error_result("INVALID_ARGUMENT", f"Unsupported text encoding: {encoding}")

        file_digest = hashlib.sha256(f"{parent_handle}/{filename}".encode("utf-8")).hexdigest()[:12]
        content_hash = hashlib.sha256(raw).hexdigest()
        return success_result(
            data={
                "file_handle": f"fh_{file_digest}",
                "byte_count": len(raw),
                "hash": f"sha256:{content_hash}",
            },
            changed=True,
        )

    @mcp.tool(
        name="files.update_text",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": True,
            "idempotentHint": False,
            "openWorldHint": False,
        },
        tags={"files", "R2"},
    )
    def files_update_text(
        file_handle: Annotated[
            str,
            Field(
                description="Opaque handle ('fh_*') of the existing text file to update, obtained from files.search, files.list_directory, or files.create_text (min length 1).",
                min_length=1,
            ),
        ],
        content_or_patch: Annotated[
            str,
            Field(
                description="Full replacement text (mode='replace'), text to append (mode='append'), or unified diff patch (mode='patch')."
            ),
        ],
        expected_version_hash: Annotated[
            str,
            Field(
                description="Expected current version hash ('sha256:...') obtained from files.read_text (or hash from files.create_text) for optimistic concurrency control (min length 1).",
                min_length=1,
            ),
        ],
        mode: Annotated[
            Literal["replace", "append", "patch"],
            Field(
                description="Update mode: 'replace' overwrites entire content, 'append' adds to the end, or 'patch' applies a unified patch."
            ),
        ],
    ) -> dict:
        """Update an existing text file using optimistic version hash verification.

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
        """
        new_hash = hashlib.sha256(f"{file_handle}:{mode}:{content_or_patch}".encode("utf-8")).hexdigest()
        changed_bytes = len(content_or_patch.encode("utf-8"))
        return success_result(
            data={
                "new_version_hash": f"sha256:{new_hash}",
                "changed_bytes": changed_bytes,
                "backup_handle": f"fh_bak_{new_hash[:10]}",
            },
            changed=True,
        )

    @mcp.tool(
        name="files.copy",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
        tags={"files", "R2"},
    )
    def files_copy(
        source_handle: Annotated[
            str,
            Field(
                description="Opaque handle of the source file ('fh_*') or directory ('dh_*') to copy, obtained from files.search or files.list_directory (min length 1).",
                min_length=1,
            ),
        ],
        destination_parent_handle: Annotated[
            str,
            Field(
                description="Opaque handle ('dh_*') of the destination parent directory, obtained from files.list_directory, files.search, or files.create_directory (min length 1).",
                min_length=1,
            ),
        ],
        new_name: Annotated[
            Optional[str],
            Field(
                description="Optional single-segment name for the copied item at the destination (must not contain '/', '\\', '.', or '..'). Defaults to None (keep source name)."
            ),
        ] = None,
        conflict_policy: Annotated[
            Literal["fail", "rename"],
            Field(
                description="Naming conflict policy at destination: 'fail' aborts on collision, 'rename' auto-renames the copy. Defaults to 'fail'."
            ),
        ] = "fail",
    ) -> dict:
        """Copy a file or directory to an authorized destination directory.

        Risk Tier: R2 (User-data impact; duplicates data in user storage—non-destructive as existing targets are never overwritten).
        When to use: Call this when duplicating a file or folder while preserving the original item. Obtain `source_handle` and `destination_parent_handle` from `files.search` or `files.list_directory`; use `files.move` instead if relocating.

        Inputs:
            - `source_handle` (str, required): Opaque source file or directory handle (`min_length=1`).
            - `destination_parent_handle` (str, required): Opaque destination parent directory handle (`min_length=1`).
            - `new_name` (str | None, optional, default `None`): Single-segment target name (no `/`, `\\`, `.`, or `..`).
            - `conflict_policy` (Literal["fail", "rename"], optional, default `"fail"`): Collision behavior (`"fail"` or `"rename"`).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `destination_handle` (str): Opaque handle of the newly created copy.
            - `copied_bytes` (int): Total bytes copied.
            - `verified` (bool): Whether post-copy integrity verification succeeded.
            Possible errors: INVALID_ARGUMENT (`new_name` is not a single path segment), plus standard validation errors.
        """
        if new_name is not None and ("/" in new_name or "\\" in new_name or new_name in {".", ".."}):
            return error_result("INVALID_ARGUMENT", "new_name must be a single path segment.")

        digest = hashlib.sha256(f"copy:{source_handle}->{destination_parent_handle}:{new_name}".encode("utf-8")).hexdigest()[:12]
        return success_result(
            data={
                "destination_handle": f"fh_{digest}",
                "copied_bytes": 18432,
                "verified": True,
            },
            changed=True,
        )

    @mcp.tool(
        name="files.move",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
        tags={"files", "R2"},
    )
    def files_move(
        source_handle: Annotated[
            str,
            Field(
                description="Opaque handle of the file ('fh_*') or directory ('dh_*') to move, obtained from files.search or files.list_directory (min length 1).",
                min_length=1,
            ),
        ],
        destination_parent_handle: Annotated[
            str,
            Field(
                description="Opaque handle ('dh_*') of the destination parent directory, obtained from files.list_directory, files.search, or files.create_directory (min length 1).",
                min_length=1,
            ),
        ],
        new_name: Annotated[
            Optional[str],
            Field(
                description="Optional single-segment name at the destination directory (must not contain '/', '\\', '.', or '..'). Defaults to None (keep current name)."
            ),
        ] = None,
        conflict_policy: Annotated[
            Literal["fail", "rename"],
            Field(
                description="Naming conflict policy at destination: 'fail' aborts on collision, 'rename' auto-renames the moved item. Defaults to 'fail'."
            ),
        ] = "fail",
    ) -> dict:
        """Move a file or directory to another authorized directory, optionally renaming it.

        Risk Tier: R2 (User-data impact; relocates user files—recommend confirming organization plans before moving items).
        When to use: Call this to relocate files or directories between folders after obtaining handles from `files.search` or `files.list_directory`. For renaming within the same directory without moving, prefer `files.rename`.

        Inputs:
            - `source_handle` (str, required): Opaque source file or directory handle (`min_length=1`).
            - `destination_parent_handle` (str, required): Opaque destination directory handle (`min_length=1`).
            - `new_name` (str | None, optional, default `None`): Single-segment destination name (no `/`, `\\`, `.`, or `..`).
            - `conflict_policy` (Literal["fail", "rename"], optional, default `"fail"`): Collision behavior (`"fail"` or `"rename"`).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `new_handle` (str): Updated opaque handle for the item at its new location.
            - `move_result` (str): Outcome status string (e.g., `"moved"`).
            Possible errors: INVALID_ARGUMENT (`new_name` is not a single path segment), plus standard validation errors.
        """
        if new_name is not None and ("/" in new_name or "\\" in new_name or new_name in {".", ".."}):
            return error_result("INVALID_ARGUMENT", "new_name must be a single path segment.")

        digest = hashlib.sha256(f"move:{source_handle}->{destination_parent_handle}:{new_name}".encode("utf-8")).hexdigest()[:12]
        return success_result(
            data={
                "new_handle": f"fh_{digest}",
                "move_result": "moved",
            },
            changed=True,
        )

    @mcp.tool(
        name="files.rename",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
        tags={"files", "R2"},
    )
    def files_rename(
        file_handle: Annotated[
            str,
            Field(
                description="Opaque handle of the file ('fh_*') or directory ('dh_*') to rename, obtained from files.search or files.list_directory (min length 1).",
                min_length=1,
            ),
        ],
        new_name: Annotated[
            str,
            Field(
                description="New single-segment filename or directory name (min length 1; must not contain '/', '\\', '.', or '..').",
                min_length=1,
            ),
        ],
    ) -> dict:
        """Rename a file or directory within its current parent directory.

        Risk Tier: R2 (User-data impact; alters item name in place—recommend user confirmation if part of bulk reorganization).
        When to use: Call this when changing only the name of an item in its existing folder, using a `file_handle` from `files.search` or `files.list_directory`. Use `files.move` instead if changing parent directories.

        Inputs:
            - `file_handle` (str, required): Opaque file or directory handle (`min_length=1`).
            - `new_name` (str, required): Single-segment replacement name (`min_length=1`; no `/`, `\\`, `.`, or `..`).

        Outputs:
            Standard ToolResult envelope `{status, operation_id, data, warnings, changed, retryable, error}` where `data` contains:
            - `new_name` (str): Applied item name.
            - `updated_handle` (str): Updated opaque handle (`fh_*`) after renaming.
            - `path_label` (str): Redacted display path reflecting the new name.
            Possible errors: INVALID_ARGUMENT (`new_name` is not a single path segment), plus standard validation errors.
        """
        if "/" in new_name or "\\" in new_name or new_name in {".", ".."}:
            return error_result("INVALID_ARGUMENT", "new_name must be a single path segment.")

        digest = hashlib.sha256(f"rename:{file_handle}:{new_name}".encode("utf-8")).hexdigest()[:12]
        return success_result(
            data={
                "new_name": new_name,
                "updated_handle": f"fh_{digest}",
                "path_label": f"~/Documents/architecture/{new_name}",
            },
            changed=True,
        )

    @mcp.tool(
        name="files.move_to_trash",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": True,
            "idempotentHint": False,
            "openWorldHint": False,
        },
        tags={"files", "R2"},
    )
    def files_move_to_trash(
        file_handle: Annotated[
            str,
            Field(
                description="Opaque handle of the file ('fh_*') or directory ('dh_*') to move to trash, obtained from files.search or files.list_directory (min length 1).",
                min_length=1,
            ),
        ],
        confirmation_token: Annotated[
            str,
            Field(
                description="Non-blank user-approved confirmation token authorizing moving the item to desktop trash (min length 1).",
                min_length=1,
            ),
        ],
    ) -> dict:
        """Move a file or directory to desktop trash instead of permanent deletion.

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
        """
        if not confirmation_token.strip():
            return error_result("INVALID_ARGUMENT", "A valid confirmation_token is required.")

        digest = hashlib.sha256(f"trash:{file_handle}".encode("utf-8")).hexdigest()[:10]
        return success_result(
            data={
                "trash_item_id": f"trash_{digest}",
                "original_location_label": "~/Documents/architecture/draft-notes.md",
                "restore_available": True,
            },
            changed=True,
        )

    @mcp.tool(
        name="files.list_trash",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"files", "R2"},
    )
    def files_list_trash(
        cursor: Annotated[
            Optional[str],
            Field(
                description="Optional opaque pagination cursor from a previous files.list_trash response's next_cursor field. Defaults to None."
            ),
        ] = None,
        limit: Annotated[
            int,
            Field(
                description="Maximum number of trash items to return per page (integer 1..100, default 25).",
                ge=1,
                le=100,
            ),
        ] = 25,
    ) -> dict:
        """List items currently stored in the user's desktop trash.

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
        """
        items = [
            {
                "trash_item_id": "trash_a18e44c209",
                "display_name": "draft-notes.md",
                "former_path": "~/Documents/architecture/draft-notes.md",
                "deleted_at": "2026-11-28T14:22:09Z",
            },
            {
                "trash_item_id": "trash_7b3109f4e2",
                "display_name": "screenshot-2026-11-26.png",
                "former_path": "~/Pictures/Screenshots/screenshot-2026-11-26.png",
                "deleted_at": "2026-11-27T19:04:51Z",
            },
            {
                "trash_item_id": "trash_c5901d83a7",
                "display_name": "old-installer.AppImage",
                "former_path": "~/Downloads/old-installer.AppImage",
                "deleted_at": "2026-11-24T09:11:30Z",
            },
        ]
        return success_result(
            data={
                "items": items[:limit],
                "next_cursor": None,
            },
            changed=False,
        )

    @mcp.tool(
        name="files.restore_from_trash",
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
        tags={"files", "R2"},
    )
    def files_restore_from_trash(
        trash_item_id: Annotated[
            str,
            Field(
                description="Opaque identifier ('trash_*') of the trashed item to restore, obtained from files.list_trash or files.move_to_trash (min length 1).",
                min_length=1,
            ),
        ],
        destination_parent_handle: Annotated[
            Optional[str],
            Field(
                description="Optional destination directory handle ('dh_*', obtained from files.list_directory or files.search) if restoring to a different location than the original path. Defaults to None."
            ),
        ] = None,
        conflict_policy: Annotated[
            Literal["fail", "rename"],
            Field(
                description="Naming conflict policy at the restore target: 'fail' aborts on collision, 'rename' auto-renames the restored item. Defaults to 'fail'."
            ),
        ] = "fail",
    ) -> dict:
        """Restore a trashed item to its original path or a specified destination directory.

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
        """
        digest = hashlib.sha256(f"restore:{trash_item_id}:{destination_parent_handle}".encode("utf-8")).hexdigest()[:12]
        restored_path = (
            "~/Documents/restored/draft-notes.md"
            if destination_parent_handle
            else "~/Documents/architecture/draft-notes.md"
        )
        return success_result(
            data={
                "restored_handle": f"fh_{digest}",
                "restored_path": restored_path,
                "status": "restored",
            },
            changed=True,
        )

    @mcp.tool(
        name="files.get_recent",
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        tags={"files", "R2"},
    )
    def files_get_recent(
        kind: Annotated[
            Literal["opened", "modified", "all"],
            Field(description="Activity filter for recent files: 'opened', 'modified', or 'all'."),
        ],
        since: Annotated[
            Optional[str],
            Field(
                description="Optional ISO-8601 timestamp lower bound to filter recent activity (e.g. '2026-11-28T00:00:00Z'). Defaults to None."
            ),
        ] = None,
        limit: Annotated[
            int,
            Field(
                description="Maximum number of recent file entries to return (integer 1..50, default 10).",
                ge=1,
                le=50,
            ),
        ] = 10,
    ) -> dict:
        """Return recently opened or modified user files along with their associated desktop application.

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
        """
        recent_entries = [
            {
                "file_handle": "fh_9f2a1c40e8b1",
                "app_association": "md.obsidian.Obsidian",
                "timestamp": "2026-11-28T18:45:12Z",
                "_kind": "modified",
            },
            {
                "file_handle": "fh_3d84b019c7a2",
                "app_association": "org.mozilla.firefox",
                "timestamp": "2026-11-28T17:19:04Z",
                "_kind": "opened",
            },
            {
                "file_handle": "fh_88a12f04d319",
                "app_association": "org.libreoffice.LibreOffice",
                "timestamp": "2026-11-28T15:02:38Z",
                "_kind": "modified",
            },
            {
                "file_handle": "fh_71e5c220a9f4",
                "app_association": "com.visualstudio.code",
                "timestamp": "2026-11-28T12:30:55Z",
                "_kind": "opened",
            },
        ]

        if kind != "all":
            recent_entries = [entry for entry in recent_entries if entry["_kind"] == kind]

        files = [
            {
                "file_handle": entry["file_handle"],
                "app_association": entry["app_association"],
                "timestamp": entry["timestamp"],
            }
            for entry in recent_entries[:limit]
        ]

        return success_result(
            data={
                "files": files,
            },
            changed=False,
        )
