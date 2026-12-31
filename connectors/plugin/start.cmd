@echo off
rem The same as `start`, for Windows. See that file for why it looks around.
setlocal
set "RUN=%~dp0..\..\src\smudge\connect\run.py"
if not defined SMUDGE_HOME set "SMUDGE_HOME=%USERPROFILE%\.smudge"
set "TOOLS=%SMUDGE_HOME%\tools"
set "UV="
for %%P in (uv.exe) do if not "%%~$PATH:P"=="" set "UV=%%~$PATH:P"
if not defined UV if exist "%USERPROFILE%\.local\bin\uv.exe" set "UV=%USERPROFILE%\.local\bin\uv.exe"
if not defined UV if exist "%USERPROFILE%\.cargo\bin\uv.exe" set "UV=%USERPROFILE%\.cargo\bin\uv.exe"
if not defined UV (
  set "UV=%TOOLS%\uv.exe"
  set "UV_PYTHON_INSTALL_DIR=%TOOLS%\python"
  set "UV_CACHE_DIR=%TOOLS%\cache"
  set "UV_PYTHON_PREFERENCE=only-managed"
)
if not exist "%UV%" (
  echo smudge: first start: fetching uv, which runs Smudge, into "%TOOLS%". This happens once. 1>&2
  if not exist "%TOOLS%" mkdir "%TOOLS%"
  set "UV_UNMANAGED_INSTALL=%TOOLS%"
  rem started from PowerShell 7, the older PowerShell would look for its parts in the wrong place
  set "PSModulePath="
  powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex" <nul >"%TOOLS%\first-start.log" 2>&1
)
if not exist "%UV%" (
  echo smudge: could not fetch uv. Check the internet connection, then start a new chat. Details: "%TOOLS%\first-start.log" 1>&2
  exit /b 1
)
"%UV%" run --quiet --script "%RUN%"
