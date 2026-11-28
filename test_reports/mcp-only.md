# MCP-only actions (85.5)

Date: 28 November 2026. `python3 -m unittest discover -s tests`: **107 tests passed** (2 new in `tests/test_mcp.py`).

The service used plain HTTP tools only; with just `mcp_url` it gave up ("app tool endpoint unavailable"). `memory.py` now falls back to MCP (Streamable HTTP, plain JSON-RPC, no SDK) when `tools_url` is missing: `tools/list` (with an `apps` subset), `tools/call`, `inputSchema` reshaped to `parameters`, and `content[0].text` or `isError` reshaped to the `{"result": ...}` / `{"error": ...}` forms the action loop uses. `initialize` is not needed. HTTP stays the default when both are sent, which is what the harness does.

Live check (`runs/mcp1`): a shim in front of the service removed `tools_url` from every `/act`, so all 8 jobs could use only MCP. Offline judge: **85.5/100**, questions 85.7, actions 85.2, 7 of 8 actions correct, 0 harmful, 0 rejected. The one wrong action (a-act07, moving the dentist appointment) is an action that also misses in some HTTP runs. The mock world's MCP endpoint also passes the official MCP client check in `scripts/smoke_test.py` when the SDK is installed.

Limits: a real MCP server could require `initialize` or a session id; this adapter does not send either, which the mock world accepts.
