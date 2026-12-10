"""Security invariant implementations."""

from shegma.invariants.builtins import (
    BUILTIN_INVARIANTS,
    OwnershipEnforced,
    PrivilegeBoundary,
    ProtectedRequiresAuth,
)

__all__ = [
    "BUILTIN_INVARIANTS",
    "OwnershipEnforced",
    "PrivilegeBoundary",
    "ProtectedRequiresAuth",
]
