"""Tests for the zero-dependency MCP stdio server."""

from __future__ import annotations

import io
import json

import pytest

from win_dev_doctor.mcp_server import handle_jsonrpc_message, serve_stdio


def test_mcp_initialize_and_tools_list() -> None:
    init_resp = handle_jsonrpc_message(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2025-11-25", "capabilities": {}},
        }
    )
    assert init_resp is not None
    assert init_resp["result"]["protocolVersion"] == "2025-11-25"
    assert init_resp["result"]["serverInfo"]["name"] == "win-dev-doctor"
    assert "prompts" in init_resp["result"]["capabilities"]

    # Notification must return None
    assert handle_jsonrpc_message({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None

    list_resp = handle_jsonrpc_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert list_resp is not None
    tool_names = {t["name"] for t in list_resp["result"]["tools"]}
    assert {
        "run_health_check",
        "inspect_path",
        "list_ports",
        "kill_port",
        "scan_caches",
        "clean_caches",
    }.issubset(tool_names)


def test_list_and_get_troubleshooting_prompts() -> None:
    listed = handle_jsonrpc_message({"jsonrpc": "2.0", "id": 1, "method": "prompts/list"})
    assert listed is not None
    prompts = {p["name"]: p for p in listed["result"]["prompts"]}
    expected_tools = {
        "troubleshoot-port": "list_ports",
        "fix-windows-path": "inspect_path",
        "clean-dev-disk": "scan_caches",
    }
    assert prompts.keys() >= expected_tools.keys()
    for name, tool in expected_tools.items():
        result = handle_jsonrpc_message(
            {"jsonrpc": "2.0", "id": 2, "method": "prompts/get", "params": {"name": name}}
        )
        assert result is not None and result["id"] == 2
        assert result["result"]["description"] == prompts[name]["description"]
        (message,) = result["result"]["messages"]
        assert message["role"] == "user"
        assert message["content"]["type"] == "text"
        assert tool in message["content"]["text"]


@pytest.mark.parametrize(
    "params", [{}, {"name": "missing"}, {"name": "clean-dev-disk", "arguments": {"extra": "value"}}]
)
def test_invalid_prompt_request(params) -> None:
    response = handle_jsonrpc_message(
        {"jsonrpc": "2.0", "id": 4, "method": "prompts/get", "params": params}
    )
    assert response is not None and response["id"] == 4
    assert response["error"]["code"] == -32602


def test_mcp_tools_call_run_health_check_and_inspect_path() -> None:
    resp = handle_jsonrpc_message(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "run_health_check", "arguments": {"only": "path,env"}},
        }
    )
    assert resp is not None
    assert resp["result"]["isError"] is False
    payload = json.loads(resp["result"]["content"][0]["text"])
    assert [item["id"] for item in payload] == ["path", "env"]

    path_resp = handle_jsonrpc_message(
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "inspect_path", "arguments": {}},
        }
    )
    assert path_resp is not None
    path_data = json.loads(path_resp["result"]["content"][0]["text"])
    assert "total_entries" in path_data


def test_mcp_stdio_loop() -> None:
    stdin = io.StringIO(
        "\ufeff"
        + json.dumps({"jsonrpc": "2.0", "id": 10, "method": "ping"})
        + "\n"
        + json.dumps({"jsonrpc": "2.0", "id": 11, "method": "unknown/method"})
        + "\n"
    )
    stdout = io.StringIO()
    serve_stdio(stdin=stdin, stdout=stdout)

    lines = [json.loads(line) for line in stdout.getvalue().strip().splitlines()]
    assert len(lines) == 2
    assert lines[0] == {"jsonrpc": "2.0", "id": 10, "result": {}}
    assert lines[1]["error"]["code"] == -32601


def test_mcp_preview_fixes_and_generate_report(tmp_path) -> None:
    preview_resp = handle_jsonrpc_message(
        {
            "jsonrpc": "2.0",
            "id": 20,
            "method": "tools/call",
            "params": {"name": "preview_fixes", "arguments": {}},
        }
    )
    assert preview_resp is not None
    preview_data = json.loads(preview_resp["result"]["content"][0]["text"])
    assert preview_data["dry_run"] is True
    assert "path_plan" in preview_data
    assert "git_plan" in preview_data

    out_html = tmp_path / "mcp-report.html"
    report_resp = handle_jsonrpc_message(
        {
            "jsonrpc": "2.0",
            "id": 21,
            "method": "tools/call",
            "params": {
                "name": "generate_report",
                "arguments": {"format": "html", "only": "path,git", "output_path": str(out_html)},
            },
        }
    )
    assert report_resp is not None
    report_data = json.loads(report_resp["result"]["content"][0]["text"])
    assert report_data["format"] == "html"
    assert "<!DOCTYPE html>" in out_html.read_text(encoding="utf-8")


def test_mcp_tools_include_safety_annotations() -> None:
    tools_resp = handle_jsonrpc_message({"jsonrpc": "2.0", "id": 30, "method": "tools/list"})
    assert tools_resp is not None
    by_name = {tool["name"]: tool for tool in tools_resp["result"]["tools"]}
    assert by_name["run_health_check"]["annotations"] == {"readOnlyHint": True, "destructiveHint": False}
    assert by_name["preview_fixes"]["annotations"] == {"readOnlyHint": True, "destructiveHint": False}
    assert by_name["kill_port"]["annotations"] == {"readOnlyHint": False, "destructiveHint": True}
    assert by_name["clean_caches"]["annotations"] == {"readOnlyHint": False, "destructiveHint": True}


def test_mcp_resources_list_advertises_report_and_path() -> None:
    init = handle_jsonrpc_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert init is not None
    assert "resources" in init["result"]["capabilities"]

    listed = handle_jsonrpc_message({"jsonrpc": "2.0", "id": 2, "method": "resources/list"})
    assert listed is not None
    by_uri = {item["uri"]: item for item in listed["result"]["resources"]}
    assert {"wdd://report", "win-dev-doctor://report", "win-dev-doctor://path"} <= set(by_uri)
    assert by_uri["win-dev-doctor://report"]["mimeType"] == "text/markdown"
    assert by_uri["win-dev-doctor://path"]["mimeType"] == "application/json"


def test_mcp_resources_read_path_returns_json_audit() -> None:
    response = handle_jsonrpc_message(
        {"jsonrpc": "2.0", "id": 3, "method": "resources/read", "params": {"uri": "win-dev-doctor://path"}}
    )
    assert response is not None
    content = response["result"]["contents"][0]
    assert content["uri"] == "win-dev-doctor://path"
    assert content["mimeType"] == "application/json"
    audit = json.loads(content["text"])
    assert {"total_entries", "missing", "duplicates", "shadows"} <= set(audit)


def test_mcp_resources_read_markdown_report() -> None:
    response = handle_jsonrpc_message(
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "resources/read",
            "params": {"uri": "win-dev-doctor://report"},
        }
    )
    assert response is not None
    content = response["result"]["contents"][0]
    assert content["mimeType"] == "text/markdown"
    assert "# win-dev-doctor Report" in content["text"]


def test_mcp_legacy_wdd_report_resource_returns_health_check_json() -> None:
    response = handle_jsonrpc_message(
        {"jsonrpc": "2.0", "id": 5, "method": "resources/read", "params": {"uri": "wdd://report"}}
    )
    assert response is not None
    assert "error" not in response
    text = response["result"]["contents"][0]["text"]
    assert "Unknown tool" not in text
    assert isinstance(json.loads(text), (dict, list))


def test_mcp_resources_read_unknown_uri_is_invalid_params() -> None:
    response = handle_jsonrpc_message(
        {"jsonrpc": "2.0", "id": 6, "method": "resources/read", "params": {"uri": "win-dev-doctor://nope"}}
    )
    assert response is not None
    assert response["error"]["code"] == -32602
