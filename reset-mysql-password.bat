@echo off
rem Sets a new MySQL root password, then connects the store to MySQL.
cd /d "%~dp0"
echo Windows will ask for permission. Choose Yes.
powershell -NoProfile -Command "try { $p = Start-Process powershell -Verb RunAs -Wait -PassThru -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File \"' + (Resolve-Path 'tools\reset-mysql-password.ps1').Path + '\"'); exit $p.ExitCode } catch { exit 1 }"
if errorlevel 1 (
  echo The password was not changed.
  pause
  exit /b 1
)
echo.
echo Password changed. Now type the new password once more to connect the store.
call "%~dp0setup-database.bat"
