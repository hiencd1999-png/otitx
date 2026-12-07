@echo off
setlocal
title OtisTX changer - Thu thap thong tin may Android
if not exist "%~dp0tools\device-info\Collect-DeviceInfo.ps1" (
  echo Khong tim thay tools\device-info\Collect-DeviceInfo.ps1.
  echo Hay giu file BAT cung thu muc data va tools.
  pause
  exit /b 1
)
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\device-info\Collect-DeviceInfo.ps1" -Root "%~dp0." %*
exit /b %errorlevel%
