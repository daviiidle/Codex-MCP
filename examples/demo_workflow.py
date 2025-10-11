"""
Demo Workflow: Claude as Brain, Tools as Hands

This example demonstrates how Claude can orchestrate a complete workflow
using granular MCP tools with full visibility and control at each step.

Scenario: Find and fix TODOs in the codebase, then test and commit.
"""

# This is a conceptual example showing what Claude can do with the MCP tools.
# In practice, Claude Code will call these tools directly via the MCP protocol.

# Step 1: Search for TODOs
# Claude calls: repo_search
search_result = {
    "matches": [
        {"file": "src/auth.py", "line": 42, "content": "# TODO: Add rate limiting"},
        {"file": "src/api.py", "line": 15, "content": "# TODO: Validate input"},
    ],
    "summary": {"total_matches": 2, "files_matched": 2}
}

print("Step 1: Found 2 TODOs")
print(f"  - {search_result['matches'][0]['file']}:{search_result['matches'][0]['line']}")
print(f"  - {search_result['matches'][1]['file']}:{search_result['matches'][1]['line']}")

# Step 2: Read the files with TODOs
# Claude calls: repo_read
read_result = {
    "files": [
        {"path": "src/auth.py", "content": "...", "success": True},
        {"path": "src/api.py", "content": "...", "success": True},
    ]
}

print("\nStep 2: Read files to understand context")

# Step 3: Use Codex to implement the first TODO
# Claude calls: codex_exec
codex_result = {
    "success": True,
    "output": "Implemented rate limiting in auth.py using token bucket algorithm",
    "changes_made": True
}

print(f"\nStep 3: Called Codex to implement TODO in auth.py")
print(f"  Result: {codex_result['output']}")

# Step 4: Get diff to review changes
# Claude calls: codex_get_diff
diff_result = {
    "success": True,
    "diff": """
--- a/src/auth.py
+++ b/src/auth.py
@@ -40,7 +40,15 @@ def login(username, password):
     if not user or not check_password(password, user.password_hash):
         return None
-    # TODO: Add rate limiting
+    # Rate limiting using token bucket
+    limiter = get_rate_limiter(username)
+    if not limiter.allow_request():
+        raise RateLimitError(f"Too many login attempts for {username}")
+
     return create_session(user)
"""
}

print(f"\nStep 4: Reviewed diff - changes look good")

# Step 5: Run linter to check code quality
# Claude calls: quality_lint
lint_result = {
    "success": True,
    "linter": "ruff",
    "issues_found": 0,
    "output": "All checks passed!"
}

print(f"\nStep 5: Ran linter - {lint_result['issues_found']} issues found")

# Step 6: Run tests to ensure nothing broke
# Claude calls: quality_test
test_result = {
    "success": True,
    "framework": "pytest",
    "tests_run": 45,
    "tests_passed": 45,
    "tests_failed": 0
}

print(f"\nStep 6: Ran tests - {test_result['tests_passed']}/{test_result['tests_run']} passed")

# Step 7: Commit the changes
# Claude calls: git_commit
commit_result = {
    "success": True,
    "commit_hash": "a3f2e1b",
    "error": None
}

print(f"\nStep 7: Committed changes - {commit_result['commit_hash']}")
print("  Message: 'Implement rate limiting for login endpoint'")

# Step 8: Repeat for second TODO
print("\n" + "="*60)
print("Claude repeats Steps 3-7 for the second TODO in api.py...")
print("="*60)

print("\n✅ Workflow Complete!")
print("\nKey Benefits of This Approach:")
print("  1. Claude has FULL VISIBILITY at each step")
print("  2. Can validate and make decisions between operations")
print("  3. Quality gates (lint/test) prevent bad code from being committed")
print("  4. Secret scanning protects against credential leaks")
print("  5. Structured logging creates audit trail")
print("  6. Claude decides WHEN to use Codex vs handling tasks itself")
