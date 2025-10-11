# Project Instructions for Claude

## Overview
This is the claude-codex-mcp project - an MCP server that provides granular code operation tools with quality gates and security features.

## MCP Tools Available
You have access to specialized MCP tools via the `claude-codex-mcp` server. **Always prefer these MCP tools over standard tools** for the following operations:

### Repository Operations (Use These First!)
- **`mcp__claude-codex-mcp__repo_read`**: Read multiple files at once (more efficient than Read tool)
- **`mcp__claude-codex-mcp__repo_search`**: Fast ripgrep-based code search (use instead of Grep)
- **`mcp__claude-codex-mcp__repo_write`**: Write files with automatic secret scanning and path validation

### Git Operations
- **`mcp__claude-codex-mcp__git_status`**: Get current git status
- **`mcp__claude-codex-mcp__git_diff`**: View changes
- **`mcp__claude-codex-mcp__git_commit`**: Create commits
- **`mcp__claude-codex-mcp__git_log`**: View commit history

### Quality Tools
- **`mcp__claude-codex-mcp__quality_lint`**: Run linters (ruff, eslint, pylint, flake8)
- **`mcp__claude-codex-mcp__quality_test`**: Run tests (pytest, jest, mocha, cargo)

### Codex Integration (Optional)
- **`mcp__claude-codex-mcp__codex_exec`**: Delegate complex code generation to Codex CLI
- **`mcp__claude-codex-mcp__codex_get_diff`**: Review Codex changes

### Artifact Tools
- **`mcp__claude-codex-mcp__artifact_download`**: Download CI artifacts
- **`mcp__claude-codex-mcp__artifact_parse_junit`**: Parse JUnit test reports

## Workflow Guidelines

### When Reading Code
1. Use `repo_search` to find relevant files
2. Use `repo_read` to read multiple files in parallel
3. Don't use standard Read/Grep tools unless MCP tools fail

### When Writing Code
1. Use `repo_write` with appropriate mode (create/overwrite/append)
2. The tool automatically scans for secrets before writing
3. Run `quality_lint` on changed files before committing
4. Run `quality_test` to verify tests pass

### When Making Commits
1. Use `git_status` to see what's changed
2. Use `git_diff` to review changes
3. Use `git_commit` to create commits (files are auto-staged)
4. Follow conventional commit message format

### For Complex Code Generation
1. For large refactoring or new features, consider using `codex_exec`
2. Always review with `codex_get_diff` before accepting
3. Run quality checks after Codex makes changes

## Example Workflows

### Find and Fix TODOs
```
1. repo_search(pattern="TODO:|FIXME:")
2. repo_read(paths=[files with TODOs])
3. Make fixes using repo_write
4. quality_lint + quality_test
5. git_commit
```

### Add New Feature
```
1. repo_search to understand existing code
2. repo_read to load context files
3. codex_exec or write code manually with repo_write
4. quality_lint + quality_test
5. git_diff to review
6. git_commit
```

### Debug CI Failures
```
1. artifact_download(url=ci_artifact_url)
2. artifact_parse_junit to find failures
3. repo_search to locate failing code
4. repo_read to understand context
5. Fix and verify with quality_test
```

## Project Structure
- `src/` - Main MCP server code
- `src/tools/` - Individual tool implementations
- `src/utils/` - Security, logging, config utilities
- `examples/` - Example workflows
- `tests/` - Test files (use pytest)
- `.env` - Security and configuration settings

## Development Standards
- **Linting**: Use ruff for Python code
- **Testing**: Use pytest, maintain test coverage
- **Security**: All writes are scanned for secrets automatically
- **Path validation**: Only allowed paths can be accessed (see .env)

## Important Notes
- MCP tools provide security features (secret scanning, path validation)
- All operations are logged to `logs/bridge.jsonl` for audit trail
- The server runs in the same environment as Claude Code
- REPO_ROOT environment variable controls which repository the tools operate on
