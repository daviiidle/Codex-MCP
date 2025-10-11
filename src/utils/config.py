"""Configuration and security settings for the MCP server."""

import os
from pathlib import Path
from typing import List


class SecurityConfig:
    """Security configuration for file system access."""

    def __init__(self, repo_root: str | None = None):
        self.repo_root = Path(repo_root or os.getenv("DEFAULT_REPO_ROOT", ".")).resolve()

        # Allowed path patterns (relative to repo root)
        self.allowed_patterns = os.getenv(
            "ALLOWED_PATHS", "src,tests,docs,examples,configs"
        ).split(",")

        # Blocked path patterns (absolute)
        blocked_env = os.getenv("BLOCKED_PATHS", "~/.ssh,/etc,.env,.aws,~/.config")
        self.blocked_patterns = [
            Path(p).expanduser().resolve() for p in blocked_env.split(",")
        ]

        # Additional blocked filenames
        self.blocked_files = {
            ".env",
            ".env.local",
            ".env.production",
            "credentials.json",
            "secrets.yaml",
            "id_rsa",
            "id_ed25519",
        }

    def is_path_allowed(self, path: str | Path) -> tuple[bool, str]:
        """
        Check if a path is allowed for read/write operations.

        Returns:
            (is_allowed, reason)
        """
        path = Path(path).resolve()

        # Check if path is within repo root
        try:
            relative = path.relative_to(self.repo_root)
        except ValueError:
            return False, f"Path {path} is outside repo root {self.repo_root}"

        # Check against blocked patterns
        for blocked in self.blocked_patterns:
            try:
                path.relative_to(blocked)
                return False, f"Path matches blocked pattern: {blocked}"
            except ValueError:
                pass  # Not under blocked path

        # Check filename against blocked files
        if path.name in self.blocked_files:
            return False, f"Filename {path.name} is blocked"

        # Check if path matches allowed patterns
        path_str = str(relative)
        for allowed in self.allowed_patterns:
            if path_str.startswith(allowed.strip()):
                return True, "OK"

        return False, f"Path does not match allowed patterns: {self.allowed_patterns}"

    def validate_paths(self, paths: List[str | Path]) -> List[tuple[Path, bool, str]]:
        """
        Validate multiple paths.

        Returns:
            List of (path, is_allowed, reason)
        """
        results = []
        for path in paths:
            allowed, reason = self.is_path_allowed(path)
            results.append((Path(path), allowed, reason))
        return results
