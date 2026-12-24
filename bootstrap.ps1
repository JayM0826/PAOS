# ASCII for Windows PowerShell 5.1. Forward arguments without evaluating input.
$ErrorActionPreference = 'Stop'
$entry = Join-Path $PSScriptRoot 'tools/takeover.py'
$python = Get-Command python.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
if ($python -and $python.Source -notmatch '\\WindowsApps\\') {
    & $python.Source -I -B -S $entry @args
} elseif (Get-Command py.exe -CommandType Application -ErrorAction SilentlyContinue) {
    & py.exe -3 -I -B -S $entry @args
} else {
    Write-Output 'Install Python 3.11+ with the Python launcher. See management/TAKEOVER.md.'
    exit 2
}
exit $LASTEXITCODE
