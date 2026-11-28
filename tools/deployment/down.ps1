$ErrorActionPreference = "Stop"
. "$PSScriptRoot\_common.ps1"

# Stop services only; persistent volumes are intentionally preserved.
Invoke-LakehouseCompose -Arguments @("down") -FailureMessage "Failed to stop Lakehouse."
