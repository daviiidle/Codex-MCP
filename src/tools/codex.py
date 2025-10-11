"""Codex CLI integration for code generation."""

import os
import subprocess
from pathlib import Path
from typing import List

from ..utils.logger import get_logger


class CodexTools:
    """Tools for calling Codex CLI for code generation."""

    def __init__(self, repo_root: str | None = None):
        self.repo_root = Path(repo_root or os.getenv("DEFAULT_REPO_ROOT", ".")).resolve()
        self.codex_binary = os.getenv("CODEX_BINARY", "codex")
        self.default_model = os.getenv("CODEX_DEFAULT_MODEL", "o1")
        self.timeout = int(os.getenv("CODEX_TIMEOUT", "300"))
        self.logger = get_logger()

    def exec(
        self,
        instruction: str,
        context_files: List[str] | None = None,
        cwd: str | None = None,
        model: str | None = None,
        sandbox: str = "workspace-write",
    ) -> dict:
        """
        Execute a Codex CLI session with given instructions.

        Args:
            instruction: The task/instruction for Codex
            context_files: Optional list of files to provide as context
            cwd: Working directory (relative to repo root)
            model: Model to use (defaults to config)
            sandbox: Sandbox mode ('read-only', 'workspace-write', 'danger-full-access')

        Returns:
            {
                "success": bool,
                "output": str,
                "error": str | None,
                "exit_code": int,
                "changes_made": bool
            }
        """
        self.logger.log(
            "codex_exec",
            "start",
            "started",
            {
                "instruction": instruction[:100] + "..." if len(instruction) > 100 else instruction,
                "context_files": context_files,
                "model": model or self.default_model,
            },
        )

        # Determine working directory
        if cwd:
            work_dir = self.repo_root / cwd
        else:
            work_dir = self.repo_root

        # Build Codex command
        cmd = [
            self.codex_binary,
            "exec",
            "--non-interactive",
            "-c",
            f"model={model or self.default_model}",
            "-c",
            f"sandbox={sandbox}",
        ]

        # Add context files if provided
        full_instruction = instruction
        if context_files:
            files_context = "\n\nRelevant files:\n" + "\n".join(f"- {f}" for f in context_files)
            full_instruction = instruction + files_context

        cmd.append(full_instruction)

        try:
            result = subprocess.run(
                cmd,
                cwd=work_dir,
                capture_output=True,
                text=True,
                timeout=self.timeout,
            )

            success = result.returncode == 0
            output = result.stdout

            # Check if changes were made (look for common indicators in output)
            changes_made = any(
                indicator in output.lower()
                for indicator in ["wrote", "created", "modified", "updated", "file written"]
            )

            self.logger.log(
                "codex_exec",
                "complete",
                "success" if success else "error",
                {
                    "exit_code": result.returncode,
                    "changes_made": changes_made,
                    "output_size": len(output),
                },
            )

            return {
                "success": success,
                "output": output,
                "error": result.stderr if not success else None,
                "exit_code": result.returncode,
                "changes_made": changes_made,
            }

        except subprocess.TimeoutExpired:
            error = f"Codex execution timed out after {self.timeout} seconds"
            self.logger.log("codex_exec", "timeout", "error", error=error)
            return {
                "success": False,
                "output": "",
                "error": error,
                "exit_code": -1,
                "changes_made": False,
            }

        except FileNotFoundError:
            error = f"Codex binary '{self.codex_binary}' not found. Is Codex CLI installed?"
            self.logger.log("codex_exec", "not_found", "error", error=error)
            return {
                "success": False,
                "output": "",
                "error": error,
                "exit_code": -1,
                "changes_made": False,
            }

        except Exception as e:
            error = f"Codex execution failed: {str(e)}"
            self.logger.log("codex_exec", "error", "error", error=error)
            return {
                "success": False,
                "output": "",
                "error": error,
                "exit_code": -1,
                "changes_made": False,
            }

    def get_diff(self, cwd: str | None = None) -> dict:
        """
        Get the git diff of changes made by Codex.

        Args:
            cwd: Working directory (relative to repo root)

        Returns:
            {"success": bool, "diff": str, "error": str | None}
        """
        work_dir = self.repo_root / cwd if cwd else self.repo_root

        try:
            result = subprocess.run(
                ["git", "diff"],
                cwd=work_dir,
                capture_output=True,
                text=True,
                timeout=10,
            )

            return {
                "success": True,
                "diff": result.stdout,
                "error": None,
            }

        except Exception as e:
            return {
                "success": False,
                "diff": "",
                "error": f"Failed to get diff: {str(e)}",
            }
