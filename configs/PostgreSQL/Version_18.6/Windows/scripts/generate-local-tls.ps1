$ErrorActionPreference = 'Stop'
$generator = Join-Path $PSScriptRoot 'generate-local-tls.py'
if (-not (Test-Path -LiteralPath $generator -PathType Leaf)) {
    $generator = Join-Path $PSScriptRoot '..\..\..\..\..\scripts\generate-local-tls.py'
}
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    & py -3 $generator postgresql --windows @args
    if ($LASTEXITCODE -ne 0) { throw 'TLS generation failed' }
} finally {
    Pop-Location
}
