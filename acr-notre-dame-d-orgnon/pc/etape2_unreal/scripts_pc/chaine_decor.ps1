#Requires -Version 7.2
<#
.SYNOPSIS
  Chaîne complète du décor : paquet -> factices -> import et pose dans Unreal -> cuisson -> relecture.
  N'écrit RIEN dans le jeu : le conteneur cuit reste dans Z:\acrxs\unreal\dist (zz_gc_gc_P.*), à installer ensuite
  avec la route physique (pc\scripts\4_construire.ps1 -Asphalte, puis copie dans ~mods, jeu fermé).

  Étapes :
    1. scripts\16_paquet_unreal.py (sauf -SansPaquet : le paquet vient d'être fabriqué par tout_lancer.py) ;
    2. outils\liste_factices.py puis scripts_editeur\creer_factices.py (matériaux et maillages du jeu, en factices) ;
    3. cellule du niveau supprimée ; pose incrémentale (reprise de La Sainte Baume le 28/11/2026, DECISIONS 73) :
       construire_niveau.py --incremental garde les maillages et textures dont la source n'a pas changé. Avec -Complet :
       dossiers Road, Bridges, Props, FarRing, Terrain, Junctions du projet Unreal vidés, empreintes effacées, tout le
       décor est réimporté ;
    4. scripts_editeur\construire_niveau.py dans l'éditeur (import, variantes, pose, instances), puis
       outils\images_rallye.py et scripts_editeur\importer_ui.py (logo et fond du rallye propre) ;
    5. scripts_pc\cuire_et_empaqueter.ps1 ;
    6. outils\relire_decor.py : doit finir par « RELECTURE CONFORME ».
  Durée : 55 à 75 minutes. À ne pas lancer deux fois en même temps, ni refaire le paquet pendant qu'elle tourne.

  Mode ajout (docs/20_plusieurs_speciales.md ; $script:IdAjout de pc\scripts\commun.ps1, ou -Ajout) : le niveau est
  construit et cuit au chemin de la même cellule dans la copie de Hafren South de la spéciale
  (/Game/AcrXs/Stages/<Id>/<Id>/_Generated_/<cellule>), et le conteneur s'appelle zz_gc_<id>_P.
  -NiveauSeul : ni paquet, ni factices, ni réimport, ni images ; seulement la pose du niveau avec les éléments déjà
  présents dans le projet Unreal (3 minutes), et la cuisson de ce seul niveau. Sert à la spéciale d'essai du mode ajout,
  dont le niveau reprend les éléments du décor du Grand Caunet (livrés par zz_gc_gc_P).

.EXAMPLE
  pwsh -ExecutionPolicy Bypass -File pc\etape2_unreal\scripts_pc\chaine_decor.ps1 -SansPaquet
#>
param([switch]$SansPaquet, [switch]$PrioriteBasse,
      # -Complet : vide les dossiers du décor et réimporte tout (comportement d'avant le 28/11/2026). Sans lui, la pose est
      # incrémentale (reprise de La Sainte Baume, DECISIONS 73) : construire_niveau.py --incremental garde les maillages
      # et textures dont la source n'a pas changé.
      [switch]$Complet,
      [string]$Projet = 'Z:\acrxs\unreal\acr', [string]$Moteur = 'C:\Program Files\Epic Games\UE_5.6\Engine\Binaries\Win64',
      [string]$Cellule = '1LS8FPM8JIMX697U3QIPKC01K', [string]$Ajout, [switch]$NiveauSeul)
$projetUnreal = $Projet
. "$PSScriptRoot\..\..\scripts\commun.ps1"      # (son $script:Projet est le dépôt : on garde ici celui d'Unreal)
$Projet = $projetUnreal
$ErrorActionPreference = 'Continue'
if ($PSBoundParameters.ContainsKey('Ajout')) { $script:IdAjout = $Ajout }
$script:CelluleDecor = $Cellule
$niveau = Get-NiveauDecor
$essai = if (-not (Test-NotreDameDOrgnon)) { $script:IdAjout.ToLower() } else { 'gc' }     # Grand Caunet : zz_gc_gc_P, en place comme sur sa copie
$dossierNiveau = ($niveau -replace '^/Game/', '') -replace '/_Generated_/.*$', ''      # Levels/WalesS4HafrenSouth ou AcrXs/Stages/<Id>/<Id>
$inclure = if ($NiveauSeul) { @($dossierNiveau) } else { @('Environments/NotreDameDOrgnon', $dossierNiveau) }
"niveau du décor : $niveau ; conteneur $(Get-NomDecor)"
if ($PrioriteBasse) { (Get-Process -Id $PID).PriorityClass = 'BelowNormal' }
$env:PYTHONIOENCODING = 'utf-8'
$kit = Split-Path $PSScriptRoot -Parent
$racine = Split-Path (Split-Path $kit -Parent) -Parent
Set-Location $racine
$rep = $racine -replace '\\', '/'
$t0 = Get-Date
function Court([string]$l, [int]$n = 240) { $l.Substring(0, [Math]::Min($n, $l.Length)) }

if (-not $SansPaquet -and -not $NiveauSeul) {
    python scripts\16_paquet_unreal.py 2>&1 | Select-String -Pattern 'Traceback|Error|File "|rocaille|bord de route|fourré|bords ouverts|arbres :|parois rocheuses|"erreurs"|"instances":' |
        ForEach-Object { Court $_.Line }
    if ($LASTEXITCODE -ne 0) { "PAQUET EN ÉCHEC"; "FIN DE LA CHAÎNE"; exit 1 }
}
if (-not $NiveauSeul) {
    python pc\etape2_unreal\outils\liste_factices.py 2>&1 | Select-Object -Last 1
    if ($LASTEXITCODE -ne 0) { "LISTE DES FACTICES EN ÉCHEC"; "FIN DE LA CHAÎNE"; exit 1 }
    & "$Moteur\UnrealEditor-Cmd.exe" "$Projet\acr.uproject" -run=pythonscript "-script=$rep/pc/etape2_unreal/scripts_editeur/creer_factices.py" -unattended -nosplash -nop4 -nullrhi 2>&1 | Out-Null
    "creer_factices : code $LASTEXITCODE"
    if ($Complet) {
        foreach ($d in 'Road', 'Bridges', 'Props', 'FarRing', 'Terrain', 'Junctions') {
            $p = "$Projet\Content\Environments\NotreDameDOrgnon\$d"
            if (Test-Path $p) { [IO.Directory]::Delete($p, $true) }
        }
        $emp = "$Projet\Saved\NotreDameDOrgnon\empreintes_imports.json"
        if (Test-Path $emp) { [IO.File]::Delete($emp) }
    }
}
$incremental = if ($Complet -or $NiveauSeul) { '' } else { ' --incremental' }
"pose : $(if ($incremental) { 'incrémentale (maillages et textures inchangés gardés)' } else { 'complète' })"
$rapport = "$Projet\Saved\NotreDameDOrgnon\construire_niveau_complet.json"
foreach ($f in ("$Projet\Content\" + ($niveau -replace '^/Game/', '') + '.umap'), $rapport) { if (Test-Path $f) { [IO.File]::Delete($f) } }
& "$Moteur\UnrealEditor.exe" "$Projet\acr.uproject" "-ExecutePythonScript=$rep/pc/etape2_unreal/scripts_editeur/construire_niveau.py --manifeste $rep/paquet_unreal/manifeste.json --etendue complet --parent jeu --placement $rep/pc/etape2_unreal/releves/placement_etape1.json --niveau $niveau --sans-eclairage --quitter$incremental" -unattended -nosplash -nop4 2>&1 | Out-Null
"éditeur : code $LASTEXITCODE"
if (-not (Test-Path $rapport)) { "PAS DE RAPPORT DE CONSTRUCTION"; "FIN DE LA CHAÎNE"; exit 1 }
$r = Get-Content $rapport -Raw -Encoding utf8 | ConvertFrom-Json
"construction : $($r.maillages) maillages, $($r.variantes) variantes, $($r.acteurs) acteurs, $($r.instances) instances ; bornes différentes : $(@($r.verdicts_bornes.differents).Count) ; alertes : $(@($r.alertes).Count)"
if ($incremental) { "incrémental : $([int]$r.maillages_gardes) maillages et $([int]$r.textures_gardees) textures gardés, $([int]$r.elements_purges) éléments périmés supprimés ; durée de l'éditeur : $($r.debut) -> $($r.fin)" }
@($r.alertes) | Select-Object -First 12 | ForEach-Object { "  alerte : " + (Court "$_") }
# images du rallye propre (docs/19_rallye_propre.md) : logo et fond du lieu, importés dans Environments/NotreDameDOrgnon/UI
if (-not $NiveauSeul) {
    python pc\etape2_unreal\outils\images_rallye.py 2>&1 | Select-Object -Last 2
    & "$Moteur\UnrealEditor-Cmd.exe" "$Projet\acr.uproject" -run=pythonscript "-script=$rep/pc/etape2_unreal/scripts_editeur/importer_ui.py" -unattended -nosplash -nop4 -nullrhi 2>&1 | Out-Null
    "importer_ui : code $LASTEXITCODE"
}
pwsh -Command "& '$kit\scripts_pc\cuire_et_empaqueter.ps1' -Essai $essai -Versionne -Inclure $(($inclure | ForEach-Object { "'$_'" }) -join ',') -Cartes '$niveau'" 2>&1 | Select-Object -Last 4
$relire = @('--nom', (Get-NomDecor), '--niveau', $niveau)
# mode ajout : vue du jeu avec la route physique de la spéciale ; niveau seul : avec le décor du Grand Caunet installé
if ($script:IdAjout) { $relire += @('--vue-du-jeu', (Join-Path $script:TravailParDefaut "construction\ajout_$($script:IdAjout.ToLower())\controle\full")) }
if ($NiveauSeul) { $relire += @('--autres', (Join-Path (Get-Paks $script:JeuParDefaut) '~mods\zz_gc_gc_P')) }
python pc\etape2_unreal\outils\relire_decor.py @relire 2>&1 | Select-String -Pattern '"erreurs"|RELECTURE' -Context 0, 6 |
    ForEach-Object { $_.Line; $_.Context.PostContext } | Select-Object -Last 16 | ForEach-Object { Court "$_" 300 }
"durée totale : $([int]((Get-Date) - $t0).TotalMinutes) min"
"FIN DE LA CHAÎNE"
