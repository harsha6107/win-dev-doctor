"""Configure MCP client config files for win-dev-doctor with safe backups."""

from __future__ import annotations

import json
import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class ClientSpec:
    id: str
    name: str
    root_key: str
    include_stdio_type: bool = False
    # Extra static keys merged into the server entry (e.g. Zed's ``source: custom``).
    entry_extras: tuple[tuple[str, str], ...] = ()


CLIENTS: dict[str, ClientSpec] = {
    "claude-desktop": ClientSpec("claude-desktop", "Claude Desktop", "mcpServers"),
    "claude-code": ClientSpec("claude-code", "Claude Code (.mcp.json)", "mcpServers"),
    "cursor": ClientSpec("cursor", "Cursor", "mcpServers"),
    "vscode": ClientSpec("vscode", "VS Code (.vscode/mcp.json)", "servers", include_stdio_type=True),
    "windsurf": ClientSpec("windsurf", "Windsurf", "mcpServers"),
    "zed": ClientSpec("zed", "Zed", "context_servers", entry_extras=(("source", "custom"),)),
    "cline": ClientSpec("cline", "Cline (VS Code)", "mcpServers"),
}


@dataclass(slots=True)
class SetupAction:
    client_id: str
    client_name: str
    config_path: Path
    status: str  # "added" | "updated" | "unchanged" | "removed" | "not_found" | "error"
    backup_path: Path | None = None
    error: str | None = None


def resolve_client_path(client_id: str, *, home: Path | None = None, cwd: Path | None = None) -> Path:
    """Return the MCP config path for a supported AI client."""
    base_home = home or Path.home()
    base_cwd = cwd or Path.cwd()

    if client_id == "claude-desktop":
        if sys.platform == "win32":
            appdata = Path(os.environ.get("APPDATA") or (base_home / "AppData" / "Roaming"))
            return appdata / "Claude" / "claude_desktop_config.json"
        if sys.platform == "darwin":
            return base_home / "Library" / "Application Support" / "Claude" / "claude_desktop_config.json"
        return base_home / ".config" / "Claude" / "claude_desktop_config.json"

    if client_id == "claude-code":
        return base_cwd / ".mcp.json"

    if client_id == "cursor":
        return base_home / ".cursor" / "mcp.json"

    if client_id == "vscode":
        return base_cwd / ".vscode" / "mcp.json"

    if client_id == "windsurf":
        return base_home / ".codeium" / "windsurf" / "mcp_config.json"

    if client_id == "zed":
        if sys.platform == "win32":
            appdata = Path(os.environ.get("APPDATA") or (base_home / "AppData" / "Roaming"))
            return appdata / "Zed" / "settings.json"
        return base_home / ".config" / "zed" / "settings.json"

    if client_id == "cline":
        if sys.platform == "win32":
            appdata = Path(os.environ.get("APPDATA") or (base_home / "AppData" / "Roaming"))
            user_dir = appdata / "Code" / "User"
        elif sys.platform == "darwin":
            user_dir = base_home / "Library" / "Application Support" / "Code" / "User"
        else:
            user_dir = base_home / ".config" / "Code" / "User"
        return user_dir / "globalStorage" / "saoudrizwan.claude-dev" / "settings" / "cline_mcp_settings.json"

    raise ValueError(f"Unsupported client: {client_id}")


def detect_installed_clients(*, home: Path | None = None, cwd: Path | None = None) -> list[str]:
    """Return client IDs whose config file or parent app directory already exists."""
    detected: list[str] = []
    for cid in ("claude-desktop", "cursor", "claude-code", "vscode", "windsurf", "zed", "cline"):
        cfg_path = resolve_client_path(cid, home=home, cwd=cwd)
        if cid == "claude-code":
            if cfg_path.exists():
                detected.append(cid)
        elif cfg_path.exists() or cfg_path.parent.is_dir():
            detected.append(cid)
    return detected


def build_server_entry(spec: ClientSpec, *, use_uvx: bool = True) -> dict[str, Any]:
    """Build the JSON server entry for `win-dev-doctor`."""
    if use_uvx:
        entry: dict[str, Any] = {
            "command": "uvx",
            "args": ["--from", "win-dev-doctor", "wdd", "mcp"],
        }
    else:
        entry = {
            "command": "wdd",
            "args": ["mcp"],
        }
    if spec.include_stdio_type:
        return {"type": "stdio", **entry}
    if spec.entry_extras:
        return {**dict(spec.entry_extras), **entry}
    return entry


def _read_config(path: Path, spec: ClientSpec) -> tuple[dict[str, Any], dict[str, Any]]:
    raw = path.read_text(encoding="utf-8-sig")
    data = json.loads(raw) if raw.strip() else {}
    if not isinstance(data, dict):
        raise ValueError("Expected top-level JSON object.")
    servers = data.get(spec.root_key)
    if servers is None:
        servers = {}
    if not isinstance(servers, dict):
        raise ValueError(f"Expected `{spec.root_key}` to be a JSON object.")
    return data, servers


def registration_status(client_id: str) -> tuple[str, str]:
    """Inspect a client's registration without starting its launcher or changing its config."""
    path = resolve_client_path(client_id)
    try:
        _, servers = _read_config(path, CLIENTS[client_id])
    except FileNotFoundError:
        return "missing", "No config file"
    except (OSError, ValueError) as exc:
        return "error", str(exc)

    if "win-dev-doctor" not in servers:
        return "missing", "No win-dev-doctor entry"
    entry = servers["win-dev-doctor"]
    command = entry.get("command") if isinstance(entry, dict) else None
    if not isinstance(command, str) or not command.strip():
        return "error", "Expected a launcher command"
    try:
        resolved = shutil.which(command)
    except (OSError, ValueError) as exc:
        return "error", str(exc)
    return ("registered", resolved) if resolved else ("stale", f"Launcher not found: {command}")


def configure_client(
    client_id: str,
    *,
    use_uvx: bool = True,
    remove: bool = False,
    dry_run: bool = True,
    home: Path | None = None,
    cwd: Path | None = None,
) -> SetupAction:
    """Add, update, or remove `win-dev-doctor` in a single client's MCP config."""
    spec = CLIENTS[client_id]
    cfg_path = resolve_client_path(client_id, home=home, cwd=cwd)

    try:
        data, servers = _read_config(cfg_path, spec)
    except FileNotFoundError:
        if remove:
            return SetupAction(
                client_id=client_id,
                client_name=spec.name,
                config_path=cfg_path,
                status="not_found",
            )
        data, servers = {}, {}
    except (OSError, ValueError) as exc:
        return SetupAction(
            client_id=client_id,
            client_name=spec.name,
            config_path=cfg_path,
            status="error",
            error=f"Invalid or unreadable config: {exc}",
        )

    if remove:
        if "win-dev-doctor" not in servers:
            return SetupAction(
                client_id=client_id,
                client_name=spec.name,
                config_path=cfg_path,
                status="unchanged",
            )
        updated = dict(data)
        new_servers = dict(servers)
        del new_servers["win-dev-doctor"]
        updated[spec.root_key] = new_servers
        status = "removed"
    else:
        desired = build_server_entry(spec, use_uvx=use_uvx)
        existing = servers.get("win-dev-doctor")
        if existing == desired:
            return SetupAction(
                client_id=client_id,
                client_name=spec.name,
                config_path=cfg_path,
                status="unchanged",
            )
        updated = dict(data)
        new_servers = dict(servers)
        new_servers["win-dev-doctor"] = desired
        updated[spec.root_key] = new_servers
        status = "updated" if existing is not None else "added"

    if dry_run:
        return SetupAction(client_id=client_id, client_name=spec.name, config_path=cfg_path, status=status)

    backup_path: Path | None = None
    if cfg_path.exists():
        backup_path = cfg_path.with_suffix(cfg_path.suffix + ".bak")
        shutil.copy2(cfg_path, backup_path)
    else:
        cfg_path.parent.mkdir(parents=True, exist_ok=True)

    cfg_path.write_text(json.dumps(updated, indent=2) + "\n", encoding="utf-8")
    return SetupAction(
        client_id=client_id,
        client_name=spec.name,
        config_path=cfg_path,
        status=status,
        backup_path=backup_path,
    )
