$ErrorActionPreference = "Stop"
. "$PSScriptRoot\_common.ps1"

Invoke-LakehouseCompose -Arguments @("ps", "-a") -FailureMessage "Failed to get Lakehouse status."
