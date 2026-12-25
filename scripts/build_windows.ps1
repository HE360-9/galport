param(
    [string]$Python = "python",
    [string]$Name = "GalPort",
    [switch]$Zip
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root

& $Python -c "import PyInstaller, tkinterdnd2, customtkinter, PIL" 2>$null
if ($LASTEXITCODE -ne 0) {
    throw "缺少打包依赖。先运行: $Python -m pip install pyinstaller customtkinter pillow tkinterdnd2"
}

# Use onedir: onefile extraction fails in this environment when the executable
# itself is launched from a path containing non-ASCII characters. A portable
# folder keeps the bundled runtime and works from Chinese paths.
& $Python -m PyInstaller `
    --noconfirm --clean --windowed --onedir --name $Name `
    --icon "galport\data\galport.ico" `
    --add-data "galport\data;galport\data" `
    --add-data "galport\wrapper;galport\wrapper" `
    --collect-all tkinterdnd2 `
    --collect-all customtkinter `
    galport_app.py
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller 构建失败"
}

$distDir = Join-Path $root "dist\$Name"
if (-not (Test-Path -LiteralPath $distDir)) {
    throw "构建目录不存在: $distDir"
}
$version = (& $Python -c "from galport import __version__; print(__version__)").Trim()
$readme = Join-Path $root "packaging\README_portable.txt"
if (Test-Path -LiteralPath $readme) {
    Copy-Item -LiteralPath $readme -Destination (Join-Path $distDir "README.txt") -Force
}
$shortcutScript = Join-Path $root "packaging\Create-Desktop-Shortcut.cmd"
if (Test-Path -LiteralPath $shortcutScript) {
    Copy-Item -LiteralPath $shortcutScript -Destination (Join-Path $distDir "Create-Desktop-Shortcut.cmd") -Force
}
Write-Output "Portable app: $(Join-Path $distDir "$Name.exe")"

if ($Zip) {
    $releaseDir = Join-Path $root "release"
    New-Item -ItemType Directory -Force -Path $releaseDir | Out-Null
    $zipPath = Join-Path $releaseDir "GalPort-$version-win64-portable.zip"
    if (Test-Path -LiteralPath $zipPath) {
        Remove-Item -LiteralPath $zipPath -Force
    }
    Compress-Archive -Path $distDir -DestinationPath $zipPath -CompressionLevel Optimal
    Write-Output "ZIP: $zipPath"
}
