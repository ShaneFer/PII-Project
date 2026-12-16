@echo off
setlocal
cd /d "%~dp0"
if not exist "runtime\python.exe" (
    echo Extract the entire ZIP before running this file.
    pause
    exit /b 1
)
"runtime\python.exe" -B -c "import ctypes; [ctypes.WinDLL(n) for n in ('msvcp140.dll', 'msvcp140_atomic_wait.dll', 'vcruntime140_threads.dll')]" 2>nul
if errorlevel 1 (
    echo This PC needs the Microsoft Visual C++ x64 runtime.
    echo Install or repair it from https://aka.ms/vc14/vc_redist.x64.exe
    echo Then run Start.cmd again.
    pause
    exit /b 1
)
"runtime\python.exe" -B -m scripts.serve %*
if errorlevel 1 (
    echo If the port is busy, try Start.cmd --port 5174 from a terminal.
    pause
    exit /b 1
)
