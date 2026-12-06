param(
    [Parameter(Position = 0, ValueFromRemainingArguments = $true)]
    [string[]]$Labels,

    [switch]$All,
    [switch]$KeepDb
)

if ($All -and $Labels -and $Labels.Count -gt 0) {
    [Console]::Error.WriteLine("Use either named test labels or -All, not both.")
    exit 2
}

if (-not $All -and (-not $Labels -or $Labels.Count -eq 0)) {
    [Console]::Error.WriteLine("Choose specific Django test labels. Examples:")
    [Console]::Error.WriteLine("  .\test.ps1 tests.test_inventory_stock")
    [Console]::Error.WriteLine("  .\test.ps1 tests.test_inventory_stock tests.test_site_reports")
    [Console]::Error.WriteLine("  .\test.ps1 tests.test_inventory_stock.InventoryStockAPITests.test_balance_endpoint_is_read_only_and_scoped")
    [Console]::Error.WriteLine("Run the full suite explicitly with: .\test.ps1 -All")
    exit 2
}

$dockerArgs = @("compose", "run", "--rm", "backend", "python", "manage.py", "test")
if ($All) {
    $dockerArgs += "tests"
}
else {
    $dockerArgs += $Labels
}
if ($KeepDb) {
    $dockerArgs += "--keepdb"
}

Push-Location $PSScriptRoot
try {
    & docker @dockerArgs
    $testExitCode = $LASTEXITCODE
}
finally {
    Pop-Location
}

exit $testExitCode
