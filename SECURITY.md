# Security Policy

## Supported Versions

| Version | Supported |
|---|---|
| `1.0.x` | Yes |
| `0.4.x` | Yes |
| `< 0.4.0` | No |

---

## Threat Model & Safeguards

`win-dev-doctor` inspects local developer environments and provides opt-in remediation for `PATH`, Git settings, `.wslconfig`, listening processes, package caches, and MCP client configs. This section documents what each mutating command can touch and the guardrails in place.

### Privilege Model & Read-Only Defaults

- Diagnostic and inspection commands (`wdd check`, `wdd list`, `wdd ports`, `wdd config`, `wdd setup --status`) never modify system state and run without Administrator elevation.
- When OS permissions block global process enumeration or protected checks, helpers degrade gracefully (e.g., `AccessDenied` falls back to current-process sockets in `list_listening_ports`).
- Operations that touch system-wide registry keys or Defender configuration (`wdd fix --long-paths`, `wdd fix --defender`) require an elevated Administrator terminal; without elevation, `wdd` prints the PowerShell command instead of failing silently.

### `wdd fix` & Rollback (`fixer.py`)

**What it can modify:**
- Default scope is restricted to the current user: `HKCU\Environment\Path` (never machine `HKLM\...\Path`), user `--global` Git config, and (when opted in) `%USERPROFILE%\.wslconfig`.
- `--long-paths` (`HKLM` `LongPathsEnabled=1`) and `--defender` require elevation and explicit flags.

**Safeguards:**
- **Preview & confirmation:** `--dry-run` (and `preview_fixes` in MCP) shows planned changes without modifying state; `fix_environment` in MCP defaults to `dry_run=true`. Interactive execution prompts by default or supports step-by-step approval (`--interactive`), while `--yes` / `-y` / `--non-interactive` opts out for automation.
- **Variable & type preservation:** Unresolved `%VAR%` tokens remain verbatim in user `PATH`, and `write_user_path` selects `REG_EXPAND_SZ` when environment variable references are present.
- **Backups & traversal-safe restore:** Before writing any `PATH`, Git, or `.wslconfig` change, `save_backup()` writes a timestamped snapshot to `~/.win-dev-doctor/backups/backup-<UTC>.json`. `restore_backup()` rejects paths containing `/`, `\`, or `..`, restoring only exact filenames within the backup directory, and `rollback_last_fix()` restores the latest snapshot.

### `wdd kill` (`checks/ports.py`)

**What it can terminate:**
- Processes bound to a specified local TCP port (`wdd kill <port>`, MCP `kill_port`), or processes matching an exact executable name (`wdd kill --name <exe>`).

**Safeguards:**
- **Protected PIDs:** `PID <= 4` (system/kernel processes on Windows) and `os.getpid()` (`wdd` itself) are explicitly refused.
- **Exact name matching:** `--name` rejects path separators (`\`, `/`) and glob characters (`*`, `?`, `[]`), normalizing case and `.exe` suffix on Windows.
- **PID-reuse protection:** `list_named_processes()` captures each target's `(pid, name, create_time)` snapshot, and `stop_named_processes()` verifies `process.create_time() == item.created` immediately before signaling to prevent terminating an unrelated process if the OS recycled the PID between preview and confirmation.
- **Preview, confirmation & graceful signal:** `--dry-run` prints matches without signaling; otherwise `wdd` confirms unless `--yes`, sends graceful `terminate()` first (waiting up to 3s before escalating to `kill()`, unless `--force` is given), and redacts sensitive CLI flags (`--password`, `--token`, `--secret`, `--api-key`, `--apikey`, `--authorization`) in verbose process previews.

### `wdd clean` (`checks/caches.py`)

**What it can delete:**
- Contents inside allowlisted developer cache directories discovered by `scan_caches()` (`pip`, `uv`, `ruff`, `mypy`, `npm`, `npm-roaming`, `pnpm`, `yarn`, `cargo`, `nuget`, `gradle`).

**Safeguards:**
- **Preview & scoping:** `--dry-run` / `--list-only` (and MCP `clean_caches` `dry_run=true` default) reports reclaimable bytes without deleting anything. Deletion can be narrowed via `--target` and `--older-than <days>` and prompts unless `--yes` is passed.
- **Symlink & Windows junction protection:** Traversal uses `lstat()` and `_is_link_like()`—checking both `stat.S_ISLNK` and `stat.FILE_ATTRIBUTE_REPARSE_POINT` because Windows junctions are not always reported as symlinks by `Path.is_symlink()`. Links and junctions are unlinked directly (`_unlink_link_like`) and never entered, preventing deletion outside the cache root.

### MCP Server, Setup & Diagnostic Reports (`mcp_server.py`, `mcp_setup.py`, `reporter.py`)

- **Tool annotations & dry-run defaults:** All mutating MCP tools declare `destructiveHint: true` and default `dry_run` to `true` (`clean_caches`, `fix_environment`, `setup_mcp_client`).
- **Config backups:** `wdd setup` and `setup_mcp_client` write a `.bak` backup copy before updating any client MCP configuration file.
- **Localhost binding:** `wdd mcp --transport http` defaults to loopback (`127.0.0.1`) and emits a prominent warning via `exposure_warning()` when bound to non-loopback or wildcard interfaces (`0.0.0.0`, `::`, `*`), because the lightweight HTTP server has no built-in authentication.
- **Report redaction:** `render_markdown_report`, `render_html_report`, `generate_report`, and `wdd report --share` run `sanitize_text()` (`redact=True` default) to mask the local username, hostname, and common credential/token patterns before sharing bundles.

---

## Reporting a Vulnerability

Please report security vulnerabilities privately via [GitHub Security Advisories](https://github.com/reillywalter/win-dev-doctor/security/advisories/new) instead of opening a public issue.

Include:
- A description of the issue and potential impact
- Steps to reproduce or a minimal proof of concept
- Any suggested remediation if known

We will acknowledge reports within 48 hours and coordinate a fix before public disclosure.
