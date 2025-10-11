"""Repository file operations with security controls."""

import subprocess
from pathlib import Path
from typing import List

from ..utils.config import SecurityConfig
from ..utils.logger import get_logger
from .security import validate_content_safety


class RepoTools:
    """Tools for reading, searching, and writing repository files."""

    def __init__(self, repo_root: str | None = None):
        self.security = SecurityConfig(repo_root)
        self.logger = get_logger()

    def read(self, paths: List[str]) -> dict:
        """
        Read multiple files from the repository.

        Args:
            paths: List of file paths to read

        Returns:
            {
                "files": [{"path": str, "content": str, "success": bool, "error": str}],
                "summary": {"total": int, "successful": int, "failed": int}
            }
        """
        self.logger.log("repo_read", "start", "started", {"paths": paths})

        results = []
        successful = 0
        failed = 0

        for path_str in paths:
            path = self.security.repo_root / path_str
            allowed, reason = self.security.is_path_allowed(path)

            if not allowed:
                results.append(
                    {
                        "path": path_str,
                        "content": None,
                        "success": False,
                        "error": f"Access denied: {reason}",
                    }
                )
                failed += 1
                continue

            try:
                with open(path, "r", encoding="utf-8") as f:
                    content = f.read()

                results.append(
                    {"path": path_str, "content": content, "success": True, "error": None}
                )
                successful += 1

            except FileNotFoundError:
                results.append(
                    {
                        "path": path_str,
                        "content": None,
                        "success": False,
                        "error": "File not found",
                    }
                )
                failed += 1
            except Exception as e:
                results.append(
                    {
                        "path": path_str,
                        "content": None,
                        "success": False,
                        "error": str(e),
                    }
                )
                failed += 1

        summary = {"total": len(paths), "successful": successful, "failed": failed}
        self.logger.log("repo_read", "complete", "success", {"summary": summary})

        return {"files": results, "summary": summary}

    def search(self, pattern: str, globs: List[str] | None = None) -> dict:
        """
        Search repository files using ripgrep.

        Args:
            pattern: Regex pattern to search for
            globs: Optional list of glob patterns to filter files (e.g., ["*.py", "*.js"])

        Returns:
            {
                "matches": [{"file": str, "line": int, "content": str}],
                "summary": {"total_matches": int, "files_matched": int}
            }
        """
        self.logger.log("repo_search", "start", "started", {"pattern": pattern, "globs": globs})

        cmd = ["rg", "--json", pattern]

        if globs:
            for glob in globs:
                cmd.extend(["-g", glob])

        try:
            result = subprocess.run(
                cmd,
                cwd=self.security.repo_root,
                capture_output=True,
                text=True,
                timeout=30,
            )

            matches = []
            files_set = set()

            # Parse ripgrep JSON output
            for line in result.stdout.strip().split("\n"):
                if not line:
                    continue
                try:
                    import json
                    data = json.loads(line)
                    if data.get("type") == "match":
                        match_data = data["data"]
                        file_path = match_data["path"]["text"]
                        line_num = match_data["line_number"]
                        content = match_data["lines"]["text"].strip()

                        matches.append({"file": file_path, "line": line_num, "content": content})
                        files_set.add(file_path)
                except Exception:
                    continue

            summary = {"total_matches": len(matches), "files_matched": len(files_set)}
            self.logger.log("repo_search", "complete", "success", {"summary": summary})

            return {"matches": matches, "summary": summary}

        except FileNotFoundError:
            error = "ripgrep (rg) not found. Please install: https://github.com/BurntSushi/ripgrep"
            self.logger.log("repo_search", "error", "error", error=error)
            return {"matches": [], "summary": {"error": error}}

        except subprocess.TimeoutExpired:
            error = "Search timed out after 30 seconds"
            self.logger.log("repo_search", "error", "error", error=error)
            return {"matches": [], "summary": {"error": error}}

        except Exception as e:
            error = f"Search failed: {str(e)}"
            self.logger.log("repo_search", "error", "error", error=error)
            return {"matches": [], "summary": {"error": error}}

    def write(self, path: str, content: str, mode: str = "overwrite") -> dict:
        """
        Write content to a file with security validation.

        Args:
            path: File path relative to repo root
            content: Content to write
            mode: 'overwrite', 'append', or 'create' (fails if exists)

        Returns:
            {"success": bool, "path": str, "error": str | None, "warnings": List[str]}
        """
        self.logger.log(
            "repo_write",
            "start",
            "started",
            {"path": path, "mode": mode, "content_size": len(content)},
        )

        # Security checks
        file_path = self.security.repo_root / path
        allowed, reason = self.security.is_path_allowed(file_path)

        if not allowed:
            error = f"Access denied: {reason}"
            self.logger.log("repo_write", "denied", "error", error=error)
            return {"success": False, "path": path, "error": error, "warnings": []}

        # Secret scanning
        is_safe, warnings = validate_content_safety(content)
        if not is_safe:
            error = "Content contains potential secrets. Write blocked."
            self.logger.log("repo_write", "blocked", "error", error=error, details={"warnings": warnings})
            return {"success": False, "path": path, "error": error, "warnings": warnings}

        # Mode validation
        if mode == "create" and file_path.exists():
            error = f"File {path} already exists (mode=create)"
            self.logger.log("repo_write", "exists", "error", error=error)
            return {"success": False, "path": path, "error": error, "warnings": []}

        try:
            # Ensure parent directory exists
            file_path.parent.mkdir(parents=True, exist_ok=True)

            # Write based on mode
            if mode == "append":
                with open(file_path, "a", encoding="utf-8") as f:
                    f.write(content)
            else:  # overwrite or create
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(content)

            self.logger.log("repo_write", "complete", "success", {"path": path})
            return {"success": True, "path": path, "error": None, "warnings": []}

        except Exception as e:
            error = f"Write failed: {str(e)}"
            self.logger.log("repo_write", "error", "error", error=error)
            return {"success": False, "path": path, "error": error, "warnings": []}
