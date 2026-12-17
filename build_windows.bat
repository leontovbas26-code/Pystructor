@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  set "PYTHON=python"
) else (
  set "PYTHON=py -3.12"
)
if not exist ".venv-build\Scripts\python.exe" (
  %PYTHON% -m venv .venv-build
  if errorlevel 1 (
    echo Could not create the build environment. Install Python 3.12 and try again.
    pause
    exit /b 1
  )
)
set "BUILD_PYTHON=%~dp0.venv-build\Scripts\python.exe"
"%BUILD_PYTHON%" -m pip install --disable-pip-version-check -r requirements-build.txt
if errorlevel 1 (
  echo Could not install the pinned build dependencies.
  pause
  exit /b 1
)
"%BUILD_PYTHON%" -m PyInstaller --noconfirm --clean --onefile --windowed --name Pystructor pystructor.py
if errorlevel 1 (
  echo Build failed. Read the error above.
  pause
  exit /b 1
)
echo Build complete: dist\Pystructor.exe
pause
