param([switch]$TestMongoDB)
$ErrorActionPreference = 'Stop'
$root = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString())
$owner = [Security.Principal.WindowsIdentity]::GetCurrent().User
New-Item -ItemType Directory -Path $root | Out-Null
try {
    icacls.exe $root /inheritance:r /grant:r "*$($owner.Value):(OI)(CI)F"
    if ($LASTEXITCODE -ne 0) { throw 'Cannot restrict test directory' }
    foreach ($path in (git ls-files '*.sh' '*.bat' '*.ps1')) {
        $contents = [IO.File]::ReadAllText((Resolve-Path $path).Path)
        if ($path.EndsWith('.sh')) {
            if ($contents.Contains("`r")) { throw "Expected LF in $path" }
        } elseif ($contents -match "(?<!`r)`n") { throw "Expected CRLF in $path" }
    }
    $wrappers = @(Get-ChildItem configs/*/*/Windows/scripts/generate-local-tls.ps1)
    if ($wrappers.Count -ne 4) { throw 'Missing Windows TLS wrapper' }
    foreach ($script in $wrappers) {
        $profile = $script.Directory.Parent.Parent.Parent.Name
        $env:CA_DIR = Join-Path $root "$profile-ca"
        $env:SSL_DIR = Join-Path $root $profile
        & $script.FullName
        & $script.FullName --renew
        if (!(Test-Path "$env:CA_DIR/ca.key")) { throw "CA missing for $profile" }
        foreach ($file in (Get-ChildItem $env:CA_DIR,$env:SSL_DIR -File)) {
            $rules = (Get-Acl $file.FullName).GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier])
            if (!$rules.Count) { throw "Missing ACL for $file" }
            foreach ($rule in $rules) {
                if ($rule.IdentityReference.Value -ne $owner.Value) { throw "Unexpected access to $file" }
            }
        }
        if ($profile -eq 'MongoDB' -and $TestMongoDB) {
            $template = Join-Path $script.Directory.Parent.FullName 'mongod.conf'
            & "$PSScriptRoot/mongodb-windows.ps1" -Work $env:SSL_DIR -Template $template
        }
    }
} finally {
    Remove-Item -Recurse -Force -LiteralPath $root
}
