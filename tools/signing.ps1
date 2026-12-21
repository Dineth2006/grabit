# The private seed never enters the checkout or the console.
param([ValidateSet('Initialize','Sign','Upload')][string]$Mode = 'Initialize')
$ErrorActionPreference = 'Stop'
Set-Location "$PSScriptRoot\.."
Add-Type -AssemblyName System.Security
$directory = Join-Path $env:LOCALAPPDATA 'GrabIt-Release'
$path = Join-Path $directory 'signing.dpapi'
$scope = [Security.Cryptography.DataProtectionScope]::CurrentUser
$python = '.\.venv\Scripts\python.exe'
if ($Mode -eq 'Initialize' -and !(Test-Path $path)) {
    if (Test-Path app/release_key.py) { throw 'This checkout already trusts a key. Recover the original signing seed.' }
    New-Item -ItemType Directory -Force $directory | Out-Null
    $seed = New-Object byte[] 32
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    $rng.GetBytes($seed)
    $rng.Dispose()
    [IO.File]::WriteAllBytes($path, [Security.Cryptography.ProtectedData]::Protect($seed, $null, $scope))
}
$bytes = [Security.Cryptography.ProtectedData]::Unprotect([IO.File]::ReadAllBytes($path), $null, $scope)
try {
    $env:GRABIT_SIGNING_KEY = [Convert]::ToBase64String($bytes)
    & $python -B -m tools.release key
    if ($LASTEXITCODE) { throw 'Signing key mismatch' }
    if ($Mode -eq 'Sign') {
        & $python -B -m tools.release sign
        if ($LASTEXITCODE) { throw 'Signing failed' }
    }
    if ($Mode -eq 'Upload') {
        $env:GRABIT_SIGNING_KEY | gh secret set GRABIT_SIGNING_KEY --repo Dineth2006/grabit --env release
        if ($LASTEXITCODE) { throw 'GitHub secret setup failed' }
    }
} finally {
    Remove-Item Env:GRABIT_SIGNING_KEY
    [Array]::Clear($bytes,0,$bytes.Length)
}
