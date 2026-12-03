@echo off
setlocal
title Install moct
py -3 -c "import sys; sys.exit(sys.version_info < (3, 9))" >nul 2>nul
if errorlevel 1 goto need_python
py -3 -X utf8 "%~dp0setup_moct.py" %*
set "moct_status=%errorlevel%"
goto finish
:need_python
echo Install Python 3.9 or later with the Windows Python launcher from https://www.python.org/downloads/windows/
echo Then reopen this installer.
set "moct_status=1"
:finish
if "%~1"=="" pause
exit /b %moct_status%
