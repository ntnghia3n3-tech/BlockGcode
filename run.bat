@echo off
rem Chay Block Gcode Generator. Nhay dup vao file nay.
pushd "%~dp0"
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY (
    echo Khong tim thay Python. Hay cai Python 3.8 tro len, giu muc "tcl/tk".
    pause
    popd
    exit /b 1
)
%PY% blockgcode.py
if errorlevel 1 (
    echo.
    echo Chuong trinh dung vi loi. Xem thong bao o tren.
    pause
)
popd
