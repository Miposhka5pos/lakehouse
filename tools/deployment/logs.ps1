param(
    [Parameter(Position = 0)]
    [string]$Service,

    [switch]$Tail
)

$ErrorActionPreference = "Stop"
. "$PSScriptRoot\_common.ps1"

$logArgs = @("logs", "-f")
if ($Tail) {
    $logArgs += @("--tail", "200")
}
if ($Service) {
    $logArgs += $Service
}

Invoke-LakehouseCompose -Arguments $logArgs -FailureMessage "Failed to read Lakehouse logs."
