param([int]$Port = 8000, [switch]$AllowLoopback, [string]$Python = "")
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not $Python) {
    if ($env:CONDA_PREFIX -and (Test-Path -LiteralPath (Join-Path $env:CONDA_PREFIX 'python.exe'))) {
        $Python = Join-Path $env:CONDA_PREFIX 'python.exe'
    } elseif (Test-Path -LiteralPath 'D:\Danaconda3\envs\Codepilot\python.exe') {
        $Python = 'D:\Danaconda3\envs\Codepilot\python.exe'
    } else {
        $Python = 'python'
    }
}
if ($AllowLoopback) { $env:CODEPILOT_ALLOW_LOOPBACK = '1' }
else { $env:CODEPILOT_ALLOW_LOOPBACK = '0' }
Write-Host "CodePilot: http://127.0.0.1:$Port"
& $Python -m uvicorn backend.main:app --host 127.0.0.1 --port $Port
