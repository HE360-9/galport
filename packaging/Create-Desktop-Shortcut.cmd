@echo off
setlocal EnableExtensions
chcp 65001 >nul
set "APP=%~dp0GalPort.exe"

if not exist "%APP%" (
    echo.
    echo 找不到 GalPort.exe。
    echo 请把本文件和 GalPort.exe 放在同一个文件夹里。
    echo.
    pause
    exit /b 1
)

if /i "%~1"=="--create" (
    call :create
    exit /b %errorlevel%
)
if /i "%~1"=="--create-launch" (
    call :create
    if errorlevel 1 exit /b 1
    start "" "%APP%"
    exit /b 0
)
if /i "%~1"=="--delete" (
    call :delete
    exit /b %errorlevel%
)

:menu
cls
echo.
echo   GalPort 快捷方式
echo   ================
echo.
echo   [1] 直接启动 GalPort
echo   [2] 创建桌面快捷方式并启动
echo   [3] 只创建桌面快捷方式
echo   [4] 删除桌面快捷方式
echo   [5] 退出
echo.
set "CHOICE="
set /p "CHOICE=请选择 [1-5]: "
if "%CHOICE%"=="1" (
    start "" "%APP%"
    exit /b 0
)
if "%CHOICE%"=="2" (
    call :create
    if errorlevel 1 goto menu
    start "" "%APP%"
    exit /b 0
)
if "%CHOICE%"=="3" (
    call :create
    if errorlevel 1 goto menu
    pause
    exit /b 0
)
if "%CHOICE%"=="4" (
    call :delete
    pause
    goto menu
)
if "%CHOICE%"=="5" exit /b 0
goto menu

:create
powershell -NoProfile -ExecutionPolicy Bypass -Command "$app = $env:APP; $desktop = [Environment]::GetFolderPath('Desktop'); $shell = New-Object -ComObject WScript.Shell; $shortcut = $shell.CreateShortcut((Join-Path $desktop 'GalPort.lnk')); $shortcut.TargetPath = $app; $shortcut.WorkingDirectory = Split-Path -Parent $app; $shortcut.IconLocation = $app + ',0'; $shortcut.Description = 'GalPort - PC Galgame Android'; $shortcut.Save()"
if errorlevel 1 (
    echo.
    echo 创建桌面快捷方式失败。
    exit /b 1
)
echo.
echo 已创建桌面快捷方式: GalPort.lnk
exit /b 0

:delete
powershell -NoProfile -ExecutionPolicy Bypass -Command "$lnk = Join-Path ([Environment]::GetFolderPath('Desktop')) 'GalPort.lnk'; if (Test-Path -LiteralPath $lnk) { Remove-Item -LiteralPath $lnk -Force; Write-Output '已删除桌面快捷方式。' } else { Write-Output '桌面上没有 GalPort.lnk。' }"
exit /b 0
