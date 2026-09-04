# Provision three production Device Farm projects: Web (TestGrid), Android, iOS
$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-west-2"
$AccountId = "386441242657"
$Root = Split-Path -Parent $PSScriptRoot
$ConfigPath = Join-Path $Root "config\aws-production.json"
$ScriptDir = Join-Path $PSScriptRoot "device-farm"

Write-Host "============================================================"
Write-Host "  ZAPPORA PRODUCTION DEVICE FARM SETUP"
Write-Host "  Account: $AccountId | Region: $Region"
Write-Host "============================================================"

$identity = aws sts get-caller-identity --profile $Profile --output json | ConvertFrom-Json
if ($identity.Account -ne $AccountId) {
    throw "Wrong AWS account. Expected $AccountId, got $($identity.Account)"
}

function Get-OrCreate-TestGridProject([string]$Name, [string]$Description) {
    $existing = aws devicefarm list-test-grid-projects --profile $Profile --region $Region --output json | ConvertFrom-Json
    $project = $existing.testGridProjects | Where-Object { $_.name -eq $Name } | Select-Object -First 1
    if ($project) {
        Write-Host "[web] TestGrid project exists: $($project.arn)"
        return $project.arn
    }
    $created = aws devicefarm create-test-grid-project `
        --profile $Profile --region $Region `
        --name $Name `
        --description $Description `
        --output json | ConvertFrom-Json
    Write-Host "[web] Created TestGrid project: $($created.testGridProject.arn)"
    return $created.testGridProject.arn
}

function Get-OrCreate-MobileProject([string]$Name, [string]$Description) {
    $existing = aws devicefarm list-projects --profile $Profile --region $Region --output json | ConvertFrom-Json
    $project = $existing.projects | Where-Object { $_.name -eq $Name } | Select-Object -First 1
    if ($project) {
        Write-Host "[$Name] Mobile project exists: $($project.arn)"
        return $project.arn
    }
    $created = aws devicefarm create-project `
        --profile $Profile --region $Region `
        --name $Name `
        --default-job-timeout-minutes 45 `
        --output json | ConvertFrom-Json
    Write-Host "[$Name] Created project: $($created.project.arn)"
    return $created.project.arn
}

function Get-OrCreate-DevicePool([string]$ProjectArn, [string]$PoolName, [string]$RulesFile, [string]$Label) {
    $existing = aws devicefarm list-device-pools `
        --profile $Profile --region $Region `
        --arn $ProjectArn --output json | ConvertFrom-Json
    $pool = $existing.devicePools | Where-Object { $_.name -eq $PoolName } | Select-Object -First 1
    if ($pool) {
        aws devicefarm update-device-pool `
            --profile $Profile --region $Region `
            --arn $pool.arn `
            --name $PoolName `
            --description "Production $Label devices for https://zappora.co" `
            --rules "file://$RulesFile" `
            --output json | Out-Null
        Write-Host "[$Label] Device pool updated: $($pool.arn)"
        return $pool.arn
    }
    $created = aws devicefarm create-device-pool `
        --profile $Profile --region $Region `
        --project-arn $ProjectArn `
        --name $PoolName `
        --description "Production $Label devices for https://zappora.co" `
        --rules "file://$RulesFile" `
        --output json | ConvertFrom-Json
    Write-Host "[$Label] Created device pool: $($created.devicePool.arn)"
    return $created.devicePool.arn
}

$webName = "zappora-prod-web"
$androidName = "zappora-prod-android"
$iosName = "zappora-prod-ios"

$webArn = Get-OrCreate-TestGridProject -Name $webName -Description "Production desktop web testing for https://zappora.co"
$androidProjectArn = Get-OrCreate-MobileProject -Name $androidName -Description "Production Android mobile web testing for https://zappora.co"
$iosProjectArn = Get-OrCreate-MobileProject -Name $iosName -Description "Production iOS mobile web testing for https://zappora.co"

$androidRules = (Join-Path $ScriptDir "pool-rules-android.json") -replace '\\', '/'
$iosRules = (Join-Path $ScriptDir "pool-rules-ios.json") -replace '\\', '/'

$androidPoolArn = Get-OrCreate-DevicePool `
    -ProjectArn $androidProjectArn `
    -PoolName "zappora-prod-android-pool" `
    -RulesFile $androidRules `
    -Label "android"

$iosPoolArn = Get-OrCreate-DevicePool `
    -ProjectArn $iosProjectArn `
    -PoolName "zappora-prod-ios-pool" `
    -RulesFile $iosRules `
    -Label "ios"

$config = Get-Content $ConfigPath -Raw | ConvertFrom-Json
$deviceFarm = [ordered]@{
    region = $Region
    testSpecArn = "arn:aws:devicefarm:us-west-2::upload:416c946d-9e4d-5692-9ee6-0ab2a71b887a"
    web = [ordered]@{
        name = $webName
        testGridProjectArn = $webArn
        consoleUrl = "https://us-west-2.console.aws.amazon.com/devicefarm/home?region=us-west-2#/desktop/projects"
    }
    android = [ordered]@{
        name = $androidName
        projectArn = $androidProjectArn
        devicePoolArn = $androidPoolArn
    }
    ios = [ordered]@{
        name = $iosName
        projectArn = $iosProjectArn
        devicePoolArn = $iosPoolArn
    }
    consoleUrl = "https://us-west-2.console.aws.amazon.com/devicefarm/home?region=us-west-2#/projects"
    # Legacy aliases (backward compatible)
    testGridProjectArn = $webArn
    mobileProjectArn = $androidProjectArn
    devicePoolArn = $androidPoolArn
}
$config.deviceFarm = $deviceFarm
$config | ConvertTo-Json -Depth 10 | Set-Content -Encoding utf8 $ConfigPath

Write-Host ""
Write-Host "============================================================"
Write-Host "  SETUP COMPLETE"
Write-Host "  Web (TestGrid):  $webArn"
Write-Host "  Android:         $androidProjectArn"
Write-Host "  Android pool:    $androidPoolArn"
Write-Host "  iOS:             $iosProjectArn"
Write-Host "  iOS pool:        $iosPoolArn"
Write-Host "  Config updated:  $ConfigPath"
Write-Host "============================================================"
