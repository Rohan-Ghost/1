# Provision AWS Device Farm resources for https://zappora.co
$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-west-2"
$AccountId = "386441242657"
$Root = Split-Path -Parent $PSScriptRoot
$ConfigPath = Join-Path $Root "config\aws-production.json"

Write-Host "=== Zappora Device Farm Setup ==="
Write-Host "Account:" (aws sts get-caller-identity --profile $Profile --query Account --output text)

$identity = aws sts get-caller-identity --profile $Profile --output json | ConvertFrom-Json
if ($identity.Account -ne $AccountId) {
    throw "Wrong AWS account. Expected $AccountId, got $($identity.Account)"
}

function Ensure-TestGridProject {
    $existing = aws devicefarm list-test-grid-projects --profile $Profile --region $Region --output json | ConvertFrom-Json
    $project = $existing.testGridProjects | Where-Object { $_.name -eq "zappora-co" } | Select-Object -First 1
    if ($project) {
        Write-Host "TestGrid project exists: $($project.arn)"
        return $project.arn
    }

    $created = aws devicefarm create-test-grid-project `
        --profile $Profile --region $Region `
        --name "zappora-co" `
        --description "Desktop browser testing for https://zappora.co" `
        --output json | ConvertFrom-Json
    Write-Host "Created TestGrid project: $($created.testGridProject.arn)"
    return $created.testGridProject.arn
}

function Ensure-MobileProject {
    $existing = aws devicefarm list-projects --profile $Profile --region $Region --output json | ConvertFrom-Json
    $project = $existing.projects | Where-Object { $_.name -eq "zappora-co" } | Select-Object -First 1
    if ($project) {
        Write-Host "Mobile project exists: $($project.arn)"
        return $project.arn
    }

    $created = aws devicefarm create-project `
        --profile $Profile --region $Region `
        --name "zappora-co" `
        --default-job-timeout-minutes 30 `
        --output json | ConvertFrom-Json
    Write-Host "Created mobile project: $($created.project.arn)"
    return $created.project.arn
}

function Ensure-DevicePool([string]$ProjectArn) {
    $existing = aws devicefarm list-device-pools `
        --profile $Profile --region $Region `
        --arn $ProjectArn --output json | ConvertFrom-Json

    $pool = $existing.devicePools | Where-Object { $_.name -eq "zappora-web-top-devices" } | Select-Object -First 1
    if ($pool) {
        Write-Host "Device pool exists: $($pool.arn)"
        return $pool.arn
    }

    $rulesFile = Join-Path $PSScriptRoot "tmp-devicefarm-pool-rules.json"
    $created = aws devicefarm create-device-pool `
        --profile $Profile --region $Region `
        --project-arn $ProjectArn `
        --name "zappora-web-top-devices" `
        --description "Android and iOS devices for zappora.co web testing" `
        --rules "file://$rulesFile" `
        --output json | ConvertFrom-Json
    Write-Host "Created device pool: $($created.devicePool.arn)"
    return $created.devicePool.arn
}

$testGridArn = Ensure-TestGridProject
$mobileProjectArn = Ensure-MobileProject
$devicePoolArn = Ensure-DevicePool -ProjectArn $mobileProjectArn

$config = Get-Content $ConfigPath -Raw | ConvertFrom-Json
if (-not $config.deviceFarm) {
    $config | Add-Member -NotePropertyName deviceFarm -NotePropertyValue ([pscustomobject]@{})
}
$config.deviceFarm.region = $Region
$config.deviceFarm.testGridProjectArn = $testGridArn
$config.deviceFarm.mobileProjectArn = $mobileProjectArn
$config.deviceFarm.devicePoolArn = $devicePoolArn
$config.deviceFarm.consoleUrl = "https://us-west-2.console.aws.amazon.com/devicefarm/home?region=us-west-2#/projects"
$config.deviceFarm.testGridConsoleUrl = "https://us-west-2.console.aws.amazon.com/devicefarm/home?region=us-west-2#/desktop/projects"

$config | ConvertTo-Json -Depth 10 | Set-Content -Encoding utf8 $ConfigPath

Write-Host ""
Write-Host "Device Farm setup complete."
Write-Host "TestGrid ARN:      $testGridArn"
Write-Host "Mobile project ARN: $mobileProjectArn"
Write-Host "Device pool ARN:    $devicePoolArn"
Write-Host ""
Write-Host "Next steps:"
Write-Host "  Desktop tests:  .\scripts\run-device-farm-desktop.ps1"
Write-Host "  Mobile web run: .\scripts\run-device-farm-mobile.ps1"
