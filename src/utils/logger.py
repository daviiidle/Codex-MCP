"""Structured logging for MCP server operations."""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any


class StructuredLogger:
    """JSON Lines logger for tracking all MCP operations."""

    def __init__(self, log_file: str | None = None):
        self.log_file = Path(log_file or os.getenv("LOG_FILE", "logs/bridge.jsonl"))
        self.log_file.parent.mkdir(parents=True, exist_ok=True)

    def log(
        self,
        tool_name: str,
        operation: str,
        status: str,
        details: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> None:
        """
        Log a structured event.

        Args:
            tool_name: Name of the tool being called
            operation: Operation being performed
            status: 'started', 'success', or 'error'
            details: Additional context (paths, params, etc.)
            error: Error message if status is 'error'
        """
        log_entry = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "tool": tool_name,
            "operation": operation,
            "status": status,
        }

        if details:
            log_entry["details"] = details

        if error:
            log_entry["error"] = error

        # Write to log file
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(log_entry) + "\n")

    def log_tool_call(
        self,
        tool_name: str,
        params: dict[str, Any],
        result: Any = None,
        error: str | None = None,
    ) -> None:
        """Log a complete tool call with parameters and result."""
        status = "error" if error else "success"
        details = {"params": params}

        if result is not None:
            # Summarize result to avoid huge logs
            if isinstance(result, str) and len(result) > 1000:
                details["result_size"] = len(result)
                details["result_preview"] = result[:200] + "..."
            elif isinstance(result, (list, dict)):
                details["result_type"] = type(result).__name__
                details["result_size"] = len(result)
            else:
                details["result"] = result

        self.log(tool_name, "execute", status, details=details, error=error)


# Global logger instance
_logger: StructuredLogger | None = None


def get_logger() -> StructuredLogger:
    """Get the global logger instance."""
    global _logger
    if _logger is None:
        _logger = StructuredLogger()
    return _logger
