# Deploy Zappora MCP gateway to EC2 (Option 2: HTTP/SSE via nginx)
#
# Usage (PowerShell):
#   .\scripts\deploy-mcp-ec2.ps1
#
# Prerequisites:
#   - MCP-zappora-1.pem in repo root
#   - EC2 security group allows TCP 22, 80, 3000, and 8000 from your IP

$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$PemPath = Join-Path $RepoRoot "MCP-zappora-1.pem"
$Ec2Host = "ubuntu@18.204.55.246"
$SshArgs = @("-i", $PemPath, "-o", "StrictHostKeyChecking=no")
$RemoteMcp = "/opt/mcp"

if (-not (Test-Path $PemPath)) {
    throw "PEM key not found at $PemPath"
}

$EnvFile = Join-Path $RepoRoot "infra\mcp\gateway\.env"
if (-not (Test-Path $EnvFile)) {
    $apiKey = [guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N")
    Copy-Item (Join-Path $RepoRoot "infra\mcp\gateway\.env.example") $EnvFile
    (Get-Content $EnvFile) -replace "change-me-to-a-long-random-secret", $apiKey | Set-Content $EnvFile
    Write-Host "Created $EnvFile with generated MCP_API_KEY"
}

$apiKeyLine = Get-Content $EnvFile | Where-Object { $_ -match '^MCP_API_KEY=' }
$apiKey = ($apiKeyLine -split '=', 2)[1].Trim()
if (-not $apiKey) {
    throw "MCP_API_KEY missing in $EnvFile"
}

$NginxTemplate = Join-Path $RepoRoot "infra\mcp\nginx\zappora-mcp.conf.template"
$NginxRendered = Join-Path $RepoRoot "infra\mcp\nginx\zappora-mcp.conf"
(Get-Content $NginxTemplate -Raw).Replace("__MCP_API_KEY__", $apiKey) | Set-Content $NginxRendered -NoNewline

Write-Host "Syncing MCP stack to EC2..."
ssh @SshArgs $Ec2Host "sudo mkdir -p $RemoteMcp/gateway/logs $RemoteMcp/nginx $RemoteMcp/aws-docs-gateway"
scp @SshArgs -r (Join-Path $RepoRoot "infra\mcp\gateway\src") "${Ec2Host}:/tmp/mcp-gateway-src"
scp @SshArgs (Join-Path $RepoRoot "infra\mcp\gateway\package.json") "${Ec2Host}:/tmp/mcp-gateway-package.json"
scp @SshArgs (Join-Path $RepoRoot "infra\mcp\gateway\package-lock.json") "${Ec2Host}:/tmp/mcp-gateway-package-lock.json"
scp @SshArgs (Join-Path $RepoRoot "infra\mcp\gateway\tsconfig.json") "${Ec2Host}:/tmp/mcp-gateway-tsconfig.json"
scp @SshArgs (Join-Path $RepoRoot "infra\mcp\gateway\Dockerfile") "${Ec2Host}:/tmp/mcp-gateway-Dockerfile"
scp @SshArgs $EnvFile "${Ec2Host}:/tmp/mcp-gateway.env"
scp @SshArgs (Join-Path $RepoRoot "infra\mcp\docker-compose.yml") "${Ec2Host}:/tmp/mcp-docker-compose.yml"
scp @SshArgs $NginxRendered "${Ec2Host}:/tmp/zappora-mcp.conf"
scp @SshArgs -r (Join-Path $RepoRoot "infra\mcp\aws-docs-gateway\src") "${Ec2Host}:/tmp/mcp-aws-docs-src"
scp @SshArgs (Join-Path $RepoRoot "infra\mcp\aws-docs-gateway\package.json") "${Ec2Host}:/tmp/mcp-aws-docs-package.json"
scp @SshArgs (Join-Path $RepoRoot "infra\mcp\aws-docs-gateway\package-lock.json") "${Ec2Host}:/tmp/mcp-aws-docs-package-lock.json"
scp @SshArgs (Join-Path $RepoRoot "infra\mcp\aws-docs-gateway\tsconfig.json") "${Ec2Host}:/tmp/mcp-aws-docs-tsconfig.json"
scp @SshArgs (Join-Path $RepoRoot "infra\mcp\aws-docs-gateway\Dockerfile") "${Ec2Host}:/tmp/mcp-aws-docs-Dockerfile"

Write-Host "Installing on EC2..."
$RemoteScript = @'
set -euo pipefail
sudo cp /tmp/mcp-docker-compose.yml /opt/mcp/docker-compose.yml
sudo cp /tmp/zappora-mcp.conf /opt/mcp/nginx/zappora-mcp.conf
sudo rm -rf /opt/mcp/gateway/src
sudo cp -r /tmp/mcp-gateway-src /opt/mcp/gateway/src
sudo cp /tmp/mcp-gateway-package.json /opt/mcp/gateway/package.json
sudo cp /tmp/mcp-gateway-package-lock.json /opt/mcp/gateway/package-lock.json
sudo cp /tmp/mcp-gateway-tsconfig.json /opt/mcp/gateway/tsconfig.json
sudo cp /tmp/mcp-gateway-Dockerfile /opt/mcp/gateway/Dockerfile
sudo cp /tmp/mcp-gateway.env /opt/mcp/gateway/.env
sudo chown -R root:root /opt/mcp/gateway

sudo rm -rf /opt/mcp/aws-docs-gateway/src
sudo mkdir -p /opt/mcp/aws-docs-gateway
sudo cp -r /tmp/mcp-aws-docs-src /opt/mcp/aws-docs-gateway/src
sudo cp /tmp/mcp-aws-docs-package.json /opt/mcp/aws-docs-gateway/package.json
sudo cp /tmp/mcp-aws-docs-package-lock.json /opt/mcp/aws-docs-gateway/package-lock.json
sudo cp /tmp/mcp-aws-docs-tsconfig.json /opt/mcp/aws-docs-gateway/tsconfig.json
sudo cp /tmp/mcp-aws-docs-Dockerfile /opt/mcp/aws-docs-gateway/Dockerfile
sudo chown -R root:root /opt/mcp/aws-docs-gateway

sudo docker network inspect mcp-network >/dev/null 2>&1 || sudo docker network create mcp-network

sudo apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq nginx
sudo cp /opt/mcp/nginx/zappora-mcp.conf /etc/nginx/sites-available/zappora-mcp
sudo ln -sf /etc/nginx/sites-available/zappora-mcp /etc/nginx/sites-enabled/zappora-mcp
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl enable nginx
sudo systemctl restart nginx

cd /opt/mcp
sudo docker rm -f aws-docs-mcp 2>/dev/null || true
sudo docker compose build gateway aws-docs-gateway
sudo docker compose up -d gateway aws-docs-gateway --remove-orphans

sleep 15
curl -fsS http://127.0.0.1:3000/health
echo
curl -fsS http://127.0.0.1:8000/health
echo
curl -fsS http://127.0.0.1/health
echo
curl -fsS -o /dev/null -w "aws-docs:%{http_code}\n" http://127.0.0.1:8000/mcp
'@

ssh @SshArgs $Ec2Host $RemoteScript

Write-Host ""
Write-Host "Deployment complete."
Write-Host "Zappora MCP:      http://18.204.55.246/mcp"
Write-Host "AWS Docs MCP:     http://18.204.55.246/aws-docs/mcp"
Write-Host "API key:          infra/mcp/gateway/.env (MCP_API_KEY)"
Write-Host "Cursor config:    .cursor/mcp.json"
