# Deploy Zappora SF2 Bedrock Agents (Opus 4.6)
# Creates 6 managed Bedrock Agents and prints env vars for sf2-hybrid-pipeline Lambda.
$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$AccountId = "343665659284"
$Root = Split-Path -Parent $PSScriptRoot
$CatalogPath = Join-Path $Root "infra\bedrock-agents\sf2-agent-catalog.json"
$AgentDir = Join-Path $Root "infra\bedrock-agents"

Write-Host "=== SF2 Bedrock Agent Deploy (Claude Opus 4.6) ===" -ForegroundColor Cyan

# IAM role for Bedrock Agents
$RoleName = "zappora-sf2-bedrock-agent-role"
$TrustPolicy = @'
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": { "Service": "bedrock.amazonaws.com" },
    "Action": "sts:AssumeRole",
    "Condition": {
      "StringEquals": { "aws:SourceAccount": "343665659284" },
      "ArnLike": { "aws:SourceArn": "arn:aws:bedrock:us-east-1:343665659284:agent/*" }
    }
  }]
}
'@

try {
    aws iam get-role --role-name $RoleName --profile $Profile 2>$null | Out-Null
    Write-Host "IAM role $RoleName exists"
} catch {
    Write-Host "Creating IAM role $RoleName ..."
    aws iam create-role --role-name $RoleName --assume-role-policy-document $TrustPolicy --profile $Profile | Out-Null
    aws iam attach-role-policy --role-name $RoleName --policy-arn arn:aws:iam::aws:policy/AmazonBedrockFullAccess --profile $Profile
    Start-Sleep -Seconds 10
}

$RoleArn = aws iam get-role --role-name $RoleName --query Role.Arn --output text --profile $Profile
$catalog = Get-Content $CatalogPath | ConvertFrom-Json
$envLines = @()

foreach ($agent in $catalog.agents) {
    $instructionFile = Join-Path $AgentDir $agent.instructionFile
    $instruction = Get-Content $instructionFile -Raw

    Write-Host "`nCreating agent: $($agent.name) ..." -ForegroundColor Yellow

    $agentId = aws bedrock-agent create-agent `
        --agent-name $agent.name `
        --agent-resource-role-arn $RoleArn `
        --foundation-model $agent.foundationModel `
        --instruction $instruction `
        --description $agent.description `
        --profile $Profile --region $Region `
        --query agent.agentId --output text 2>$null

    if (-not $agentId) {
        $existing = aws bedrock-agent list-agents --profile $Profile --region $Region --output json | ConvertFrom-Json
        $found = $existing.agentSummaries | Where-Object { $_.agentName -eq $agent.name }
        if ($found) {
            $agentId = $found.agentId
            Write-Host "  Using existing agent: $agentId"
        } else {
            Write-Host "  WARN: Could not create $($agent.name) — use Converse fallback" -ForegroundColor Red
            continue
        }
    }

    aws bedrock-agent prepare-agent --agent-id $agentId --profile $Profile --region $Region | Out-Null
    Start-Sleep -Seconds 5

    $aliasId = aws bedrock-agent create-agent-alias `
        --agent-id $agentId `
        --agent-alias-name "production" `
        --profile $Profile --region $Region `
        --query agentAlias.agentAliasId --output text 2>$null

    if (-not $aliasId) { $aliasId = "TSTALIASID" }

    $envLines += "$($agent.envKey)=$agentId"
    $envLines += "$($agent.envKey)_ALIAS=$aliasId"
    Write-Host "  $($agent.envKey)=$agentId"
}

Write-Host "`n=== Add these to sf2-hybrid-pipeline Lambda env ===" -ForegroundColor Green
$envLines | ForEach-Object { Write-Host $_ }
Write-Host "SF2_BEDROCK_AGENTS_ENABLED=true"
Write-Host "BEDROCK_MODEL_ID=global.anthropic.claude-opus-4-6-v1"
