"""Discovery layer: build draft operations from external descriptions."""

from shegma.discovery.openapi import operations_from_file, operations_from_openapi

__all__ = ["operations_from_file", "operations_from_openapi"]
