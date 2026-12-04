@echo off
setlocal EnableExtensions DisableDelayedExpansion
title Echo Rent - Start
pushd "%~dp0"
if errorlevel 1 exit /b 1

set "RENTAL_NO_PAUSE="
set "RENTAL_NO_BROWSER="
:read_options
if "%~1"=="" goto check_docker
if /i "%~1"=="--no-pause" set "RENTAL_NO_PAUSE=1"
if /i "%~1"=="--no-browser" set "RENTAL_NO_BROWSER=1"
shift
goto read_options

:check_docker
echo === Echo Rent ===
where docker >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Docker Desktop is not installed or Docker is not in PATH.
    goto failed
)
docker compose version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Docker Compose is unavailable. Please update Docker Desktop.
    goto failed
)
docker info >nul 2>&1
if not errorlevel 1 goto check_configuration
echo Starting Docker Desktop...
if not exist "%ProgramFiles%\Docker\Docker\Docker Desktop.exe" (
    echo [ERROR] Please open Docker Desktop and run this file again.
    goto failed
)
powershell.exe -NoProfile -Command "Start-Process -FilePath ($env:ProgramFiles + '\Docker\Docker\Docker Desktop.exe') -WindowStyle Hidden"
if errorlevel 1 goto failed
set "RENTAL_DOCKER_ATTEMPTS=0"
:wait_for_docker
docker info >nul 2>&1
if not errorlevel 1 goto check_configuration
set /a RENTAL_DOCKER_ATTEMPTS+=1 >nul
if %RENTAL_DOCKER_ATTEMPTS% GEQ 60 (
    echo [ERROR] Docker engine is not ready. Check Docker Desktop and try again.
    goto failed
)
powershell.exe -NoProfile -Command "Start-Sleep -Seconds 2"
goto wait_for_docker

:check_configuration
if not exist ".env" goto bootstrap
if not exist ".secrets\private.pem" goto bootstrap
if not exist ".secrets\public.pem" goto bootstrap
goto launch

:bootstrap
if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Initial setup is required. Follow README.md to install Python dependencies.
    goto failed
)
echo Preparing local configuration without overwriting existing secrets...
".venv\Scripts\python.exe" infrastructure\scripts\bootstrap.py
if errorlevel 1 goto failed
if not exist ".secrets\public.pem" (
    echo [ERROR] Public key is missing. Restore the matching key; do not replace existing keys.
    goto failed
)

:launch
echo Starting services. The first build may take a few minutes...
docker compose up -d --build --wait
if errorlevel 1 goto failed
docker compose exec -T nginx nginx -t
if errorlevel 1 goto failed
docker compose exec -T nginx nginx -s reload
if errorlevel 1 goto failed
set "RENTAL_PORT=8001"
for /f "usebackq tokens=1,* delims==" %%A in (".env") do if /i "%%A"=="APP_PORT" set "RENTAL_PORT=%%B"
echo.
echo Ready: http://localhost:%RENTAL_PORT%
echo Administrator account: .secrets\demo-account.json
echo Stop services without removing data: docker compose stop
if not defined RENTAL_NO_BROWSER start "" "http://localhost:%RENTAL_PORT%"
popd
if not defined RENTAL_NO_PAUSE pause
exit /b 0

:failed
echo.
echo Startup failed. See the error above. Data volumes have not been deleted.
popd
if not defined RENTAL_NO_PAUSE pause
exit /b 1
