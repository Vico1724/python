@echo off
rem Retire la Montee historique de Ceyreste et remet ce qui avait ete remplace. Jeu ferme.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0desinstaller_testeur.ps1" %*
pause
