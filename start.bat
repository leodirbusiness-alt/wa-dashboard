@echo off
title WA Dashboard
echo.
echo  WA Dashboard - Starting...
echo  ==========================
echo.
echo  Scheduler: Every 4 hours
echo  Server: http://192.168.11.115:8080
echo.
echo  Keep this window open.
echo  Press Ctrl+C to stop.
echo.

REM Start the web server in background
start /b python "%~dp0serve.py"

REM Run the scheduler (blocks)
python "%~dp0scheduler.py"
