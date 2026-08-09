# Zappora MCP (EC2)

Remote MCP stack on AWS EC2 using Streamable HTTP (Option 2).

## Endpoints

| Service | URL |
|---------|-----|
| Zappora MCP | `http://18.204.55.246/mcp` |
| AWS Documentation MCP | `http://18.204.55.246/aws-docs/mcp` |
| Health | `http://18.204.55.246/health` |

Both MCP endpoints require the same bearer token (`MCP_API_KEY`).

## AWS Documentation tools

Powered by [awslabs.aws-documentation-mcp-server](https://github.com/awslabs/mcp/tree/main/src/aws-documentation-mcp-server) via `supercorp/supergateway:uvx`:

- `search_documentation` — search AWS docs
- `read_documentation` — fetch a documentation page as markdown
- `read_sections` — read specific sections from a page
- `search_table` — search rows in large documentation tables
- `recommend` — get related documentation recommendations

## Cursor setup

1. Set your API key (PowerShell):

```powershell
$env:ZAPPORA_MCP_API_KEY = "<value from infra/mcp/gateway/.env>"
```

2. Reload MCP in Cursor (Settings → MCP). Config is in `.cursor/mcp.json`.

**Note:** `aws-documentation` uses a local `npx supergateway` bridge because the remote
supergateway container must run in `--stateful` mode for direct Streamable HTTP from Cursor.
Stateless mode returns HTTP 405 on SSE GET requests. After deploying with `--stateful`
(see `docker-compose.yml`), you can switch `aws-documentation` back to a direct URL:

```json
"aws-documentation": {
  "url": "http://18.204.55.246/aws-docs/mcp",
  "headers": {
    "Authorization": "Bearer ${ZAPPORA_MCP_API_KEY}"
  }
}
```

## Deploy / update

```powershell
.\scripts\deploy-mcp-ec2.ps1
```

## EC2 layout

- `/opt/mcp/gateway` — Zappora MCP server (Docker)
- `/opt/mcp/docker-compose.yml` — gateway + aws-docs-mcp + redis + postgres
- `/etc/nginx/sites-enabled/zappora-mcp` — reverse proxy with bearer auth

## Security notes

- Bearer token required on `/mcp` and `/aws-docs/mcp`
- Restrict EC2 security group to your IP for ports 22, 80, 3000, 8000
- Do not commit `infra/mcp/gateway/.env` or `MCP-zappora-1.pem`
