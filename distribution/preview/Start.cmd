@echo off
setlocal DisableDelayedExpansion
echo PAOS Full - checking offline desktop prerequisites...
set "launcher=%SystemRoot%\py.exe"
if not exist "%launcher%" set "launcher=%LocalAppData%\Programs\Python\Launcher\py.exe"
set "check="
if "%~1"=="--check" set "check=--check"
"%launcher%" -3 -IB "%~dp0sdk\launch453.py" %check%
if errorlevel 1 (
  echo Check Python 3.11+, Windows py launcher, Tk and WSL. See CLEAN.md.
  if not defined check pause
  exit /b 1
)
