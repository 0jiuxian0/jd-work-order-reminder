$ErrorActionPreference = "Stop"

$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$PythonDir = Join-Path $Root "runtime\python"
$DownloadDir = Join-Path $Root "build\cache\downloads"
$StampFile = Join-Path $Root "build\cache\requirements.txt"
$PythonVersion = "3.12.7"
$EmbedName = "python-$PythonVersion-embed-amd64.zip"
$EmbedUrl = "https://www.python.org/ftp/python/$PythonVersion/$EmbedName"
$GetPipUrl = "https://bootstrap.pypa.io/get-pip.py"

Write-Host "Bootstrapping project Python with PowerShell (no system Python required)..."

New-Item -ItemType Directory -Force -Path $DownloadDir | Out-Null

$EmbedZip = Join-Path $DownloadDir $EmbedName
if (-not (Test-Path $EmbedZip)) {
    Write-Host "Downloading $EmbedUrl"
    Invoke-WebRequest -Uri $EmbedUrl -OutFile $EmbedZip -UseBasicParsing
}

if (Test-Path $PythonDir) {
    Remove-Item $PythonDir -Recurse -Force
}
New-Item -ItemType Directory -Force -Path $PythonDir | Out-Null
Expand-Archive -Path $EmbedZip -DestinationPath $PythonDir -Force

$SitePackages = Join-Path $PythonDir "Lib\site-packages"
New-Item -ItemType Directory -Force -Path $SitePackages | Out-Null

$PthFile = Get-ChildItem -Path $PythonDir -Filter "python*._pth" | Select-Object -First 1
if (-not $PthFile) {
    throw "Embeddable python ._pth file not found"
}

@(
    "python312.zip",
    ".",
    "Lib/site-packages",
    "import site"
) | Set-Content -Path $PthFile.FullName -Encoding Ascii

Remove-Item Env:PYTHONHOME -ErrorAction SilentlyContinue
Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue

$PythonExe = Join-Path $PythonDir "python.exe"
if (-not (Test-Path $PythonExe)) {
    throw "python.exe not found in embed package"
}

$GetPip = Join-Path $DownloadDir "get-pip.py"
if (-not (Test-Path $GetPip)) {
    Write-Host "Downloading $GetPipUrl"
    Invoke-WebRequest -Uri $GetPipUrl -OutFile $GetPip -UseBasicParsing
}

& $PythonExe $GetPip --no-warn-script-location
if ($LASTEXITCODE -ne 0) {
    throw "get-pip failed with exit code $LASTEXITCODE"
}

$Requirements = Join-Path $Root "requirements.txt"
& $PythonExe -m pip install -r $Requirements --no-warn-script-location
if ($LASTEXITCODE -ne 0) {
    throw "pip install failed with exit code $LASTEXITCODE"
}

New-Item -ItemType Directory -Force -Path (Split-Path $StampFile) | Out-Null
Copy-Item $Requirements $StampFile -Force

Write-Host "Project Python ready: $PythonExe"
