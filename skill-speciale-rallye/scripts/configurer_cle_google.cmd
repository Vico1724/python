@echo off
rem Double-cliquer ce fichier : il lance configurer_cle_google.ps1 sans blocage de Windows et garde la fenetre ouverte.
chcp 65001 >nul
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0configurer_cle_google.ps1" %*
echo.
pause
