$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$DeploymentDir = Join-Path $ProjectRoot "platform\deployment"
$EnvFile = Join-Path $DeploymentDir ".env"
$ComposeFile = Join-Path $DeploymentDir "docker-compose.yml"

function Get-LakehouseComposeArgs {
    if (-not (Test-Path $EnvFile)) {
        throw "Missing platform/deployment/.env. Copy .env.example and configure it."
    }

    if (-not (Test-Path $ComposeFile)) {
        throw "Docker Compose file not found: $ComposeFile"
    }
    return @("--env-file", $EnvFile, "-f", $ComposeFile)
}

function Invoke-LakehouseCompose {
    param(
        [string[]]$Arguments,
        [string]$FailureMessage
    )

    $composeArgs = Get-LakehouseComposeArgs
    & docker compose @composeArgs @Arguments

    if ($LASTEXITCODE -ne 0) {
        throw $FailureMessage
    }
}
