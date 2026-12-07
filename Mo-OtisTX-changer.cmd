@echo off
setlocal
title OtisTX changer
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\Start-OtisTX-changer.ps1" -Background
if errorlevel 1 pause
endlocal
