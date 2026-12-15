# Installing ZeroLabel GEO MCP (for Cline and other MCP clients)

ZeroLabel GEO MCP is a stdio MCP server. No API key, no account, no network access except a
public URL you explicitly ask it to read. Python 3.9 or newer.

## Fastest install (no Python package manager needed beyond uv)

1. Install uv if it is missing:

   ```
   # macOS / Linux
   curl -LsSf https://astral.sh/uv/install.sh | sh
   # Windows (PowerShell)
   winget install --id astral-sh.uv
   ```

2. Verify the server runs:

   ```
   uvx zerolabel-geo-mcp --check
   ```

   Expected last line: `server v1.0.1 · https://github.com/BACOI-Server/zerolabel-geo-mcp`

3. Add this to the MCP settings file the client uses (`cline_mcp_settings.json` for Cline,
   `claude_desktop_config.json` for Claude Desktop, `~/.cursor/mcp.json` for Cursor — the same
   `mcpServers` block works in all of them):

   ```json
   {
     "mcpServers": {
       "zerolabel-geo": {
         "command": "uvx",
         "args": ["zerolabel-geo-mcp"]
       }
     }
   }
   ```

4. Restart or reload the client. Three tools become available:
   `geo_audit_score`, `generate_geo_files`, `zerolabel_blind_rubric`.

## Alternative: pip

```
pip install zerolabel-geo-mcp
zerolabel-geo-mcp --check
```

Then use the console script the package installs:

```json
{
  "mcpServers": {
    "zerolabel-geo": {
      "command": "zerolabel-geo-mcp",
      "args": []
    }
  }
}
```

If the client cannot find the script, put the absolute path that `which zerolabel-geo-mcp`
(`where zerolabel-geo-mcp` on Windows) prints into `command`.

## Alternative: from a source checkout

```
git clone https://github.com/BACOI-Server/zerolabel-geo-mcp.git
cd zerolabel-geo-mcp
python3 server.py --check
```

```json
{
  "mcpServers": {
    "zerolabel-geo": {
      "command": "python3",
      "args": ["/absolute/path/to/zerolabel-geo-mcp/server.py"]
    }
  }
}
```

## What needs no setup

- No environment variables, no tokens, no config file of its own.
- Nothing is written to disk; output goes back to the model as text.
- The audit tool reads only the public URL it is given, plus `/robots.txt` and `/llms.txt` on the
  same host, with a 2 MB cap and an 8-second timeout; private and loopback addresses are refused
  by default.

## Troubleshooting

- `command not found: uvx` — install uv (step 1) or use the pip route and its console script.
- Client shows the server as failed — run the same command in a terminal first; if
  `uvx zerolabel-geo-mcp --check` passes there, the client's `command` needs the absolute path.
- Windows — use `"command": "python"` for the source variant and escape backslashes in the path.
