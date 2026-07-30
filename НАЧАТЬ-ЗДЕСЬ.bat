@echo off
rem ==========================================================================
rem  Двойной клик по этому файлу открывает меню USPEX.
rem ==========================================================================
chcp 65001 >nul
set "PYTHONUTF8=1"
cd /d "%~dp0"

rem -- Ищем интерпретатор Python: сначала py, потом python --
where py >nul 2>nul
if %errorlevel%==0 (
    py -m uspex_wrapper menu
    goto :end
)

where python >nul 2>nul
if %errorlevel%==0 (
    python -m uspex_wrapper menu
    goto :end
)

echo.
echo [!] Python не найден. Установите Python 3.8+ с https://www.python.org/downloads/
echo     и при установке отметьте "Add Python to PATH".
echo.

:end
echo.
pause
