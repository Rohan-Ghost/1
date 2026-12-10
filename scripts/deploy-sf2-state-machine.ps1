#!/usr/bin/env pwsh
<#
.SYNOPSIS
Deploy the SF2 production state machine definition with approval gate.

.DESCRIPTION
Updates the live zappora-sf2-production-v2 Step Function with the repo ASL file.
Requires -Approve flag for actual deployment; otherwise shows diff and exits.

.PARAMETER Approve
Actually deploy the changes. Without this flag, only shows what would change.

.PARAMETER Profile
AWS CLI profile name (default: zappora)

.EXAMPLE
.\deploy-sf2-state-machine.ps1
# Show what would change

.EXAMPLE
.\deploy-sf2-state-machine.ps1 -Approve
# Deploy the changes after user confirms
#>

param(
    [Parameter(Mandatory=$false)]
    [switch]$Approve,
    
    [Parameter(Mandatory=$false)]
    [string]$Profile = "zappora",
    
    [Parameter(Mandatory=$false)]
    [string]$Region = "us-east-1"
)

# Exit on error
$ErrorActionPreference = "Stop"

# Constants
$AccountId = "343665659284"
$StateMachineArn = "arn:aws:states:us-east-1:${AccountId}:stateMachine:zappora-sf2-production-v2"
$RepoAslPath = "infra/step-functions/zappora-sf2-production-v2.asl.json"
$RollbackPath = "build/zappora-sf2-production-v2.rollback.json"

Write-Host "SF2 State Machine Deploy Tool" -ForegroundColor Cyan
Write-Host "Account: $AccountId, Region: $Region" -ForegroundColor Cyan
Write-Host "State Machine: $StateMachineArn" -ForegroundColor Cyan
Write-Host ""

# Check AWS credentials
try {
    $callerIdentity = aws sts get-caller-identity --profile $Profile --region $Region 2>$null | ConvertFrom-Json
    if (-not $callerIdentity) {
        Write-Host "ERROR: Cannot get AWS caller identity with profile '$Profile'" -ForegroundColor Red
        Write-Host "Make sure you have valid credentials for account $AccountId" -ForegroundColor Red
        exit 1
    }
    
    $actualAccount = $callerIdentity.Account
    if ($actualAccount -ne $AccountId) {
        Write-Host "ERROR: Wrong AWS account. Expected $AccountId, got $actualAccount" -ForegroundColor Red
        Write-Host "Switch to the Zappora account (profile: $Profile)" -ForegroundColor Red
        exit 1
    }
    
    Write-Host "✓ Connected to account $actualAccount" -ForegroundColor Green
} catch {
    Write-Host "ERROR: Failed to verify AWS credentials" -ForegroundColor Red
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}

# Ensure build directory exists
if (-not (Test-Path "build")) {
    New-Item -ItemType Directory -Path "build" | Out-Null
}

# Step 1: Save current definition for rollback
Write-Host "`n1. Saving current live definition for rollback..." -ForegroundColor Yellow
try {
    $liveDef = aws stepfunctions describe-state-machine `
        --state-machine-arn $StateMachineArn `
        --profile $Profile `
        --region $Region `
        --output json 2>$null | ConvertFrom-Json
    
    $liveDefJson = $liveDef.definition | ConvertFrom-Json
    $prettyJson = $liveDefJson | ConvertTo-Json -Depth 10 -Compress:$false
    $prettyJson | Out-File -FilePath $RollbackPath -Encoding UTF8
    
    Write-Host "   Saved to $RollbackPath" -ForegroundColor Green
} catch {
    Write-Host "ERROR: Failed to fetch current state machine definition" -ForegroundColor Red
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}

# Step 2: Validate repo definition
Write-Host "`n2. Validating repo ASL definition..." -ForegroundColor Yellow
if (-not (Test-Path $RepoAslPath)) {
    Write-Host "ERROR: Repo ASL file not found at $RepoAslPath" -ForegroundColor Red
    exit 1
}

try {
    $validation = aws stepfunctions validate-state-machine-definition `
        --definition (Get-Content $RepoAslPath -Raw) `
        --profile $Profile `
        --region $Region `
        --type "STANDARD" `
        --output json 2>$null | ConvertFrom-Json
    
    if ($validation.result -eq "FAIL") {
        Write-Host "ERROR: ASL validation failed:" -ForegroundColor Red
        Write-Host $validation.message -ForegroundColor Red
        exit 1
    }
    
    Write-Host "   ✓ ASL validation passed" -ForegroundColor Green
} catch {
    Write-Host "ERROR: Failed to validate ASL definition" -ForegroundColor Red
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}

# Step 3: Compare definitions
Write-Host "`n3. Comparing definitions..." -ForegroundColor Yellow
try {
    $repoContent = Get-Content $RepoAslPath -Raw
    $repoJson = $repoContent | ConvertFrom-Json
    $liveJson = Get-Content $RollbackPath -Raw | ConvertFrom-Json
    
    # Compare states
    $repoStates = $repoJson.States.PSObject.Properties.Name
    $liveStates = $liveJson.States.PSObject.Properties.Name
    
    $missingInRepo = $liveStates | Where-Object { $_ -notin $repoStates }
    $extraInRepo = $repoStates | Where-Object { $_ -notin $liveStates }
    
    $differingStates = @()
    $sharedStates = $repoStates | Where-Object { $_ -in $liveStates }
    
    foreach ($state in $sharedStates) {
        $repoState = $repoJson.States.$state
        $liveState = $liveJson.States.$state
        
        # Remove Comment field for comparison
        $repoClean = @{}
        $repoState.PSObject.Properties | Where-Object { $_.Name -ne "Comment" } | ForEach-Object {
            $repoClean[$_.Name] = $_.Value
        }
        
        $liveClean = @{}
        $liveState.PSObject.Properties | Where-Object { $_.Name -ne "Comment" } | ForEach-Object {
            $liveClean[$_.Name] = $_.Value
        }
        
        $repoStr = $repoClean | ConvertTo-Json -Depth 10 -Compress
        $liveStr = $liveClean | ConvertTo-Json -Depth 10 -Compress
        
        if ($repoStr -ne $liveStr) {
            $differingStates += $state
        }
    }
    
    if ($missingInRepo -or $extraInRepo -or $differingStates) {
        Write-Host "   Changes detected:" -ForegroundColor Yellow
        
        if ($missingInRepo) {
            Write-Host "   - States in live but missing in repo: $($missingInRepo -join ', ')" -ForegroundColor Yellow
        }
        
        if ($extraInRepo) {
            Write-Host "   - States in repo but not in live: $($extraInRepo -join ', ')" -ForegroundColor Yellow
        }
        
        if ($differingStates) {
            Write-Host "   - States with different definitions: $($differingStates -join ', ')" -ForegroundColor Yellow
        }
        
        $hasChanges = $true
    } else {
        Write-Host "   ✓ No changes detected (definitions are identical)" -ForegroundColor Green
        $hasChanges = $false
    }
} catch {
    Write-Host "ERROR: Failed to compare definitions" -ForegroundColor Red
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}

# Step 4: Deploy or show instructions
if (-not $hasChanges) {
    Write-Host "`n✓ Nothing to deploy." -ForegroundColor Green
    exit 0
}

if (-not $Approve) {
    Write-Host "`n--- DRY RUN COMPLETE ---" -ForegroundColor Cyan
    Write-Host "To deploy these changes, run:" -ForegroundColor White
    Write-Host "  .\deploy-sf2-state-machine.ps1 -Approve" -ForegroundColor Yellow
    Write-Host "`nRollback file saved to: $RollbackPath" -ForegroundColor Gray
    exit 0
}

# Step 5: Deploy with approval
Write-Host "`n4. Deploying changes..." -ForegroundColor Yellow
Write-Host "   WARNING: This will update the live production state machine!" -ForegroundColor Red
Write-Host "   Press Ctrl+C to cancel within 5 seconds..." -ForegroundColor Red

Start-Sleep -Seconds 5

try {
    $updateResult = aws stepfunctions update-state-machine `
        --state-machine-arn $StateMachineArn `
        --definition (Get-Content $RepoAslPath -Raw) `
        --profile $Profile `
        --region $Region `
        --output json 2>$null | ConvertFrom-Json
    
    Write-Host "   ✓ State machine updated successfully" -ForegroundColor Green
    Write-Host "   Update date: $($updateResult.updateDate)" -ForegroundColor Gray
    
    # Step 6: Verify no drift
    Write-Host "`n5. Verifying no drift..." -ForegroundColor Yellow
    Start-Sleep -Seconds 2  # Give AWS time to propagate
    
    $verifyResult = .\scripts\check_sf2_stage_handlers.py --profile $Profile --region $Region --check-definition
    if ($verifyResult -eq 0) {
        Write-Host "   ✓ No drift detected" -ForegroundColor Green
    } else {
        Write-Host "   WARNING: Drift check failed after update" -ForegroundColor Red
        Write-Host "   Check $RollbackPath for rollback definition" -ForegroundColor Yellow
    }
    
    Write-Host "`n✓ Deployment complete!" -ForegroundColor Green
    Write-Host "Rollback definition saved to: $RollbackPath" -ForegroundColor Gray
    
} catch {
    Write-Host "ERROR: Failed to update state machine" -ForegroundColor Red
    Write-Host $_.Exception.Message -ForegroundColor Red
    Write-Host "Rollback definition saved to: $RollbackPath" -ForegroundColor Yellow
    exit 1
}