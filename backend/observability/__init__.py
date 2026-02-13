"""
Observability and instrumentation setup.

Re-exports the setup() function for a clean import.
"""

from observability.langwatch import log_workflow_event, setup

__all__ = ["setup", "log_workflow_event"]
