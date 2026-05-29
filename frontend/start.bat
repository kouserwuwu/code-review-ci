@echo off
CHCP 65001 >nul
title OA Portal Launcher
color 09

echo.
echo   ============================================
echo     AI Agents - OA Portal
echo   ============================================
echo.

set "ROOT=%~dp0.."
for %%i in ("%ROOT%") do set "ROOT_ABS=%%~fi"

:: 1. Chatbot Internal (port 8000)
echo [1/4] Chatbot Internal...
curl -s http://127.0.0.1:8000/health >nul 2>&1 && (
    echo   Already running
) || (
    echo   Starting...
    start "svc-oa-chatbot" /min cmd /c "cd /d %ROOT_ABS%\chatbot_v1 && set PYTHONPATH=src && python -m chatbot.api.server"
    call :wait_port 8000
)

:: 2. NL2SQL (port 8001)
echo [2/4] NL2SQL Agent...
curl -s http://127.0.0.1:8001/health >nul 2>&1 && (
    echo   Already running
) || (
    echo   Starting...
    start "svc-oa-nl2sql" /min cmd /c "cd /d %ROOT_ABS%\nl2sql_agent && set PYTHONPATH=src && python -m nl2sql.api.server"
    call :wait_port 8001
)

:: 3. Frontend
echo.
echo [3/3] OA Portal...
start "svc-oa-frontend" /min cmd /c "cd /d %ROOT_ABS%\oa_portal && npm run dev"
call :wait_url 5174

:: 5. Open browser
echo.
echo   Opening http://localhost:5174 ...
start "" http://localhost:5174

echo   All services ready.
timeout /t 2 /nobreak >nul
exit

:wait_port
set /a tries=0
:loop_port
timeout /t 2 /nobreak >nul
set /a tries+=1
curl -s http://127.0.0.1:%1/health >nul 2>&1 && goto :eof
if %tries% geq 15 goto :eof
goto loop_port

:wait_url
set /a tries=0
:loop_url
timeout /t 2 /nobreak >nul
set /a tries+=1
curl -s http://127.0.0.1:%1 >nul 2>&1 && goto :eof
if %tries% geq 20 goto :eof
goto loop_url
