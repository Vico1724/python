@echo off
rem Installe la Montee historique de Ceyreste (Assetto Corsa Rally, solo). Jeu ferme.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0installer_testeur.ps1" %*
pause
