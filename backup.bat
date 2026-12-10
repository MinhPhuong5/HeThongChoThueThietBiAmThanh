@echo off
setlocal EnableExtensions DisableDelayedExpansion
title Echo Rent - Backup
pushd "%~dp0"
if errorlevel 1 exit /b 1

set "RENTAL_NO_PAUSE="
if /i "%~1"=="--no-pause" set "RENTAL_NO_PAUSE=1"

echo === Echo Rent - Backup ===

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Khong tim thay .venv\Scripts\python.exe. Hay cai dat moi truong Python truoc.
    goto failed
)

where docker >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Docker chua duoc cai dat hoac khong co trong PATH.
    goto failed
)

docker info >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Docker Desktop chua chay. Hay mo Docker Desktop roi thu lai.
    goto failed
)

echo Dang sao luu 3 database va kho anh (se tam dung container trong vai giay)...
".venv\Scripts\python.exe" infrastructure\scripts\backup\snapshots.py backup --project audio-rental --compose docker-compose.yml
if errorlevel 1 goto failed

echo.
echo [OK] Backup hoan tat! Hay F5 lai trang Suc khoe he thong de xem trang thai moi nhat.
popd
if not defined RENTAL_NO_PAUSE pause
exit /b 0

:failed
echo.
echo [ERROR] Backup that bai. Xem thong bao loi o tren.
popd
if not defined RENTAL_NO_PAUSE pause
exit /b 1
