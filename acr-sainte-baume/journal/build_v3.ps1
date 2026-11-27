# v3 : paquet redécoupé avec le placement relevé à la v2 (première route physique de la spéciale), puis décor
$ErrorActionPreference = 'Continue'
$env:PYTHONIOENCODING = 'utf-8'
Set-Location (Split-Path $PSScriptRoot -Parent)
$t0 = Get-Date
python scripts\tout_lancer.py --seulement 16 *> journal\build_v3.donnees.log
"paquet : code $LASTEXITCODE"
if ($LASTEXITCODE -ne 0) { "DONNÉES EN ÉCHEC"; "FIN"; exit 1 }
pwsh -ExecutionPolicy Bypass -File pc\etape2_unreal\scripts_pc\chaine_decor.ps1 -SansPaquet 2>&1
"durée de tout : $([int]((Get-Date) - $t0).TotalMinutes) min"
"FIN"
