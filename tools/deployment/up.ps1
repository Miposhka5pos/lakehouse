$ErrorActionPreference = "Stop"
. "$PSScriptRoot\_common.ps1"

Invoke-LakehouseCompose -Arguments @("config", "--quiet") -FailureMessage "Invalid Lakehouse Compose configuration."
Invoke-LakehouseCompose -Arguments @("up", "-d") -FailureMessage "Failed to start Lakehouse."
