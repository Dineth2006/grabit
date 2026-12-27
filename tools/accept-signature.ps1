param(
    [Parameter(Mandatory)][string]$Source,
    [Parameter(Mandatory)][string]$Destination,
    [Parameter(Mandatory)][string]$Version,
    [Parameter(Mandatory)][string]$Publisher
)
$ErrorActionPreference = "Stop"
$file = Get-Item -LiteralPath $Source
$original = Get-Item -LiteralPath $Destination
if ($file.Name -cne $original.Name) { throw "Unexpected signed filename" }
$signature = Get-AuthenticodeSignature -LiteralPath $file.FullName
if ($signature.Status -ne "Valid" -or !$signature.TimeStamperCertificate -or
    $signature.SignerCertificate.Subject -cne $Publisher) {
    throw "Expected a trusted, timestamped signature from the configured publisher on $($file.Name)"
}
$info = $file.VersionInfo
if ($info.ProductName.TrimEnd() -cne "GrabIt" -or $info.ProductVersion.TrimEnd() -cne $Version -or
    $info.FileVersion.TrimEnd() -cne $Version -or
    $info.CompanyName.TrimEnd() -cne $original.VersionInfo.CompanyName.TrimEnd()) {
    throw "Signed file identity does not match this GrabIt build"
}
Copy-Item -LiteralPath $file.FullName -Destination $original.FullName -Force
