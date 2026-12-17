# Model Context Protocol (MCP) Reference

`win-dev-doctor` ships a zero-dependency Model Context Protocol server (`wdd mcp`) exposing diagnostic tools, read-only resources, and guided troubleshooting prompts to AI coding clients.

## Starting the Server

| Mode | Command | Endpoints / Behaviour |
| :--- | :--- | :--- |
| **stdio** *(default)* | `wdd mcp` | Reads newline-delimited JSON-RPC 2.0 requests from stdin and writes responses to stdout. Suitable for `uvx` and IDE client launchers. |
| **HTTP** | `wdd mcp --transport http --host 127.0.0.1 --port 8765` | Serves JSON-RPC 2.0 via `POST /mcp` (or `POST /`) and health status via `GET /health`. Emits an exposure warning when `--host` is non-loopback. |

Supported MCP protocol versions in `initialize`: `2025-11-25`, `2025-06-18`, `2025-03-26`, and `2024-11-05`.

---

## MCP Tools

All mutating tools default to `dry_run=true` where applicable and declare standard MCP `annotations` (`readOnlyHint`, `destructiveHint`).

| Tool | `readOnlyHint` | `destructiveHint` | Parameters | Description |
| :--- | :--- | :--- | :--- | :--- |
| `run_health_check` | `true` | `false` | `only` (`string`, optional) | Run modular Windows environment diagnostics, optionally filtered by comma-separated check IDs (e.g. `"path,env,long-paths,ports"`). |
| `inspect_path` | `true` | `false` | *(none)* | Audit `PATH` for missing directories, duplicates, and shadowed executables. |
| `list_ports` | `true` | `false` | `all_ports` (`boolean`, optional), `port` (`integer`, optional) | List active listening TCP ports and owning process metadata (`PID`, name, executable). |
| `kill_port` | `false` | `true` | `port` (`integer`, **required**), `force` (`boolean`, optional) | Terminate the process listening on a local TCP port (`terminator` graceful first unless `force=true`). |
| `scan_caches` | `true` | `false` | *(none)* | Measure reclaimable space in `pip`, `uv`, `npm`, `pnpm`, `yarn`, `cargo`, `ruff`, `gradle`, and `nuget` caches. |
| `clean_caches` | `false` | `true` | `targets` (`array[string]`, optional), `dry_run` (`boolean`, default `true`) | Preview or clean developer cache directories; empties or omitted `targets` match all discovered caches. |
| `preview_fixes` | `true` | `false` | `fix_path` (`boolean`, default `true`), `fix_git` (`boolean`, default `true`) | Dry-run preview of user `PATH` cleanup and recommended Windows Git settings without modifying state. |
| `fix_environment` | `false` | `true` | `dry_run` (`boolean`, default `true`), `fix_path` (`boolean`, default `true`), `fix_git` (`boolean`, default `true`) | Preview or apply user `PATH` and Git fixes; applying writes a timestamped backup for `rollback_last_fix`. |
| `rollback_last_fix` | `false` | `true` | *(none)* | Restore user `PATH` and Git settings from the most recent backup written by `wdd fix` / `fix_environment`. |
| `generate_report` | `false` | `false` | `format` (`"md"` \| `"html"`), `only` (`string`, optional), `redact` (`boolean`, default `true`), `output_path` (`string`, optional) | Generate a Markdown or standalone HTML diagnostic report (redacting local usernames by default) and optionally write it to `output_path`. |
| `setup_mcp_client` | `false` | `true` | `client` (`string`, **required**), `runner` (`"uvx"` \| `"wdd"`, default `"uvx"`), `dry_run` (`boolean`, default `true`) | Preview or register `win-dev-doctor` in a supported client config file (creating a `.bak` backup before writing). |

---

## MCP Resources

`resources/list` and `resources/read` expose read-only environment snapshots:

| URI | Name | MIME Type | Contents |
| :--- | :--- | :--- | :--- |
| `wdd://report` | Diagnostic Report | `application/json` | Full JSON output from `run_health_check`. |
| `win-dev-doctor://report` | Markdown Diagnostic Report | `text/markdown` | Redacted Markdown summary across all discovered checks. |
| `win-dev-doctor://path` | PATH Audit | `application/json` | Missing `PATH` directories, duplicates, and shadowed executables. |

---

## MCP Prompts

`prompts/list` and `prompts/get` provide three guided diagnostic workflows (all take no arguments):

| Prompt | Description | Guided Workflow |
| :--- | :--- | :--- |
| `troubleshoot-port` | Find out which process is using a local TCP port. | Calls `list_ports` for the requested port, displays process and PID, and explains options before terminating anything. |
| `fix-windows-path` | Inspect PATH and preview repairs to missing or duplicate entries. | Combines `inspect_path` and `preview_fixes` (`fix_path=true, fix_git=false`) to explain planned `PATH` changes. |
| `clean-dev-disk` | Find large developer caches and preview the space a cleanup would reclaim. | Runs `scan_caches` followed by `clean_caches` with `dry_run=true` before requesting user confirmation. |

---

## Client Configuration (`wdd setup`)

Use `wdd setup` to inspect or update supported client configs (writes a `.bak` backup first):

```powershell
wdd setup --list                       # List supported clients and registration status
wdd setup --status                     # Inspect registrations without modifying files
wdd setup --dry-run                    # Preview config edits
wdd setup                              # Register detected clients (via `uvx` by default)
wdd setup --client cursor,vscode       # Target specific clients
wdd setup --runner wdd                 # Use local `wdd` binary instead of `uvx`
wdd setup --remove                     # Remove `win-dev-doctor` entries
```

### Supported Clients & Config Formats

All 9 clients registered in [`CLIENTS`](../src/win_dev_doctor/mcp_setup.py):

| Client ID | Name | Windows Config Path | Root Key | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `claude-desktop` | Claude Desktop | `%APPDATA%\Claude\claude_desktop_config.json` | `mcpServers` | `~/Library/Application Support/Claude/...` on macOS, `~/.config/Claude/...` on Linux |
| `claude-code` | Claude Code | `<project>\.mcp.json` | `mcpServers` | Project-scoped |
| `cursor` | Cursor | `%USERPROFILE%\.cursor\mcp.json` | `mcpServers` | Global config |
| `vscode` | VS Code | `<project>\.vscode\mcp.json` | `servers` | Includes `"type": "stdio"` |
| `windsurf` | Windsurf | `%USERPROFILE%\.codeium\windsurf\mcp_config.json` | `mcpServers` | Global config |
| `zed` | Zed | `%APPDATA%\Zed\settings.json` | `context_servers` | `~/.config/zed/settings.json` on macOS/Linux; tolerates JSONC comments |
| `cline` | Cline for VS Code | `%APPDATA%\Code\User\globalStorage\saoudrizwan.claude-dev\settings\cline_mcp_settings.json` | `mcpServers` | Sets `"disabled": false, "autoApprove": []` |
| `roo-code` | Roo Code for VS Code | `%APPDATA%\Code\User\globalStorage\rooveterinaryinc.roo-cline\settings\mcp_settings.json` | `mcpServers` | Sets `"disabled": false, "alwaysAllow": []` |
| `gemini-cli` | Gemini CLI | `%USERPROFILE%\.gemini\settings.json` | `mcpServers` | Global config |

### Manual Configuration Examples

**Standard `mcpServers` format** (`claude-desktop`, `claude-code`, `cursor`, `windsurf`, `gemini-cli`):

```json
{
  "mcpServers": {
    "win-dev-doctor": {
      "command": "uvx",
      "args": ["--from", "win-dev-doctor", "wdd", "mcp"]
    }
  }
}
```

**VS Code (`vscode`, `.vscode/mcp.json`)**:

```json
{
  "servers": {
    "win-dev-doctor": {
      "type": "stdio",
      "command": "uvx",
      "args": ["--from", "win-dev-doctor", "wdd", "mcp"]
    }
  }
}
```

**Zed (`zed`, `settings.json`)**:

```json
{
  "context_servers": {
    "win-dev-doctor": {
      "command": "uvx",
      "args": ["--from", "win-dev-doctor", "wdd", "mcp"]
    }
  }
}
```

**Cline (`cline`) & Roo Code (`roo-code`)**:

```json
{
  "mcpServers": {
    "win-dev-doctor": {
      "command": "uvx",
      "args": ["--from", "win-dev-doctor", "wdd", "mcp"],
      "disabled": false,
      "autoApprove": []
    }
  }
}
```

For `roo-code`, replace `"autoApprove": []` with `"alwaysAllow": []`.
