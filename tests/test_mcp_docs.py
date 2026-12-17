"""Verify that docs/MCP.md documents every exposed MCP tool, resource, prompt, and client."""

from __future__ import annotations

from pathlib import Path

from win_dev_doctor.mcp_server import _MCP_RESOURCES, MCP_PROMPTS, MCP_TOOLS
from win_dev_doctor.mcp_setup import CLIENTS

MCP_DOC = Path(__file__).resolve().parents[1] / "docs" / "MCP.md"


def test_mcp_docs_cover_all_tools_resources_prompts_and_clients() -> None:
    content = MCP_DOC.read_text(encoding="utf-8")

    for tool in MCP_TOOLS:
        assert f"`{tool['name']}`" in content

    for uri in _MCP_RESOURCES:
        assert f"`{uri}`" in content

    for prompt in MCP_PROMPTS:
        assert f"`{prompt}`" in content

    for client_id in CLIENTS:
        assert f"`{client_id}`" in content
