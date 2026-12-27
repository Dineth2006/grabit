param(
    [string]$Python = ".\.venv\Scripts\python.exe",
    [ValidateSet("All","App","Installer")][string]$Stage = "All"
)
$ErrorActionPreference = "Stop"
Set-Location "$PSScriptRoot\.."

function Invoke-PythonStep {
    & $Python -B @args
    if ($LASTEXITCODE) { throw "Failed Python build step: $args" }
}

function Set-GrabItPublisherSignature([string]$File) {
    if (!$env:GRABIT_CERT_THUMBPRINT) { return }
    if (!$env:GRABIT_TIMESTAMP_URL) { throw 'Configure the certificate provider timestamp URL.' }
    $certificate = Get-Item -LiteralPath "Cert:\CurrentUser\My\$env:GRABIT_CERT_THUMBPRINT"
    $result = Set-AuthenticodeSignature -FilePath $File -Certificate $certificate -HashAlgorithm SHA256 -TimestampServer $env:GRABIT_TIMESTAMP_URL
    if ($result.Status -ne 'Valid') { throw $result.StatusMessage }
}

$version = Invoke-PythonStep -c "from app.version import __version__;print(__version__)"
$author = Invoke-PythonStep -c "from app.version import AUTHOR;print(AUTHOR)"
if ((Get-Content -Raw extension/manifest.json | ConvertFrom-Json).author -cne $author) {
    throw 'Extension author must match the desktop developer.'
}
if ($version -notmatch '^\d+\.\d+\.\d+$') { throw 'Invalid desktop version' }
if ($env:GITHUB_REF_TYPE -eq 'tag' -and $env:GITHUB_REF_NAME -cne "v$version") {
    throw "Version must match release tag v$version"
}
$compiler = @(
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
    (Get-Command iscc.exe -ErrorAction SilentlyContinue).Source
) | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1
if (!$compiler) { throw 'Install Inno Setup 6.7 or newer first.' }
if ($Stage -ne "Installer") {
    foreach ($file in (Get-ChildItem extension/*.js,app/ui/*.js)) {
        & node --check $file.FullName
        if ($LASTEXITCODE) { throw "Syntax check failed for $file" }
    }
    foreach ($test in (Get-ChildItem tests/*.cjs)) {
        & node $test.FullName
        if ($LASTEXITCODE) { throw "Extension checks failed: $test" }
    }
    Invoke-PythonStep -m unittest discover -s tests -v
    Invoke-PythonStep -m tools.release package
    Invoke-PythonStep -m tools.notices
    Invoke-PythonStep -m PyInstaller --noconfirm --distpath build/release/dist --workpath build/release/work GrabIt.spec
    Set-GrabItPublisherSignature "build/release/dist/GrabIt/GrabIt.exe"
}
if ($Stage -eq "App") { return }
& $compiler /Qp "/DMyAppVersion=$version" "/DMyAppAuthor=$author" installer.iss
if ($LASTEXITCODE) { throw 'Installer compilation failed.' }
foreach ($file in @("build/release/dist/GrabIt/GrabIt.exe", "output/$version/GrabIt-Setup-$version.exe")) {
    $info = (Get-Item -LiteralPath $file).VersionInfo
    # Inno Setup pads version strings with spaces in the PE resource.
    if ($info.CompanyName.TrimEnd() -cne $author -or $info.ProductName.TrimEnd() -cne "GrabIt" -or $info.ProductVersion.TrimEnd() -cne $version) {
        throw "Unexpected publisher or product metadata in $file"
    }
}
Set-GrabItPublisherSignature "output/$version/GrabIt-Setup-$version.exe"
Write-Host "Built output\$version. Sign the final files before release."

