@echo off
title Universal Downloader
if not exist "%~dp0app\install\install.ps1" (
  echo Please extract the ZIP first: right-click it, choose "Extract All", then run this file from the extracted folder.
  pause
  exit /b 1
)
chcp 65001 >nul
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0app\install\install.ps1"
echo.
pause
