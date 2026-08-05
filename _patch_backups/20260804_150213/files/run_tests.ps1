$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
Write-Host "[INFO] Project root: $(Get-Location)"

if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -m pytest -q
} else {
    & python -m pytest -q
}

if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] Tests failed with exit code $LASTEXITCODE." -ForegroundColor Red
    Write-Host "[HINT] Install dependencies first: python -m pip install -r requirements.txt"
}
exit $LASTEXITCODE
