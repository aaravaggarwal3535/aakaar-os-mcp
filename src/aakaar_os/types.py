"""Shared types: standard output envelope, error codes, and helper constructors."""

from __future__ import annotations

import uuid
from typing import Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Standard output envelope (application-level, inside structuredContent)
# ---------------------------------------------------------------------------

class ErrorDetail(BaseModel):
    """Structured error returned inside the envelope."""
    code: str = Field(
        description="Stable application error code, e.g. INVALID_ARGUMENT, NOT_FOUND."
    )
    message: str = Field(
        description="Safe human-readable message (never contains secrets)."
    )


class ToolResult(BaseModel):
    """Every tool returns this envelope."""
    status: str = Field(
        default="success",
        description="success | partial | needs_confirmation | input_required | failed",
    )
    operation_id: str = Field(
        default_factory=lambda: f"op_{uuid.uuid4().hex[:12]}",
        description="Opaque, server-minted operation identifier.",
    )
    data: dict = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    changed: bool = False
    retryable: bool = False
    error: Optional[ErrorDetail] = None


# ---------------------------------------------------------------------------
# Convenience constructors
# ---------------------------------------------------------------------------

def success_result(
    data: dict,
    changed: bool = False,
    warnings: list[str] | None = None,
) -> dict:
    """Return a success envelope as a plain dict (JSON-serialisable)."""
    return ToolResult(
        status="success",
        data=data,
        changed=changed,
        warnings=warnings or [],
    ).model_dump()


def error_result(
    code: str,
    message: str,
    retryable: bool = False,
) -> dict:
    """Return a failed envelope as a plain dict."""
    return ToolResult(
        status="failed",
        error=ErrorDetail(code=code, message=message),
        retryable=retryable,
    ).model_dump()
