#!/usr/bin/env python3
"""
Claude-Codex MCP Server

A Model Context Protocol (MCP) server that provides Claude with granular control
over code operations, quality checks, and CI/CD workflows.
"""

import asyncio
import os
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent

from .tools.artifacts import ArtifactTools
from .tools.codex import CodexTools
from .tools.git_ops import GitTools
from .tools.quality import QualityTools
from .tools.repo import RepoTools
from .utils.logger import get_logger

# Initialize server and tools
server = Server("claude-codex-mcp")
logger = get_logger()

# Get repo root from env or cwd
repo_root = os.getenv("REPO_ROOT", os.getcwd())

# Initialize tool instances
repo_tools = RepoTools(repo_root)
codex_tools = CodexTools(repo_root)
quality_tools = QualityTools(repo_root)
artifact_tools = ArtifactTools(repo_root)
git_tools = GitTools(repo_root)


@server.list_tools()
async def list_tools() -> list[Tool]:
    """List all available tools."""
    return [
        # Repository tools
        Tool(
            name="repo_read",
            description="Read multiple files from the repository",
            inputSchema={
                "type": "object",
                "properties": {
                    "paths": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of file paths to read (relative to repo root)",
                    }
                },
                "required": ["paths"],
            },
        ),
        Tool(
            name="repo_search",
            description="Search repository files using ripgrep regex patterns",
            inputSchema={
                "type": "object",
                "properties": {
                    "pattern": {
                        "type": "string",
                        "description": "Regex pattern to search for",
                    },
                    "globs": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Optional glob patterns to filter files (e.g., ['*.py', '*.js'])",
                    },
                },
                "required": ["pattern"],
            },
        ),
        Tool(
            name="repo_write",
            description="Write content to a file with security validation (secret scanning, path checks)",
            inputSchema={
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "File path relative to repo root",
                    },
                    "content": {
                        "type": "string",
                        "description": "Content to write",
                    },
                    "mode": {
                        "type": "string",
                        "enum": ["overwrite", "append", "create"],
                        "description": "Write mode: overwrite, append, or create (fails if exists)",
                        "default": "overwrite",
                    },
                },
                "required": ["path", "content"],
            },
        ),
        # Codex tools
        Tool(
            name="codex_exec",
            description="Execute Codex CLI for code generation/editing. Use for complex code tasks.",
            inputSchema={
                "type": "object",
                "properties": {
                    "instruction": {
                        "type": "string",
                        "description": "Task instruction for Codex",
                    },
                    "context_files": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Optional list of files to provide as context",
                    },
                    "cwd": {
                        "type": "string",
                        "description": "Working directory relative to repo root",
                    },
                    "model": {
                        "type": "string",
                        "description": "Model to use (e.g., 'o1', 'o4-mini')",
                    },
                    "sandbox": {
                        "type": "string",
                        "enum": ["read-only", "workspace-write", "danger-full-access"],
                        "description": "Sandbox mode for Codex execution",
                        "default": "workspace-write",
                    },
                },
                "required": ["instruction"],
            },
        ),
        Tool(
            name="codex_get_diff",
            description="Get git diff of changes made by Codex",
            inputSchema={
                "type": "object",
                "properties": {
                    "cwd": {
                        "type": "string",
                        "description": "Working directory relative to repo root",
                    }
                },
            },
        ),
        # Quality tools
        Tool(
            name="quality_lint",
            description="Run linter on specified files to check code quality",
            inputSchema={
                "type": "object",
                "properties": {
                    "globs": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "File patterns to lint (e.g., ['src/**/*.py'])",
                    },
                    "linter": {
                        "type": "string",
                        "enum": ["auto", "ruff", "eslint", "pylint", "flake8"],
                        "description": "Linter to use (auto-detects if not specified)",
                        "default": "auto",
                    },
                },
                "required": ["globs"],
            },
        ),
        Tool(
            name="quality_test",
            description="Run tests with specified test framework",
            inputSchema={
                "type": "object",
                "properties": {
                    "selectors": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Test selectors (files, directories, or patterns)",
                    },
                    "framework": {
                        "type": "string",
                        "enum": ["auto", "pytest", "jest", "mocha", "cargo"],
                        "description": "Test framework (auto-detects if not specified)",
                        "default": "auto",
                    },
                },
            },
        ),
        # Artifact tools
        Tool(
            name="artifact_download",
            description="Download and extract CI artifacts (e.g., test reports, build outputs)",
            inputSchema={
                "type": "object",
                "properties": {
                    "url": {
                        "type": "string",
                        "description": "URL to download artifact from",
                    },
                    "extract_to": {
                        "type": "string",
                        "description": "Directory to extract to (relative to repo root)",
                        "default": "artifacts",
                    },
                },
                "required": ["url"],
            },
        ),
        Tool(
            name="artifact_parse_junit",
            description="Parse JUnit XML test reports and extract test results",
            inputSchema={
                "type": "object",
                "properties": {
                    "glob_pattern": {
                        "type": "string",
                        "description": "Glob pattern to find XML files (e.g., 'artifacts/**/*.xml')",
                    }
                },
                "required": ["glob_pattern"],
            },
        ),
        # Git tools
        Tool(
            name="git_status",
            description="Get current git status (branch, staged, modified, untracked files)",
            inputSchema={"type": "object", "properties": {}},
        ),
        Tool(
            name="git_diff",
            description="Get git diff of changes",
            inputSchema={
                "type": "object",
                "properties": {
                    "ref": {
                        "type": "string",
                        "description": "Reference to diff against (e.g., 'HEAD', 'main')",
                    },
                    "staged": {
                        "type": "boolean",
                        "description": "Show only staged changes",
                        "default": False,
                    },
                },
            },
        ),
        Tool(
            name="git_commit",
            description="Create a git commit with specified message",
            inputSchema={
                "type": "object",
                "properties": {
                    "message": {
                        "type": "string",
                        "description": "Commit message",
                    },
                    "files": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Optional list of files to commit (commits all staged if not specified)",
                    },
                },
                "required": ["message"],
            },
        ),
        Tool(
            name="git_log",
            description="Get recent commit history",
            inputSchema={
                "type": "object",
                "properties": {
                    "count": {
                        "type": "number",
                        "description": "Number of commits to retrieve",
                        "default": 10,
                    }
                },
            },
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: Any) -> list[TextContent]:
    """Handle tool calls."""
    import json

    try:
        # Repository tools
        if name == "repo_read":
            result = repo_tools.read(arguments["paths"])

        elif name == "repo_search":
            result = repo_tools.search(
                arguments["pattern"], arguments.get("globs")
            )

        elif name == "repo_write":
            result = repo_tools.write(
                arguments["path"],
                arguments["content"],
                arguments.get("mode", "overwrite"),
            )

        # Codex tools
        elif name == "codex_exec":
            result = codex_tools.exec(
                arguments["instruction"],
                arguments.get("context_files"),
                arguments.get("cwd"),
                arguments.get("model"),
                arguments.get("sandbox", "workspace-write"),
            )

        elif name == "codex_get_diff":
            result = codex_tools.get_diff(arguments.get("cwd"))

        # Quality tools
        elif name == "quality_lint":
            result = quality_tools.lint(
                arguments["globs"], arguments.get("linter", "auto")
            )

        elif name == "quality_test":
            result = quality_tools.test(
                arguments.get("selectors"), arguments.get("framework", "auto")
            )

        # Artifact tools
        elif name == "artifact_download":
            result = await artifact_tools.download(
                arguments["url"], arguments.get("extract_to", "artifacts")
            )

        elif name == "artifact_parse_junit":
            result = artifact_tools.parse_junit(arguments["glob_pattern"])

        # Git tools
        elif name == "git_status":
            result = git_tools.status()

        elif name == "git_diff":
            result = git_tools.diff(
                arguments.get("ref"), arguments.get("staged", False)
            )

        elif name == "git_commit":
            result = git_tools.commit(
                arguments["message"], arguments.get("files")
            )

        elif name == "git_log":
            result = git_tools.log(arguments.get("count", 10))

        else:
            raise ValueError(f"Unknown tool: {name}")

        # Log the tool call
        logger.log_tool_call(name, arguments, result=result)

        # Format result as JSON
        return [TextContent(type="text", text=json.dumps(result, indent=2))]

    except Exception as e:
        error_msg = f"Error executing {name}: {str(e)}"
        logger.log_tool_call(name, arguments, error=error_msg)
        return [TextContent(type="text", text=json.dumps({"error": error_msg}))]


async def main():
    """Run the MCP server."""
    logger.log("server", "startup", "started", {"repo_root": repo_root})

    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())

    logger.log("server", "shutdown", "success", {})


if __name__ == "__main__":
    asyncio.run(main())
