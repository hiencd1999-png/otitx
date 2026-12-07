@echo off
setlocal
title OtisTX changer - Cai dat sach
cd /d "%~dp0"
echo OtisTX changer - CAI DAT SACH GALAXY S9 EXYNOS STARLTE
echo Tu dong tiep tuc lan loi truoc neu du dieu kien; neu khong se cai sach.
echo Cai sach se XOA UNG DUNG VA TOAN BO BO NHO TRONG. Resume khong format lai.
echo.
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0BoCai\Install-OtisTX.ps1" -Mode AutoInstall -Unattended
set "RESULT=%ERRORLEVEL%"
echo.
if not "%RESULT%"=="0" (
 echo STOPPED. Doc loi va BoCai\Logs truoc khi chay lai.
 pause
) else (
 echo SUCCESS. Da cai ROM OtisTX va xac nhan man hinh Home.
 timeout /t 8 /nobreak >nul
)
exit /b %RESULT%
