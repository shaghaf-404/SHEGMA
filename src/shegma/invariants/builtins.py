"""Built-in, reusable security invariants.

Each invariant here encodes a general access-control property. They are
configurable with the status codes and markers appropriate to a given target,
and they reason over the *ordered* evidence log so that they can account for the
identity that performed each step.

These invariants describe access-control expectations only. They do not generate
exploit payloads; they observe whether a request that should have been refused
was instead served, and report that as a finding with the supporting evidence.
"""

from __future__ import annotations

from collections.abc import Iterable

from shegma.models.evidence import (
    Confidence,
    Evidence,
    Finding,
    Severity,
)
from shegma.models.invariant import SecurityInvariant

# Status codes that indicate access was correctly denied.
_DENIED = frozenset({401, 403})


class ProtectedRequiresAuth(SecurityInvariant):
    """Anonymous requests to a protected step must be denied.

    A step is "protected" if, in the evidence log, it was performed without an
    identity (``identity is None``) but its label marks it as an anonymous
    variant of an otherwise authenticated operation. The invariant flags any
    such step that returned a success status instead of being denied.
    """

    name = "protected-requires-auth"
    description = "Endpoints that require authentication must reject anonymous access."

    def __init__(self, success_statuses: Iterable[int] = (200, 201, 204)) -> None:
        self._success = frozenset(success_statuses)

    def evaluate(
        self, scenario_name: str, evidence_log: list[Evidence]
    ) -> Iterable[Finding]:
        for item in evidence_log:
            if item.identity is not None or item.status is None:
                continue
            if "[anonymous]" not in item.step_label:
                continue
            if item.status in self._success:
                yield Finding(
                    invariant=self.name,
                    title=(
                        f"Missing authentication check on "
                        f"{item.method} {_path(item.url)}"
                    ),
                    description=(
                        f"An anonymous request to '{item.step_label}' returned "
                        f"HTTP {item.status}, but the operation is expected to "
                        f"require authentication. The endpoint appears reachable "
                        f"without any credentials."
                    ),
                    severity=Severity.HIGH,
                    confidence=Confidence.CONFIRMED,
                    scenario=scenario_name,
                    evidence=[item],
                    remediation=(
                        "Enforce authentication on this endpoint and return 401 "
                        "for requests without a valid session or token."
                    ),
                )


class OwnershipEnforced(SecurityInvariant):
    """One identity must not read another identity's owned resource.

    This targets insecure direct object reference (IDOR) / broken object-level
    authorization. It compares a *substituted* step (an identity acting on a
    path that encodes a resource id owned by someone else) against the expected
    denial. A success status on such a cross-identity access is reported.

    The invariant looks for the ``[as <identity>]`` marker produced by the
    sequence explorer's identity-substitution mutation. When an owner marker is
    configured it additionally confirms the response body leaked owner-scoped
    content, raising confidence to ``CONFIRMED``.
    """

    name = "ownership-enforced"
    description = "A principal must not access resources owned by another principal."

    def __init__(
        self,
        success_statuses: Iterable[int] = (200,),
        owner_marker: str | None = None,
    ) -> None:
        self._success = frozenset(success_statuses)
        self._owner_marker = owner_marker

    def evaluate(
        self, scenario_name: str, evidence_log: list[Evidence]
    ) -> Iterable[Finding]:
        for item in evidence_log:
            if item.identity is None or item.status is None:
                continue
            if "[as " not in item.step_label:
                continue
            if item.status not in self._success:
                continue
            leaked, confidence = self._assess_leak(item)
            yield Finding(
                invariant=self.name,
                title=(
                    f"Broken object-level authorization on "
                    f"{item.method} {_path(item.url)}"
                ),
                description=(
                    f"Identity '{item.identity}' successfully accessed "
                    f"'{item.step_label}' (HTTP {item.status}) on a resource it "
                    f"is not expected to own. "
                    + (
                        "The response contained owner-scoped content, confirming "
                        "the data was exposed."
                        if leaked
                        else "Access was granted where a denial was expected."
                    )
                ),
                severity=Severity.HIGH,
                confidence=confidence,
                scenario=scenario_name,
                evidence=[item],
                remediation=(
                    "Check that the authenticated principal owns (or is otherwise "
                    "authorized for) the referenced object before returning it."
                ),
            )

    def _assess_leak(self, item: Evidence) -> tuple[bool, Confidence]:
        if self._owner_marker and _body_contains(item.response_body, self._owner_marker):
            return True, Confidence.CONFIRMED
        return False, Confidence.TENTATIVE


class PrivilegeBoundary(SecurityInvariant):
    """An actor without a privileged role must not succeed on a privileged step.

    Configured with a path fragment that denotes privileged operations and the
    set of roles permitted to use them. Any actor whose role is *not* in that set
    (including anonymous actors, whose role is ``None``) that receives a success
    status on a matching operation is reported as a privilege-boundary bypass.

    Judging by role rather than by a label marker means the invariant catches the
    violation whether it surfaces in a declared baseline (a low-privilege actor
    reaching an admin route directly) or in a derived counterfactual. A
    privileged actor succeeding is expected and never reported.
    """

    name = "privilege-boundary"
    description = "Operations restricted to a role must reject lower-privileged actors."

    def __init__(
        self,
        privileged_path_fragment: str,
        privileged_roles: Iterable[str] = ("admin",),
        success_statuses: Iterable[int] = (200, 201, 204),
    ) -> None:
        self._fragment = privileged_path_fragment
        self._privileged_roles = frozenset(privileged_roles)
        self._success = frozenset(success_statuses)

    def evaluate(
        self, scenario_name: str, evidence_log: list[Evidence]
    ) -> Iterable[Finding]:
        for item in evidence_log:
            if item.status is None or self._fragment not in item.url:
                continue
            if item.status not in self._success:
                continue
            if item.actor_role in self._privileged_roles:
                # Legitimately privileged actor; expected to succeed.
                continue
            actor = item.identity or "anonymous"
            role = item.actor_role or "anonymous"
            yield Finding(
                invariant=self.name,
                title=f"Privilege boundary bypass on {item.method} {_path(item.url)}",
                description=(
                    f"Actor '{actor}' (role '{role}') succeeded (HTTP "
                    f"{item.status}) on a privileged operation matching "
                    f"'{self._fragment}'. The operation is expected to be "
                    f"restricted to roles: {sorted(self._privileged_roles)}."
                ),
                severity=Severity.HIGH,
                confidence=Confidence.CONFIRMED,
                scenario=scenario_name,
                evidence=[item],
                remediation=(
                    "Enforce a role/permission check on this operation and "
                    "reject actors that lack the required privilege."
                ),
            )


# -- helpers ------------------------------------------------------------------


def _path(url: str) -> str:
    """Return the path portion of a URL for compact finding titles."""
    marker = "://"
    if marker in url:
        rest = url.split(marker, 1)[1]
        slash = rest.find("/")
        return rest[slash:] if slash >= 0 else "/"
    return url


def _body_contains(body: object, marker: str) -> bool:
    if body is None:
        return False
    if isinstance(body, str):
        return marker in body
    try:
        import json

        return marker in json.dumps(body)
    except (TypeError, ValueError):
        return False


#: Registry mapping invariant names to their classes, for config-driven loading.
BUILTIN_INVARIANTS: dict[str, type[SecurityInvariant]] = {
    ProtectedRequiresAuth.name: ProtectedRequiresAuth,
    OwnershipEnforced.name: OwnershipEnforced,
    PrivilegeBoundary.name: PrivilegeBoundary,
}
