"""Tests for one-command MCP client config registration."""

from __future__ import annotations

import json
from pathlib import Path

from win_dev_doctor.mcp_setup import configure_client, detect_installed_clients, resolve_client_path


def test_configure_claude_code_adds_and_preserves_existing_servers(tmp_path: Path) -> None:
    cfg = tmp_path / ".mcp.json"
    cfg.write_text(json.dumps({"mcpServers": {"other": {"command": "npx"}}}), encoding="utf-8")

    dry = configure_client("claude-code", cwd=tmp_path, dry_run=True)
    assert dry.status == "added"
    assert "win-dev-doctor" not in json.loads(cfg.read_text(encoding="utf-8"))["mcpServers"]

    res = configure_client("claude-code", cwd=tmp_path, dry_run=False)
    assert res.status == "added"
    assert res.backup_path == tmp_path / ".mcp.json.bak"
    assert res.backup_path.exists()

    saved = json.loads(cfg.read_text(encoding="utf-8"))
    assert "other" in saved["mcpServers"]
    assert saved["mcpServers"]["win-dev-doctor"] == {
        "command": "uvx",
        "args": ["--from", "win-dev-doctor", "wdd", "mcp"],
    }

    again = configure_client("claude-code", cwd=tmp_path, dry_run=False)
    assert again.status == "unchanged"


def test_configure_vscode_uses_servers_key_and_stdio_type(tmp_path: Path) -> None:
    res = configure_client("vscode", use_uvx=False, cwd=tmp_path, dry_run=False)
    assert res.status == "added"
    cfg = tmp_path / ".vscode" / "mcp.json"
    saved = json.loads(cfg.read_text(encoding="utf-8"))
    assert saved["servers"]["win-dev-doctor"] == {
        "type": "stdio",
        "command": "wdd",
        "args": ["mcp"],
    }


def test_remove_client_entry(tmp_path: Path) -> None:
    configure_client("cursor", home=tmp_path, dry_run=False)
    removed = configure_client("cursor", home=tmp_path, remove=True, dry_run=False)
    assert removed.status == "removed"
    saved = json.loads((tmp_path / ".cursor" / "mcp.json").read_text(encoding="utf-8"))
    assert "win-dev-doctor" not in saved["mcpServers"]


def test_invalid_json_returns_error_without_overwriting(tmp_path: Path) -> None:
    cfg = tmp_path / ".mcp.json"
    cfg.write_text("{not valid json", encoding="utf-8")
    res = configure_client("claude-code", cwd=tmp_path, dry_run=False)
    assert res.status == "error"
    assert cfg.read_text(encoding="utf-8") == "{not valid json"


def test_detect_installed_clients(tmp_path: Path) -> None:
    (tmp_path / ".cursor").mkdir()
    (tmp_path / ".mcp.json").write_text("{}", encoding="utf-8")
    found = detect_installed_clients(home=tmp_path, cwd=tmp_path)
    assert "cursor" in found
    assert "claude-code" in found


def test_configure_windsurf_writes_mcp_servers_entry(tmp_path: Path) -> None:
    cfg = tmp_path / ".codeium" / "windsurf" / "mcp_config.json"
    cfg.parent.mkdir(parents=True)
    cfg.write_text(json.dumps({"mcpServers": {"other": {"command": "npx"}}}), encoding="utf-8")

    dry = configure_client("windsurf", home=tmp_path, dry_run=True)
    assert dry.status == "added"
    assert dry.config_path == cfg
    assert "win-dev-doctor" not in json.loads(cfg.read_text(encoding="utf-8"))["mcpServers"]

    res = configure_client("windsurf", home=tmp_path, dry_run=False)
    assert res.status == "added"
    assert res.backup_path == cfg.with_suffix(".json.bak")
    assert res.backup_path.exists()

    saved = json.loads(cfg.read_text(encoding="utf-8"))
    assert "other" in saved["mcpServers"]
    assert saved["mcpServers"]["win-dev-doctor"] == {
        "command": "uvx",
        "args": ["--from", "win-dev-doctor", "wdd", "mcp"],
    }
    assert configure_client("windsurf", home=tmp_path, dry_run=False).status == "unchanged"


def test_configure_zed_uses_context_servers_with_custom_source(tmp_path: Path) -> None:
    cfg = resolve_client_path("zed", home=tmp_path)
    cfg.parent.mkdir(parents=True)
    cfg.write_text(json.dumps({"theme": "One Dark"}), encoding="utf-8")

    res = configure_client("zed", use_uvx=False, home=tmp_path, dry_run=False)
    assert res.status == "added"

    saved = json.loads(cfg.read_text(encoding="utf-8"))
    assert saved["theme"] == "One Dark"
    assert saved["context_servers"]["win-dev-doctor"] == {
        "source": "custom",
        "command": "wdd",
        "args": ["mcp"],
    }


def test_configure_zed_with_jsonc_comments_does_not_overwrite(tmp_path: Path) -> None:
    cfg = resolve_client_path("zed", home=tmp_path)
    cfg.parent.mkdir(parents=True)
    original = '// Zed settings\n{"theme": "One Dark"}\n'
    cfg.write_text(original, encoding="utf-8")

    res = configure_client("zed", home=tmp_path, dry_run=False)
    assert res.status == "error"
    assert cfg.read_text(encoding="utf-8") == original


def test_configure_cline_remove_entry(tmp_path: Path) -> None:
    cfg = resolve_client_path("cline", home=tmp_path)
    assert cfg.name == "cline_mcp_settings.json"
    assert "saoudrizwan.claude-dev" in cfg.parts

    added = configure_client("cline", home=tmp_path, dry_run=False)
    assert added.status == "added"
    assert "win-dev-doctor" in json.loads(cfg.read_text(encoding="utf-8"))["mcpServers"]

    removed = configure_client("cline", remove=True, home=tmp_path, dry_run=False)
    assert removed.status == "removed"
    assert json.loads(cfg.read_text(encoding="utf-8"))["mcpServers"] == {}


def test_detect_new_clients_from_parent_directories(tmp_path: Path) -> None:
    (tmp_path / ".codeium" / "windsurf").mkdir(parents=True)
    resolve_client_path("zed", home=tmp_path).parent.mkdir(parents=True)
    found = detect_installed_clients(home=tmp_path, cwd=tmp_path)
    assert "windsurf" in found
    assert "zed" in found
    assert "cline" not in found
