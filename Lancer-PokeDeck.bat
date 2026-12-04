@echo off
setlocal
cd /d "%~dp0"
set "PYEXE="
set "PYARGS="
if exist "%LOCALAPPDATA%\Programs\Python\Python314\python.exe" set "PYEXE=%LOCALAPPDATA%\Programs\Python\Python314\python.exe"
if defined PYEXE goto run
py -3 -c "import sys,tkinter;sys.exit(sys.version_info < (3,10))" >nul 2>nul
if not errorlevel 1 (set "PYEXE=py" & set "PYARGS=-3" & goto run)
python -c "import sys,tkinter;sys.exit(sys.version_info < (3,10))" >nul 2>nul
if not errorlevel 1 (set "PYEXE=python" & goto run)
echo Premiere installation : Python est necessaire. Installation officielle via WinGet...
where winget >nul 2>nul
if errorlevel 1 goto missing
winget install --id Python.Python.3.14 -e --source winget --scope user --accept-package-agreements --accept-source-agreements --disable-interactivity
if exist "%LOCALAPPDATA%\Programs\Python\Python314\python.exe" (set "PYEXE=%LOCALAPPDATA%\Programs\Python\Python314\python.exe" & goto run)
py -3 -c "import sys,tkinter;sys.exit(sys.version_info < (3,10))" >nul 2>nul
if not errorlevel 1 (set "PYEXE=py" & set "PYARGS=-3" & goto run)
goto missing
:run
"%PYEXE%" %PYARGS% bootstrap.py %*
if errorlevel 1 pause
exit /b
:missing
echo Installation automatique indisponible. Installe Python 3.10+ avec tkinter depuis python.org puis relance.
start "" "https://www.python.org/downloads/windows/"
pause
exit /b 1
