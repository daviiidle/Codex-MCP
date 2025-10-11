"""Security tools for secret scanning and validation."""

import re
from typing import List, Tuple


# Regex patterns for common secrets
SECRET_PATTERNS = {
    "aws_access_key": r"AKIA[0-9A-Z]{16}",
    "aws_secret_key": r"aws(.{0,20})?['\"][0-9a-zA-Z/+]{40}['\"]",
    "github_token": r"gh[pousr]_[0-9a-zA-Z]{36}",
    "openai_api_key": r"sk-[a-zA-Z0-9]{48}",
    "generic_api_key": r"api[_-]?key['\"]?\s*[:=]\s*['\"]([a-zA-Z0-9_\-]{20,})['\"]",
    "private_key": r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----",
    "jwt": r"eyJ[a-zA-Z0-9_-]*\.eyJ[a-zA-Z0-9_-]*\.[a-zA-Z0-9_-]*",
    "slack_token": r"xox[baprs]-[0-9]{10,12}-[0-9]{10,12}-[a-zA-Z0-9]{24,}",
    "stripe_key": r"(sk|pk)_(test|live)_[0-9a-zA-Z]{24,}",
}


def scan_for_secrets(content: str) -> List[Tuple[str, str, str]]:
    """
    Scan content for potential secrets.

    Args:
        content: Text content to scan

    Returns:
        List of (secret_type, matched_value, context_snippet)
    """
    findings = []

    for secret_type, pattern in SECRET_PATTERNS.items():
        matches = re.finditer(pattern, content, re.IGNORECASE)

        for match in matches:
            matched_value = match.group(0)
            # Get context (line containing the match)
            start = max(0, content.rfind("\n", 0, match.start()))
            end = content.find("\n", match.end())
            if end == -1:
                end = len(content)
            context = content[start:end].strip()

            findings.append((secret_type, matched_value, context))

    return findings


def validate_content_safety(content: str) -> Tuple[bool, List[str]]:
    """
    Validate that content is safe to write (no secrets detected).

    Args:
        content: Content to validate

    Returns:
        (is_safe, list_of_warnings)
    """
    findings = scan_for_secrets(content)

    if not findings:
        return True, []

    warnings = []
    for secret_type, value, context in findings:
        # Redact most of the value for security
        redacted = value[:4] + "..." + value[-4:] if len(value) > 8 else "***"
        warnings.append(
            f"Potential {secret_type} detected: {redacted} in context: {context[:50]}..."
        )

    return False, warnings
