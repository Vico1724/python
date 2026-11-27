#Requires -Version 7.2
<#
.SYNOPSIS
  Refait tout d'un trait, des données au décor cuit : étapes Python, route physique, chaîne Unreal, relecture.
  N'écrit RIEN dans le jeu : à la fin, les fichiers sont dans <atelier>\construction\ajout_ceyreste\dist (route physique,
  table autonome, spécification du menu) et <atelier>\unreal\dist (décor) ; l'installation est 5_installer.ps1 (ou
  construire_et_installer.ps1, qui enchaîne les deux). JAMAIS EXÉCUTÉ (reprise du 27/11/2026, voir docs/guide_pc.md).

  Ordre, et pourquoi :
    1. scripts\tout_lancer.py --depuis 8 --sans-telechargement --sans-rendus : toute la chaîne de la montée à partir du
       modèle 3D (8, 11, 12, 31, 37, 41, 44, 45, 39, 10, 9, 13, 14, 150, 16), sans retéléchargement : la route physique,
       le relevé du placement et le décor sortent de la même génération (docs/ETAT.md, « écart de 87 instances ») ;
    2. pc\scripts\4_construire.ps1 -Ciel -Asphalte -Personnages -Relief (route physique en mode ajout, copie de Hafren
       South, table autonome ; refusée si le jeu tourne : la chaîne continue sans elle et le signale), puis
       outils\relever_placement.py : le décor se pose dans le repère de la route physique, il faut donc ce relevé AVANT
       la pose. Si le placement a bougé (première route en mode ajout), le paquet (16) est refait avec le nouveau relevé ;
    3. pc\etape2_unreal\scripts_pc\chaine_decor.ps1 -SansPaquet (incrémental ; -Complet pour tout réimporter).

.PARAMETER Relief  micro-relief de la chaussée physique en mm d'écart type (3,3 ; 0 = lisse ; 2,5 en repli)
.EXAMPLE
  pwsh -NoProfile -ExecutionPolicy Bypass -File pc\scripts\7_tout_refaire.ps1 -Journal C:\tmp\cey_v1.log
#>
param([string]$Journal = (Join-Path $env:TEMP 'ceyreste_tout_refaire.log'), [double]$Relief = 3.3, [switch]$Complet,
      [string]$Moteur = 'C:\Program Files\Epic Games\UE_5.6\Engine\Binaries\Win64', [string]$Projet)
$ErrorActionPreference = 'Continue'
$env:PYTHONIOENCODING = 'utf-8'
$racine = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
. "$PSScriptRoot\commun.ps1"
$Travail = $script:TravailParDefaut
$rapportEtape1 = Join-Path (Get-DossierRoute $Travail) 'stage-ceyreste.report.json'
$placement = 'pc\etape2_unreal\releves\placement_etape1.json'
Set-Location $racine
$t0 = Get-Date
function Court([string]$l, [int]$n = 240) { $l.Substring(0, [Math]::Min($n, $l.Length)) }
function Empreinte([string]$f) { if (Test-Path $f) { (Get-FileHash $f -Algorithm SHA256).Hash } else { '' } }
# Première fois (pas de relevé de placement) : paquet au sol « photo » d'abord ; le sol « façon jeu » et le découpage du
# décor suivent la route physique (étape 16 refaite plus bas, après relever_placement.py).
$premiere = -not (Test-Path $placement)
$sol = if ($premiere) { @('--', '--sol', 'photo') } else { @() }
"=== données (8 -> 16)$(if ($premiere) { ' : première fois, sol photo en attendant le relevé de placement' })" | Set-Content $Journal -Encoding utf8
python scripts\tout_lancer.py --depuis 8 --sans-telechargement --sans-rendus @sol *>> $Journal
if ($LASTEXITCODE -ne 0) { "DONNÉES EN ÉCHEC : voir $Journal"; "FIN"; exit 1 }
Select-String -Path $Journal -Pattern 'Traceback|rocaille :|herbes :|bord de route :|fourré|bords ouverts|arbres :|parois rocheuses|"instances":|obstacles :|attention :|"erreurs"' |
    Select-Object -Last 16 | ForEach-Object { Court $_.Line }
"données : $([int]((Get-Date) - $t0).TotalMinutes) min"
if (Test-JeuLance) {
    "ROUTE PHYSIQUE NON CONSTRUITE : le jeu tourne (à refaire jeu fermé, Steam hors ligne : pc\scripts\4_construire.ps1 -Ciel -Asphalte -Personnages)"
} else {
    $j1 = [IO.Path]::ChangeExtension($Journal, '.etape1.log')
    # -CellulesOfficiels : officiels du départ (A0I1) et de l'arrivée (0QY7) de Hafren, reportés chez nous (méthode B du
    # Grand Caunet), avec les correctifs des retouches 0008 (foule de l'arrivée, officiels hors chaussée) et 0010 (STOP)
    $r = $Relief.ToString([cultureinfo]::InvariantCulture)
    pwsh -NoProfile -ExecutionPolicy Bypass -Command "& 'pc\scripts\4_construire.ps1' -Ciel -Asphalte -Personnages -Relief $r -CellulesDecor '1LS8FPM8JIMX697U3QIPKC01K' -ExclureVisuels 'decor' -CellulesOfficiels 'A0I1JHQ2458PSST2XD0UTWQ2I','0QY7AIYF1F7BYQ1BH0V2NX22R'" *> $j1
    "route physique : code $LASTEXITCODE ; lignes FAIL : $((Select-String -Path $j1 -Pattern '^FAIL|ÉCHEC' | Measure-Object).Count)"
    Select-String -Path $j1 -Pattern 'relief ajouté|ALL PASS|TABLE AUTONOME CONFORME|^FAIL|ÉCHEC' | Select-Object -Last 6 | ForEach-Object { Court $_.Line }
    $avant = Empreinte $placement
    python pc\etape2_unreal\outils\relever_placement.py --rapport $rapportEtape1 2>&1 | Select-Object -Last 2 | ForEach-Object { Court "$_" }
    if (-not (Test-Path $placement)) { "PAS DE RELEVÉ DE PLACEMENT ($placement) : route physique en échec ? voir $j1"; "FIN"; exit 1 }
    if ($premiere -or (Empreinte $placement) -ne $avant) {
        # le paquet a été découpé avec l'ancien placement : le refaire (piège noté sur La Sainte Baume, DECISIONS 24)
        "placement changé : paquet (16) refait avec le nouveau relevé"
        python scripts\tout_lancer.py --seulement 16 *>> $Journal
        if ($LASTEXITCODE -ne 0) { "PAQUET EN ÉCHEC : voir $Journal"; "FIN"; exit 1 }
    }
}
$c = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', 'pc\etape2_unreal\scripts_pc\chaine_decor.ps1', '-SansPaquet', '-Moteur', $Moteur)
if ($Projet) { $c += @('-Projet', $Projet) }
if ($Complet) { $c += '-Complet' }
pwsh @c 2>&1
"durée de tout : $([int]((Get-Date) - $t0).TotalMinutes) min"
"FIN"
