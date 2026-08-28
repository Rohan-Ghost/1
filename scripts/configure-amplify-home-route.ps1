# Apply Amplify Hosting redirects so /home serves index.html (file name unchanged in repo).
# Account: 386441242657 | Region: us-east-1 | Profile: zappora

param(
    [string]$Profile = "zappora",
    [string]$Region = "us-east-1",
    [string]$AppId = "d20kfrefzf4l9a"
)

$ErrorActionPreference = "Stop"
$rulesPath = Join-Path $PSScriptRoot "..\config\amplify-hosting-redirects.json"
$rulesPath = (Resolve-Path $rulesPath).Path

Write-Host "Applying Amplify custom rules from $rulesPath to app $AppId ..."

aws amplify update-app `
    --app-id $AppId `
    --custom-rules "file://$($rulesPath -replace '\\','/')" `
    --profile $Profile `
    --region $Region `
    --output json

Write-Host "Done. /home rewrites to index.html; /home/ redirects to /home (no trailing slash)."
