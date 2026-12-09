@echo off
rem aiw launcher for Windows cmd and PowerShell: runs bin\aiw.py with Python 3.8+.
setlocal
where py >nul 2>nul
if %ERRORLEVEL%==0 (
  py -3 "%~dp0aiw.py" %*
) else (
  python "%~dp0aiw.py" %*
)
exit /b %ERRORLEVEL%
