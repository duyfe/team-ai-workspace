# Đăng ký MCP server `kb-graph` cho từng agent client

Server là stdio MCP thuần (`kb-mcp/server.py`), dùng chung cho mọi client. Thay `$KB` bằng đường dẫn clone
knowledge-base trên máy (hiện tại: `<hub>/kb/knowledge-base`).
Trước khi đăng ký: `cp kb-mcp/kb-mcp.config.yaml.example kb-mcp/kb-mcp.config.yaml` và sửa `repos` (đường dẫn
repo local, chỉ dùng để báo `code_graph_stale`).

```bash
KB=<hub>/kb/knowledge-base
PY=$KB/.venv/bin/python; SRV=$KB/kb-mcp/server.py; CFG=$KB/kb-mcp/kb-mcp.config.yaml
$PY $SRV --config $CFG --selftest            # kiểm tra load graph trước khi đăng ký
```

| Client (version kiểm chứng 2026-09-22) | Lệnh đăng ký scope máy | Ghi vào |
|---|---|---|
| Claude Code 2.1.x | `claude mcp add --transport stdio kb-graph --scope user -- $PY $SRV --config $CFG` | `~/.claude.json` |
| Gemini CLI 0.30.x | `gemini mcp add -s user kb-graph $PY $SRV --config $CFG` | `~/.gemini/settings.json` → `mcpServers.kb-graph` |
| Copilot CLI 1.0.x | `copilot mcp add kb-graph -- $PY $SRV --config $CFG` | `~/.copilot/mcp-config.json` |
| Codex CLI | `codex mcp add kb-graph -- $PY $SRV --config $CFG` | `~/.codex/config.toml` `[mcp_servers.kb-graph]` — chưa test trên máy này (binary `codex` là symlink hỏng, cài lại cask trước) |
| VS Code Copilot Chat | `.vscode/mcp.json` (workspace) hoặc lệnh "MCP: Open User Configuration" | xem snippet dưới |

Khi phiên mở **tại repo KB**, file `.mcp.json` ở root repo đã khai server này: Claude Code (project scope)
và Copilot CLI (workspace) đọc nó trực tiếp, không cần đăng ký user scope.

VS Code `.vscode/mcp.json`:

```json
{
  "servers": {
    "kb-graph": {
      "type": "stdio",
      "command": "<hub>/kb/knowledge-base/.venv/bin/python",
      "args": ["<hub>/kb/knowledge-base/kb-mcp/server.py",
               "--config", "<hub>/kb/knowledge-base/kb-mcp/kb-mcp.config.yaml"]
    }
  }
}
```

Kiểm tra: `claude mcp list` / `gemini mcp list` / `copilot mcp list` phải báo `kb-graph` connected; gọi thử
`kb_entity(query="acme-contact-api", project="acme")`.

Gỡ: `claude mcp remove kb-graph -s user`, `gemini mcp remove -s user kb-graph`, `copilot mcp remove kb-graph`.
