#Requires -Version 7.2
<#
.SYNOPSIS
  Chaîne complète du décor de la montée : paquet -> factices -> import et pose dans Unreal -> cuisson -> relecture.
  N'écrit RIEN dans le jeu : le conteneur cuit reste dans <atelier>\unreal\dist (zz_cey_cey_P.*), à installer ensuite
  avec la route physique et la table (pc\scripts\5_installer.ps1, jeu fermé).
  Reprise le 27/11/2026 de la chaîne de La Sainte Baume (cycles 7 et 8, DECISIONS 67 à 74) : JAMAIS EXÉCUTÉE POUR LA MONTÉE.

  Étapes :
    1. scripts\16_paquet_unreal.py (sauf -SansPaquet : le paquet vient d'être fabriqué par tout_lancer.py) ;
    2. outils\liste_factices.py puis scripts_editeur\creer_factices.py (matériaux et maillages du jeu, en factices, avec
       les vraies bornes des arbres du jeu et le maître M_SpeedTree : releves\vegetation_du_jeu.json) ;
    3. -Complet seulement : dossiers Road, Bridges, Props, FarRing, Terrain, Junctions vidés et empreintes effacées ;
       sinon la pose est INCRÉMENTALE (construire_niveau.py --incremental) : un maillage ou une texture dont la source et
       les réglages d'import n'ont pas changé est gardé tel quel (13 min au lieu de 3 h 39 sur La Sainte Baume) ;
    4. scripts_editeur\construire_niveau.py dans l'éditeur (import, variantes, pose, instances en cases de 500 m à
       4 km, feuillages « _Proche » sans fondu près de la caméra, niveaux de détail des parois et falaises, pas de champ
       de distance sur nos maillages : le jeu les désactive) ;
    5. scripts_pc\cuire_et_empaqueter.ps1 ;
    6. outils\relire_decor.py : doit finir par « RELECTURE CONFORME » (ou « RELECTURE CONFORME HORS NIVEAU » au-delà
       d'environ 1,1 million d'instances, quand acr-ref ne sait plus écrire le niveau en JSON : la montée en a 243 000).
  Durée de la première fois : 60 à 90 minutes (import complet) ; ensuite 10 à 20 minutes si seules des instances changent.

  Mode ajout ($script:IdAjout de pc\scripts\commun.ps1, pc.id_ajout d'epreuve.json) : le niveau est construit et cuit au
  chemin de la cellule 1LS8… dans la copie de Hafren South de la montée (/Game/AcrXs/Stages/Ceyreste/Ceyreste/_Generated_/
  1LS8…). On ne renomme jamais un niveau cuit après coup (échec du 11/11/2026 au Grand Caunet).

.PARAMETER Projet  projet Unreal « acr » de la montée (défaut : <atelier>\unreal\acr). Ce peut être celui d'un autre
                   projet (Grand Caunet) : tout le décor est sous Environments/MonteeCeyreste et sous la copie
                   AcrXs/Stages/Ceyreste, jamais aux chemins d'un autre projet (même raisonnement que La Sainte Baume).
.PARAMETER Moteur  dossier des exécutables d'Unreal 5.6.1 (…\UE_5.6\Engine\Binaries\Win64)

.EXAMPLE
  pwsh -ExecutionPolicy Bypass -File pc\etape2_unreal\scripts_pc\chaine_decor.ps1 -SansPaquet
#>
param([switch]$SansPaquet, [switch]$PrioriteBasse, [switch]$Complet,
      [string]$Projet, [string]$Moteur = 'C:\Program Files\Epic Games\UE_5.6\Engine\Binaries\Win64',
      [string]$Travail, [string]$Cellule = '1LS8FPM8JIMX697U3QIPKC01K', [string]$Ajout)
$projetUnreal = $Projet
. "$PSScriptRoot\..\..\scripts\commun.ps1"      # (son $script:Projet est le dépôt : on garde ici celui d'Unreal)
$Projet = $projetUnreal
$ErrorActionPreference = 'Continue'
if (-not $Travail) { $Travail = $script:TravailParDefaut }
if (-not $Projet) { $Projet = Join-Path $Travail 'unreal\acr' }
if ($PSBoundParameters.ContainsKey('Ajout')) { $script:IdAjout = $Ajout }
$script:CelluleDecor = $Cellule
$niveau = Get-NiveauDecor
$dossierNiveau = ($niveau -replace '^/Game/', '') -replace '/_Generated_/.*$', ''      # AcrXs/Stages/Ceyreste/Ceyreste (ou Levels/WalesS4HafrenSouth)
$UE = Split-Path (Split-Path (Split-Path $Moteur))                                     # …\UE_5.6
$distDecor = Join-Path $Travail 'unreal\dist'
$retoc = Join-Path $Travail 'bin\retoc\bin\retoc.exe'
if ($PrioriteBasse) { (Get-Process -Id $PID).PriorityClass = 'BelowNormal' }
$env:PYTHONIOENCODING = 'utf-8'
$env:ACR_ATELIER = $Travail
$env:ACR_BUILD = $script:BuildJeu
$kit = Split-Path $PSScriptRoot -Parent
$racine = Split-Path (Split-Path $kit -Parent) -Parent
Set-Location $racine
$rep = $racine -replace '\\', '/'
$t0 = Get-Date
$ep = Get-Content (Join-Path $racine 'epreuve.json') -Raw -Encoding utf8 | ConvertFrom-Json
$nomNiveau = $ep.nom_niveau; $essai = $ep.pc.nom_decor
$paquet = "$rep/paquet_unreal"; $placement = "$rep/pc/etape2_unreal/releves/placement_etape1.json"
if (-not (Test-Path $placement)) { "RELEVÉ DE PLACEMENT ABSENT ($placement) : construire la route physique puis relever_placement.py"; "FIN DE LA CHAÎNE"; exit 1 }
"épreuve : $($ep.nom) ; projet Unreal : $Projet ; niveau du décor : $niveau ; conteneur $(Get-NomDecor)"
function Court([string]$l, [int]$n = 240) { $l.Substring(0, [Math]::Min($n, $l.Length)) }
# Disque C: : le cache partagé d'Unreal (%LOCALAPPDATA%\UnrealEngine\Common\Zen) grossit à chaque cuisson ; sous 30 Go
# libres, l'éditeur s'est arrêté par manque de mémoire sur La Sainte Baume (DECISIONS 28-30). Ce script n'y touche pas.
$libreC = [math]::Round((Get-PSDrive C -ErrorAction SilentlyContinue).Free / 1GB, 1)
if ($libreC -and $libreC -lt 30) { "ATTENTION : $libreC Go libres sur C: (30 au moins conseillés ; le cache Zen d'Unreal se vide sans risque, Unreal le refait)" }

if (-not $SansPaquet) {
    python scripts\16_paquet_unreal.py 2>&1 | Select-String -Pattern 'Traceback|Error|File "|rocaille|bord de route|fourré|bords ouverts|arbres :|parois rocheuses|"erreurs"|"instances":' |
        ForEach-Object { Court $_.Line }
    if ($LASTEXITCODE -ne 0) { "PAQUET EN ÉCHEC"; "FIN DE LA CHAÎNE"; exit 1 }
}
python pc\etape2_unreal\outils\liste_factices.py 2>&1 | Select-Object -Last 1
if ($LASTEXITCODE -ne 0) { "LISTE DES FACTICES EN ÉCHEC"; "FIN DE LA CHAÎNE"; exit 1 }
& "$Moteur\UnrealEditor-Cmd.exe" "$Projet\acr.uproject" -run=pythonscript "-script=$rep/pc/etape2_unreal/scripts_editeur/creer_factices.py" -unattended -nosplash -nop4 -nullrhi 2>&1 | Out-Null
"creer_factices : code $LASTEXITCODE"
if ($Complet) {
    foreach ($d in 'Road', 'Bridges', 'Props', 'FarRing', 'Terrain', 'Junctions') {
        $p = "$Projet\Content\Environments\$nomNiveau\$d"
        if (Test-Path $p) { [IO.Directory]::Delete($p, $true) }
    }
    $emp = "$Projet\Saved\$nomNiveau\empreintes_imports.json"
    if (Test-Path $emp) { [IO.File]::Delete($emp) }
}
$incremental = if ($Complet) { '' } else { ' --incremental' }
"pose : $(if ($incremental) { 'incrémentale (maillages et textures inchangés gardés)' } else { 'complète' })"
$rapport = "$Projet\Saved\$nomNiveau\construire_niveau_complet.json"
foreach ($f in ("$Projet\Content\" + ($niveau -replace '^/Game/', '') + '.umap'), $rapport) { if (Test-Path $f) { [IO.File]::Delete($f) } }
& "$Moteur\UnrealEditor.exe" "$Projet\acr.uproject" "-ExecutePythonScript=$rep/pc/etape2_unreal/scripts_editeur/construire_niveau.py --manifeste $paquet/manifeste.json --etendue complet --parent jeu --placement $placement --niveau $niveau --sans-eclairage --quitter$incremental" -unattended -nosplash -nop4 2>&1 | Out-Null
# le code de sortie de l'éditeur ne compte pas (-1073741819 après l'écriture du niveau, habituel) : son rapport fait foi
"éditeur : code $LASTEXITCODE"
if (-not (Test-Path $rapport)) { "PAS DE RAPPORT DE CONSTRUCTION"; "FIN DE LA CHAÎNE"; exit 1 }
$r = Get-Content $rapport -Raw -Encoding utf8 | ConvertFrom-Json
"construction : $($r.maillages) maillages, $($r.variantes) variantes, $($r.acteurs) acteurs, $($r.instances) instances ; bornes différentes : $(@($r.verdicts_bornes.differents).Count) ; alertes : $(@($r.alertes).Count)"
if ($incremental) { "incrémental : $([int]$r.maillages_gardes) maillages et $([int]$r.textures_gardees) textures gardés, $([int]$r.elements_purges) éléments périmés supprimés ; durée de l'éditeur : $($r.debut) -> $($r.fin)" }
@($r.alertes) | Select-Object -First 12 | ForEach-Object { "  alerte : " + (Court "$_") }
pwsh -NoProfile -Command "& '$kit\scripts_pc\cuire_et_empaqueter.ps1' -Essai $essai -Versionne -UE '$UE' -Projet '$Projet\acr.uproject' -Retoc '$retoc' -Sortie '$distDecor' -Inclure 'Environments/$nomNiveau','$dossierNiveau' -Cartes '$niveau'" 2>&1 | Select-Object -Last 4
$vue = Join-Path (Get-DossierRoute $Travail) 'controle\full'
python pc\etape2_unreal\outils\relire_decor.py --nom (Get-NomDecor) --niveau $niveau --paquet $paquet --conteneur $distDecor --vue-du-jeu $vue `
    --travail (Join-Path $Travail 'unreal\relecture') --acr-ref (Join-Path $Travail 'bin\acr-ref\acr-ref.exe') --usmap (Get-Usmap $Travail) 2>&1 |
    Select-String -Pattern '"erreurs"|RELECTURE' -Context 0, 6 |
    ForEach-Object { $_.Line; $_.Context.PostContext } | Select-Object -Last 16 | ForEach-Object { Court "$_" 300 }
"durée totale : $([int]((Get-Date) - $t0).TotalMinutes) min"
"FIN DE LA CHAÎNE"
