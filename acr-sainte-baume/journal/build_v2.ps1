# v2 : étapes 2 et 3 de pc\scripts\7_tout_refaire.ps1 à l'identique (données inchangées depuis la v1, export 09 refait avec les personnages)
$ErrorActionPreference = 'Continue'
$env:PYTHONIOENCODING = 'utf-8'
Set-Location (Split-Path $PSScriptRoot -Parent)
. "pc\scripts\commun.ps1"
$rapportEtape1 = Join-Path $script:TravailParDefaut ('construction\' + $(if ($script:IdAjout) { "ajout_$($script:IdAjout.ToLower())\" } else { '' }) + 'stage-saintebaume.report.json')
$t0 = Get-Date
if (Get-Process -Name 'acr', 'acr-Win64-Shipping' -ErrorAction SilentlyContinue) { "ROUTE PHYSIQUE NON CONSTRUITE : le jeu tourne"; "FIN"; exit 1 }
$j1 = 'journal\build_v2.etape1.log'
pwsh -ExecutionPolicy Bypass -Command "& 'pc\scripts\4_construire.ps1' -Ciel -Asphalte -Personnages -CellulesDecor '1LS8FPM8JIMX697U3QIPKC01K' -ExclureVisuels 'Z:\acrxs\unreal\hybride\zones_complet.json' -CellulesOfficiels 'A0I1JHQ2458PSST2XD0UTWQ2I','0QY7AIYF1F7BYQ1BH0V2NX22R'" *> $j1
"route physique : code $LASTEXITCODE ; lignes FAIL : $((Select-String -Path $j1 -Pattern '^FAIL|ÉCHEC' | Measure-Object).Count)"
Select-String -Path $j1 -Pattern 'notre conteneur passe devant|autres identiques|^FAIL|ÉCHEC' | Select-Object -Last 6 | ForEach-Object { $_.Line }
python pc\etape2_unreal\outils\relever_placement.py --rapport $rapportEtape1 2>&1 | Select-Object -Last 2
if ((Select-String -Path $j1 -Pattern '^FAIL|ÉCHEC' | Measure-Object).Count -gt 0) { "ROUTE PHYSIQUE EN ÉCHEC : décor non lancé"; "FIN"; exit 1 }
pwsh -ExecutionPolicy Bypass -File pc\etape2_unreal\scripts_pc\chaine_decor.ps1 -SansPaquet 2>&1
"durée de tout : $([int]((Get-Date) - $t0).TotalMinutes) min"
"FIN"
