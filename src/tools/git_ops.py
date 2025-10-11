"""Git operations tools."""

import os
import subprocess
from pathlib import Path
from typing import List

from ..utils.logger import get_logger


class GitTools:
    """Tools for Git operations."""

    def __init__(self, repo_root: str | None = None):
        self.repo_root = Path(repo_root or os.getenv("DEFAULT_REPO_ROOT", ".")).resolve()
        self.logger = get_logger()

    def status(self) -> dict:
        """
        Get git status.

        Returns:
            {
                "success": bool,
                "branch": str,
                "clean": bool,
                "staged": List[str],
                "modified": List[str],
                "untracked": List[str],
                "error": str | None
            }
        """
        self.logger.log("git_status", "start", "started", {})

        try:
            # Get current branch
            branch_result = subprocess.run(
                ["git", "rev-parse", "--abbrev-ref", "HEAD"],
                cwd=self.repo_root,
                capture_output=True,
                text=True,
                timeout=5,
            )
            branch = branch_result.stdout.strip()

            # Get status
            status_result = subprocess.run(
                ["git", "status", "--porcelain"],
                cwd=self.repo_root,
                capture_output=True,
                text=True,
                timeout=10,
            )

            staged = []
            modified = []
            untracked = []

            for line in status_result.stdout.strip().split("\n"):
                if not line:
                    continue

                status_code = line[:2]
                file_path = line[3:]

                if status_code[0] in ["A", "M", "D", "R"]:
                    staged.append(file_path)
                if status_code[1] in ["M", "D"]:
                    modified.append(file_path)
                if status_code == "??":
                    untracked.append(file_path)

            clean = not (staged or modified or untracked)

            self.logger.log(
                "git_status",
                "complete",
                "success",
                {"branch": branch, "clean": clean},
            )

            return {
                "success": True,
                "branch": branch,
                "clean": clean,
                "staged": staged,
                "modified": modified,
                "untracked": untracked,
                "error": None,
            }

        except Exception as e:
            error = f"Git status failed: {str(e)}"
            self.logger.log("git_status", "error", "error", error=error)
            return {
                "success": False,
                "branch": "",
                "clean": False,
                "staged": [],
                "modified": [],
                "untracked": [],
                "error": error,
            }

    def diff(self, ref: str | None = None, staged: bool = False) -> dict:
        """
        Get git diff.

        Args:
            ref: Reference to diff against (e.g., "HEAD", "main")
            staged: Show staged changes only

        Returns:
            {"success": bool, "diff": str, "files_changed": int, "error": str | None}
        """
        self.logger.log("git_diff", "start", "started", {"ref": ref, "staged": staged})

        try:
            cmd = ["git", "diff"]

            if staged:
                cmd.append("--staged")

            if ref:
                cmd.append(ref)

            result = subprocess.run(
                cmd,
                cwd=self.repo_root,
                capture_output=True,
                text=True,
                timeout=30,
            )

            diff_output = result.stdout

            # Count files changed
            files_changed = len([line for line in diff_output.split("\n") if line.startswith("diff --git")])

            self.logger.log(
                "git_diff",
                "complete",
                "success",
                {"files_changed": files_changed},
            )

            return {
                "success": True,
                "diff": diff_output,
                "files_changed": files_changed,
                "error": None,
            }

        except Exception as e:
            error = f"Git diff failed: {str(e)}"
            self.logger.log("git_diff", "error", "error", error=error)
            return {
                "success": False,
                "diff": "",
                "files_changed": 0,
                "error": error,
            }

    def commit(self, message: str, files: List[str] | None = None) -> dict:
        """
        Create a git commit.

        Args:
            message: Commit message
            files: Optional list of files to commit (if None, commits all staged)

        Returns:
            {"success": bool, "commit_hash": str, "error": str | None}
        """
        self.logger.log("git_commit", "start", "started", {"message": message[:50], "files": files})

        try:
            # Add files if specified
            if files:
                subprocess.run(
                    ["git", "add"] + files,
                    cwd=self.repo_root,
                    capture_output=True,
                    timeout=30,
                    check=True,
                )

            # Create commit
            commit_result = subprocess.run(
                ["git", "commit", "-m", message],
                cwd=self.repo_root,
                capture_output=True,
                text=True,
                timeout=30,
            )

            if commit_result.returncode != 0:
                return {
                    "success": False,
                    "commit_hash": "",
                    "error": commit_result.stderr,
                }

            # Get commit hash
            hash_result = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=self.repo_root,
                capture_output=True,
                text=True,
                timeout=5,
            )

            commit_hash = hash_result.stdout.strip()

            self.logger.log(
                "git_commit",
                "complete",
                "success",
                {"commit_hash": commit_hash},
            )

            return {
                "success": True,
                "commit_hash": commit_hash,
                "error": None,
            }

        except subprocess.CalledProcessError as e:
            error = f"Git commit failed: {e.stderr if hasattr(e, 'stderr') else str(e)}"
            self.logger.log("git_commit", "error", "error", error=error)
            return {
                "success": False,
                "commit_hash": "",
                "error": error,
            }

        except Exception as e:
            error = f"Git commit failed: {str(e)}"
            self.logger.log("git_commit", "error", "error", error=error)
            return {
                "success": False,
                "commit_hash": "",
                "error": error,
            }

    def log(self, count: int = 10) -> dict:
        """
        Get recent commit history.

        Args:
            count: Number of commits to retrieve

        Returns:
            {
                "success": bool,
                "commits": List[{"hash": str, "message": str, "author": str, "date": str}],
                "error": str | None
            }
        """
        self.logger.log("git_log", "start", "started", {"count": count})

        try:
            result = subprocess.run(
                ["git", "log", f"-{count}", "--pretty=format:%H|%s|%an|%ai"],
                cwd=self.repo_root,
                capture_output=True,
                text=True,
                timeout=10,
            )

            commits = []
            for line in result.stdout.strip().split("\n"):
                if not line:
                    continue

                parts = line.split("|")
                if len(parts) >= 4:
                    commits.append({
                        "hash": parts[0][:8],  # Short hash
                        "message": parts[1],
                        "author": parts[2],
                        "date": parts[3],
                    })

            self.logger.log("git_log", "complete", "success", {"commits": len(commits)})

            return {
                "success": True,
                "commits": commits,
                "error": None,
            }

        except Exception as e:
            error = f"Git log failed: {str(e)}"
            self.logger.log("git_log", "error", "error", error=error)
            return {
                "success": False,
                "commits": [],
                "error": error,
            }
