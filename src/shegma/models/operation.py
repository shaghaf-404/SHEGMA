"""Operation model.

An :class:`Operation` is a declarative template for a single interaction with a
target application (typically one HTTP request). Operations are the atomic unit
that scenarios and sequences are built from. They are intentionally *passive*
data objects: they describe *what* a request looks like, not *how* it is sent.
The :mod:`shegma.engine.executor` module is responsible for turning an
``Operation`` plus a runtime :class:`~shegma.models.scenario.Context` into an
actual request and a captured :class:`~shegma.models.evidence.Evidence` record.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# Supported HTTP verbs. Kept explicit rather than free-form so that malformed
# specifications fail fast during loading rather than at request time.
HTTP_METHODS = frozenset(
    {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}
)


@dataclass(frozen=True, slots=True)
class Capture:
    """Instruction to extract a value from a response into the scenario context.

    Attributes:
        name: The context variable to assign the captured value to.
        source: Where to read from -- ``"json"``, ``"header"`` or ``"status"``.
        expression: For ``json`` sources, a dotted path (e.g. ``data.token``).
            For ``header`` sources, the header name. Ignored for ``status``.
    """

    name: str
    source: str = "json"
    expression: str = ""

    def __post_init__(self) -> None:
        if self.source not in {"json", "header", "status"}:
            raise ValueError(
                f"Capture source must be json|header|status, got {self.source!r}"
            )


@dataclass(frozen=True, slots=True)
class Operation:
    """A single, reusable request template.

    Attributes:
        name: Stable identifier, unique within a specification.
        method: HTTP method; validated against :data:`HTTP_METHODS`.
        path: Request path. May contain ``{placeholder}`` tokens that are
            resolved from the scenario context at execution time.
        summary: Short human description used in reports.
        requires_identity: Logical identity/role the operation is *intended* to
            require (e.g. ``"user"`` or ``"admin"``). Used by invariants to
            reason about expected access control; ``None`` means public.
        query: Query-string parameters (values may contain placeholders).
        headers: Additional request headers (values may contain placeholders).
        json_body: JSON body sent with the request, if any.
        captures: Values to extract from the response into the context.
        expected_status: Status codes considered a nominal success for this
            operation when invoked by an authorised identity.
        tags: Free-form labels used for filtering and grouping.
    """

    name: str
    method: str
    path: str
    summary: str = ""
    requires_identity: str | None = None
    query: dict[str, str] = field(default_factory=dict)
    headers: dict[str, str] = field(default_factory=dict)
    json_body: dict[str, Any] | None = None
    captures: tuple[Capture, ...] = ()
    expected_status: tuple[int, ...] = (200, 201, 204)
    tags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        method = self.method.upper()
        if method not in HTTP_METHODS:
            raise ValueError(f"Unsupported HTTP method: {self.method!r}")
        # ``frozen=True`` means we must bypass the normal setter to normalise.
        object.__setattr__(self, "method", method)
        if not self.name:
            raise ValueError("Operation.name must be a non-empty string")
        if not self.path.startswith("/"):
            raise ValueError(f"Operation.path must start with '/': {self.path!r}")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Operation:
        """Build an operation from a plain mapping (e.g. parsed YAML)."""
        captures = tuple(
            Capture(**c) if isinstance(c, dict) else Capture(name=str(c))
            for c in data.get("captures", [])
        )
        return cls(
            name=data["name"],
            method=data["method"],
            path=data["path"],
            summary=data.get("summary", ""),
            requires_identity=data.get("requires_identity"),
            query=dict(data.get("query", {})),
            headers=dict(data.get("headers", {})),
            json_body=data.get("json_body"),
            captures=captures,
            expected_status=tuple(data.get("expected_status", (200, 201, 204))),
            tags=tuple(data.get("tags", ())),
        )
