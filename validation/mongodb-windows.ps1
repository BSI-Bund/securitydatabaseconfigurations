# Run from windows.ps1 against its temporary, ACL-restricted certificate directory.
param([Parameter(Mandatory)][string]$Work, [Parameter(Mandatory)][string]$Template)
$ErrorActionPreference = 'Stop'
$archive = Join-Path $Work 'mongodb.zip'
# Reproduce the reported Windows PEM import failure on the exact affected build.
$url = 'https://fastdl.mongodb.org/windows/mongodb-windows-x86_64-8.0.13.zip'
Invoke-WebRequest -Uri $url -OutFile $archive -TimeoutSec 300
# Pinned from the vendor's .zip.sha256 file.
if ((Get-FileHash $archive -Algorithm SHA256).Hash -ne '06eb225e91ad79ef92de74b0b6e14f02118236327815c02145c297f653d9c8cc') {
    throw 'Unexpected MongoDB archive checksum'
}
Expand-Archive -LiteralPath $archive -DestinationPath "$Work/bin"
$server = Get-ChildItem "$Work/bin" -Recurse -Filter mongod.exe -File | Select-Object -First 1
if (!$server) { throw 'mongod.exe missing' }
$dir = $Work.Replace('\','/')
New-Item -ItemType Directory -Path "$Work/mongodb","$Work/log" | Out-Null
$config = (Get-Content -Raw -LiteralPath $Template).Replace('C:\\data\\', "$dir/").Replace('\\','/')
$config | Set-Content -LiteralPath "$Work/test.conf" -Encoding utf8NoBOM
$process = Start-Process -FilePath $server.FullName -WorkingDirectory $Work -ArgumentList '--config','test.conf' -PassThru
try {
    for ($i = 0; $i -lt 60; $i++) {
        if ($process.HasExited) { throw "MongoDB exited with code $($process.ExitCode)" }
        if ((Test-Path "$Work/log/mongod.log") -and (Select-String -Quiet -Path "$Work/log/mongod.log" -SimpleMatch 'Waiting for connections')) {
            Push-Location $Work
            try {
                'Q' | openssl s_client -connect 127.0.0.1:27018 -verify_ip 127.0.0.1 -verify_return_error -CAfile test-ca.pem -cert mongo-client.pem -key mongo-client.pem -brief
                if ($LASTEXITCODE -ne 0) { throw 'MongoDB mTLS handshake failed' }
            } finally { Pop-Location }
            return
        }
        Start-Sleep -Seconds 1
    }
    throw 'MongoDB startup timed out'
} catch {
    if (Test-Path "$Work/log/mongod.log") { Get-Content "$Work/log/mongod.log" -Tail 10 }
    throw
} finally {
    if (!$process.HasExited) { $process.Kill(); $process.WaitForExit() }
    $process.Dispose()
}
