$ErrorActionPreference = 'Stop'
$generator = Join-Path $PSScriptRoot 'generate-local-tls.py'
if (-not (Test-Path -LiteralPath $generator -PathType Leaf)) {
    $generator = Join-Path $PSScriptRoot '..\..\..\..\..\scripts\generate-local-tls.py'
}
$python = $null
foreach ($name in 'py', 'python', 'python3') {
    $candidate = Get-Command $name -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if (!$candidate) { continue }
    $options = @()
    if ($name -eq 'py') { $options = @('-3') }
    try {
        $version = & $candidate.Source @options -c 'import sys; print(int(sys.version_info >= (3, 8)))' 2>$null
        if ($LASTEXITCODE -eq 0 -and $version -eq '1') {
            $python = $candidate.Source
            break
        }
    } catch { continue }
}
if (!$python) { throw 'Python 3.8 or newer required. Check py -3, python or python3 on PATH.' }
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    & $python @options $generator postgresql --windows @args
    if ($LASTEXITCODE -ne 0) { throw 'TLS generation failed' }
} finally {
    Pop-Location
}
