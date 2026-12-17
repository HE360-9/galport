@echo off
setlocal
pushd "%~dp0"
python -m galport %*
set "RC=%ERRORLEVEL%"
popd
endlocal & exit /b %RC%
