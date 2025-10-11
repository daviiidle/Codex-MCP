"""Quality tools for linting and testing."""

import os
import subprocess
from pathlib import Path
from typing import List

from ..utils.logger import get_logger


class QualityTools:
    """Tools for running linters and tests."""

    def __init__(self, repo_root: str | None = None):
        self.repo_root = Path(repo_root or os.getenv("DEFAULT_REPO_ROOT", ".")).resolve()
        self.logger = get_logger()

    def lint(self, globs: List[str], linter: str = "auto") -> dict:
        """
        Run linter on specified files.

        Args:
            globs: List of file patterns (e.g., ["src/**/*.py", "tests/**/*.py"])
            linter: Linter to use ('auto', 'ruff', 'eslint', 'pylint', 'flake8')

        Returns:
            {
                "success": bool,
                "linter": str,
                "output": str,
                "issues_found": int,
                "error": str | None
            }
        """
        self.logger.log("quality_lint", "start", "started", {"globs": globs, "linter": linter})

        # Auto-detect linter if needed
        if linter == "auto":
            linter = self._detect_linter()

        # Build linter command
        cmd = self._build_lint_command(linter, globs)

        if not cmd:
            error = f"Linter '{linter}' not supported or not found"
            self.logger.log("quality_lint", "error", "error", error=error)
            return {
                "success": False,
                "linter": linter,
                "output": "",
                "issues_found": 0,
                "error": error,
            }

        try:
            result = subprocess.run(
                cmd,
                cwd=self.repo_root,
                capture_output=True,
                text=True,
                timeout=120,
            )

            # Many linters return non-zero on issues found
            output = result.stdout + result.stderr
            issues_found = self._count_lint_issues(linter, output, result.returncode)
            success = result.returncode == 0

            self.logger.log(
                "quality_lint",
                "complete",
                "success",
                {"linter": linter, "issues_found": issues_found},
            )

            return {
                "success": success,
                "linter": linter,
                "output": output,
                "issues_found": issues_found,
                "error": None if success else "Linting issues found",
            }

        except subprocess.TimeoutExpired:
            error = "Linting timed out after 120 seconds"
            self.logger.log("quality_lint", "timeout", "error", error=error)
            return {
                "success": False,
                "linter": linter,
                "output": "",
                "issues_found": 0,
                "error": error,
            }

        except Exception as e:
            error = f"Linting failed: {str(e)}"
            self.logger.log("quality_lint", "error", "error", error=error)
            return {
                "success": False,
                "linter": linter,
                "output": "",
                "issues_found": 0,
                "error": error,
            }

    def test(self, selectors: List[str] | None = None, framework: str = "auto") -> dict:
        """
        Run tests with specified framework.

        Args:
            selectors: Test selectors (e.g., ["tests/test_auth.py", "tests/unit/"])
            framework: Test framework ('auto', 'pytest', 'jest', 'mocha', 'cargo')

        Returns:
            {
                "success": bool,
                "framework": str,
                "output": str,
                "tests_run": int,
                "tests_passed": int,
                "tests_failed": int,
                "error": str | None
            }
        """
        self.logger.log(
            "quality_test", "start", "started", {"selectors": selectors, "framework": framework}
        )

        # Auto-detect test framework if needed
        if framework == "auto":
            framework = self._detect_test_framework()

        # Build test command
        cmd = self._build_test_command(framework, selectors)

        if not cmd:
            error = f"Test framework '{framework}' not supported or not found"
            self.logger.log("quality_test", "error", "error", error=error)
            return {
                "success": False,
                "framework": framework,
                "output": "",
                "tests_run": 0,
                "tests_passed": 0,
                "tests_failed": 0,
                "error": error,
            }

        try:
            result = subprocess.run(
                cmd,
                cwd=self.repo_root,
                capture_output=True,
                text=True,
                timeout=300,
            )

            output = result.stdout + result.stderr
            stats = self._parse_test_output(framework, output)
            success = result.returncode == 0

            self.logger.log(
                "quality_test",
                "complete",
                "success" if success else "failure",
                {"framework": framework, "stats": stats},
            )

            return {
                "success": success,
                "framework": framework,
                "output": output,
                **stats,
                "error": None if success else "Some tests failed",
            }

        except subprocess.TimeoutExpired:
            error = "Tests timed out after 300 seconds"
            self.logger.log("quality_test", "timeout", "error", error=error)
            return {
                "success": False,
                "framework": framework,
                "output": "",
                "tests_run": 0,
                "tests_passed": 0,
                "tests_failed": 0,
                "error": error,
            }

        except Exception as e:
            error = f"Tests failed: {str(e)}"
            self.logger.log("quality_test", "error", "error", error=error)
            return {
                "success": False,
                "framework": framework,
                "output": "",
                "tests_run": 0,
                "tests_passed": 0,
                "tests_failed": 0,
                "error": error,
            }

    def _detect_linter(self) -> str:
        """Auto-detect available linter."""
        linters = ["ruff", "eslint", "pylint", "flake8"]
        for linter in linters:
            try:
                subprocess.run([linter, "--version"], capture_output=True, timeout=5)
                return linter
            except (FileNotFoundError, subprocess.TimeoutExpired):
                continue
        return "ruff"  # default

    def _detect_test_framework(self) -> str:
        """Auto-detect test framework from project files."""
        if (self.repo_root / "pytest.ini").exists() or (self.repo_root / "pyproject.toml").exists():
            return "pytest"
        if (self.repo_root / "package.json").exists():
            return "jest"
        if (self.repo_root / "Cargo.toml").exists():
            return "cargo"
        return "pytest"  # default

    def _build_lint_command(self, linter: str, globs: List[str]) -> List[str] | None:
        """Build linter command based on linter type."""
        if linter == "ruff":
            return ["ruff", "check", "--output-format=text"] + globs
        elif linter == "eslint":
            return ["eslint"] + globs
        elif linter == "pylint":
            return ["pylint"] + globs
        elif linter == "flake8":
            return ["flake8"] + globs
        return None

    def _build_test_command(self, framework: str, selectors: List[str] | None) -> List[str] | None:
        """Build test command based on framework."""
        if framework == "pytest":
            cmd = ["pytest", "-v"]
            if selectors:
                cmd.extend(selectors)
            return cmd
        elif framework == "jest":
            cmd = ["npm", "test", "--"]
            if selectors:
                cmd.extend(selectors)
            return cmd
        elif framework == "mocha":
            cmd = ["npm", "test"]
            return cmd
        elif framework == "cargo":
            return ["cargo", "test"]
        return None

    def _count_lint_issues(self, linter: str, output: str, exit_code: int) -> int:
        """Parse linter output to count issues."""
        if exit_code == 0:
            return 0

        # Simple heuristic: count lines with error/warning markers
        import re
        patterns = [
            r":\d+:\d+: [EWF]\d+",  # ruff, flake8
            r"^\s*\d+:\d+ +error",  # eslint
            r"^[EWC]:\s+\d+,",  # pylint
        ]

        count = 0
        for pattern in patterns:
            count += len(re.findall(pattern, output, re.MULTILINE))

        return max(count, 1 if exit_code != 0 else 0)

    def _parse_test_output(self, framework: str, output: str) -> dict:
        """Parse test output to extract stats."""
        import re

        stats = {"tests_run": 0, "tests_passed": 0, "tests_failed": 0}

        if framework == "pytest":
            # Look for: "5 passed, 2 failed in 1.23s"
            match = re.search(r"(\d+) passed", output)
            if match:
                stats["tests_passed"] = int(match.group(1))

            match = re.search(r"(\d+) failed", output)
            if match:
                stats["tests_failed"] = int(match.group(1))

            stats["tests_run"] = stats["tests_passed"] + stats["tests_failed"]

        elif framework in ["jest", "mocha"]:
            # Look for: "Tests: 2 failed, 5 passed, 7 total"
            match = re.search(r"Tests:\s+.*?(\d+) passed", output)
            if match:
                stats["tests_passed"] = int(match.group(1))

            match = re.search(r"(\d+) failed", output)
            if match:
                stats["tests_failed"] = int(match.group(1))

            match = re.search(r"(\d+) total", output)
            if match:
                stats["tests_run"] = int(match.group(1))

        return stats
