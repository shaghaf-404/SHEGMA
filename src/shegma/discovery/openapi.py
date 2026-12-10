"""Operation discovery from an OpenAPI document.

This module provides a *starting point* for the Discovery layer: it reads an
OpenAPI (Swagger) description and emits draft :class:`Operation` objects. The
output is intended to be reviewed and enriched by an operator (identities,
captures and ``requires_identity`` cannot be inferred reliably from a schema);
it is not a substitute for a human understanding of the target.

Discovery from live traffic or crawling is on the roadmap and intentionally not
implemented here -- see ``docs/architecture.md``.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from shegma.models.operation import Operation

logger = logging.getLogger("shegma.discovery")

_METHODS = ("get", "post", "put", "patch", "delete")


def operations_from_openapi(document: dict[str, Any]) -> list[Operation]:
    """Build draft operations from a parsed OpenAPI mapping.

    The operation name is taken from ``operationId`` when present, otherwise a
    name is synthesised from the method and path. ``requires_identity`` is set to
    a non-committal ``"user"`` when the path item or operation declares a
    security requirement, and left ``None`` otherwise, so the operator can refine
    it.
    """
    paths = document.get("paths", {})
    if not isinstance(paths, dict):
        raise ValueError("OpenAPI document has no 'paths' mapping.")

    operations: list[Operation] = []
    for path, item in paths.items():
        if not isinstance(item, dict):
            continue
        for method in _METHODS:
            spec = item.get(method)
            if not isinstance(spec, dict):
                continue
            name = spec.get("operationId") or _synth_name(method, path)
            requires = "user" if _has_security(spec, document) else None
            operations.append(
                Operation(
                    name=name,
                    method=method.upper(),
                    path=path,
                    summary=spec.get("summary", ""),
                    requires_identity=requires,
                    tags=tuple(spec.get("tags", ())),
                )
            )
    logger.info("discovered %d draft operations from OpenAPI", len(operations))
    return operations


def operations_from_file(path: str | Path) -> list[Operation]:
    """Load an OpenAPI document from a JSON file and build draft operations."""
    text = Path(path).read_text(encoding="utf-8")
    return operations_from_openapi(json.loads(text))


def _synth_name(method: str, path: str) -> str:
    cleaned = path.strip("/").replace("/", "_").replace("{", "").replace("}", "")
    return f"{method}_{cleaned}" if cleaned else f"{method}_root"


def _has_security(spec: dict[str, Any], document: dict[str, Any]) -> bool:
    if "security" in spec:
        return bool(spec["security"])
    return bool(document.get("security"))
