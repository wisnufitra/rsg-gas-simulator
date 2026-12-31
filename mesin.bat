@echo off
setlocal
set PYTHONUTF8=1
set "D=%~dp0"
if not exist "%D%.venv\siap_%COMPUTERNAME%.txt" (
  call "%D%pasang.bat"
  if errorlevel 1 exit /b 1
)
"%D%.venv\Scripts\python.exe" "%D%mesin.py" %*
exit /b %errorlevel%
