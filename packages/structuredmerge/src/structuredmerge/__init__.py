"""Typed kernel entry point; native providers are optional and explicitly registered."""

import structuredmerge_core as core
from structuredmerge_core import (
    capability_manifest,
    capability_manifest_controlled,
    create_operation_control,
    execute_operation,
    execute_operation_controlled,
    execute_workflow_batch,
    execute_workflow_batch_controlled,
    execute_workflow_batch_at_registry,
    execute_workflow_batch_at_registry_controlled,
    parser_registry_inventory,
    register_parser_host,
    register_workflow_host,
    unregister_parser_host,
    unregister_workflow_host,
    workflow_registry_inventory,
    workflow_selection_reports,
    workflow_selection_reports_controlled,
)

__all__ = [
    "core", "capability_manifest", "capability_manifest_controlled",
    "create_operation_control", "execute_operation", "execute_operation_controlled",
    "execute_workflow_batch", "execute_workflow_batch_controlled",
    "execute_workflow_batch_at_registry", "execute_workflow_batch_at_registry_controlled",
    "parser_registry_inventory", "register_parser_host", "register_workflow_host",
    "unregister_parser_host", "unregister_workflow_host", "workflow_registry_inventory",
    "workflow_selection_reports", "workflow_selection_reports_controlled",
    "register_libcst",
]


def register_libcst() -> None:
    """Register the optional Python parser, without replacing an existing provider.

    Registration changes the kernel's process-wide registry. The caller owns its
    lifetime and may explicitly unregister ``python.libcst`` when no longer needed.
    Installing an extra or importing this module never changes that registry.
    """
    try:
        from structuredmerge_libcst import LibCSTHost
    except ModuleNotFoundError as error:
        if error.name != "structuredmerge_libcst":
            raise
        raise ModuleNotFoundError(
            "LibCST provider is not installed; install structuredmerge[libcst] "
            "with compatible core and provider artifacts.",
            name="structuredmerge_libcst",
        ) from error
    core.register_parser_host(LibCSTHost())
