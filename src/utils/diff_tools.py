"""Utilities for working with diffs and patches."""

import difflib
import subprocess
from pathlib import Path
from typing import List, Tuple


def generate_unified_diff(
    original: str, modified: str, filename: str = "file"
) -> str:
    """
    Generate a unified diff between original and modified content.

    Args:
        original: Original file content
        modified: Modified file content
        filename: Filename for diff headers

    Returns:
        Unified diff string
    """
    original_lines = original.splitlines(keepends=True)
    modified_lines = modified.splitlines(keepends=True)

    diff = difflib.unified_diff(
        original_lines,
        modified_lines,
        fromfile=f"a/{filename}",
        tofile=f"b/{filename}",
        lineterm="",
    )

    return "".join(diff)


def apply_patch(patch_content: str, cwd: Path | None = None) -> Tuple[bool, str]:
    """
    Apply a unified diff patch using git apply.

    Args:
        patch_content: Unified diff content
        cwd: Working directory (defaults to current)

    Returns:
        (success, output_or_error)
    """
    try:
        result = subprocess.run(
            ["git", "apply", "--check", "-"],
            input=patch_content.encode(),
            cwd=cwd,
            capture_output=True,
            timeout=30,
        )

        if result.returncode != 0:
            return False, result.stderr.decode()

        # Actually apply the patch
        result = subprocess.run(
            ["git", "apply", "-"],
            input=patch_content.encode(),
            cwd=cwd,
            capture_output=True,
            timeout=30,
        )

        if result.returncode == 0:
            return True, "Patch applied successfully"
        else:
            return False, result.stderr.decode()

    except subprocess.TimeoutExpired:
        return False, "Patch application timed out"
    except Exception as e:
        return False, f"Error applying patch: {str(e)}"


def preview_patch(patch_content: str) -> List[dict]:
    """
    Parse a patch and extract file changes for preview.

    Returns:
        List of dicts with file, additions, deletions
    """
    files = []
    current_file = None
    additions = 0
    deletions = 0

    for line in patch_content.split("\n"):
        if line.startswith("--- a/"):
            if current_file:
                files.append(
                    {
                        "file": current_file,
                        "additions": additions,
                        "deletions": deletions,
                    }
                )
            current_file = line[6:]
            additions = 0
            deletions = 0
        elif line.startswith("+") and not line.startswith("+++"):
            additions += 1
        elif line.startswith("-") and not line.startswith("---"):
            deletions += 1

    if current_file:
        files.append(
            {"file": current_file, "additions": additions, "deletions": deletions}
        )

    return files
