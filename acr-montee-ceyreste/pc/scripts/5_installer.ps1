﻿#Requires -Version 7.2
<#
.SYNOPSIS
  Installe la montée (mode ajout) : route physique, décor cuit et table du menu, ensemble, dans <jeu>\acr\Content\Paks\~mods.
  Range d'abord la construction dans une version (<atelier>\versions\ceyreste_v<n>) ; les versions précédentes restent
  et se réinstallent avec -Version. Écrit <projet>\INSTALLATION.json et finit par « INSTALLÉ » ou « NON INSTALLÉ : … ».
  ÉCRIT LE 27/11/2026 SANS WINDOWS NI LE JEU (sur le modèle d'installer_auto.ps1 du skill speciale-rallye, utilisé pour
  La Sainte Baume) : JAMAIS EXÉCUTÉ.

.DESCRIPTION
  1. Refuse une construction non conforme : contrôles de la route (fichiers verify-*.txt de 4_construire.ps1 sans ligne
     FAIL, verify-ajout.txt « ALL PASS »), relecture du décor (pc\etape2_unreal\releves\relecture_decor.json sans erreur),
     table autonome relue (journal de 6_table_asphalte.ps1 « TABLE AUTONOME CONFORME »), et, avec -Depuis, des fichiers
     plus récents que le début de la construction.
  2. Choisit la table du menu (-Table) :
       Auto (défaut)  : Commune si la table du Grand Caunet (zz_acrxs_grandcaunet_table_9_P) est dans ~mods, sinon Autonome ;
       Autonome       : zz_acrxs_ceyreste_table_9_P (tables du jeu + la montée au lieu Alsace) ; retire de ~mods, après
                        copie dans la version, toute autre table de menu des spéciales de ce dépôt (elle masquerait la nôtre) ;
       Commune        : la montée s'AJOUTE au rallye « Sainte Baume Rallye » à côté du Grand Caunet et de La Sainte Baume.
                        La spécification ceyreste.json est déposée dans <atelier du Grand Caunet>\construction\
                        speciales_ajoutees, puis 6_table_asphalte.ps1 DU GRAND CAUNET (-GrandCaunet) refait la table commune ;
                        si elle échoue, l'inscription est retirée et rien n'est installé. Les conteneurs du Grand Caunet
                        et des autres spéciales ne sont pas touchés.
  3. Attend que le jeu soit fermé (-AttenteMax minutes, vérifié toutes les 2 minutes), garde une copie de ce qui sera
     remplacé dans ~mods (<version>\remplace\), puis copie les trois lots.
  Plus besoin de bascule avec le Grand Caunet : la montée a sa propre copie du niveau, sa cellule de décor et ses
  conteneurs ; seule la table du menu est partagée, et ce script la choisit.

.PARAMETER Version     réinstalle une version déjà rangée (<atelier>\versions\<Version>) au lieu de la dernière construction
.PARAMETER SansDecor   route et table seules (essai 1 de la route physique, avant le décor)
.PARAMETER GrandCaunet dossier du projet acr-grand-caunet (table commune) ; sinon variable ACR_GRAND_CAUNET
.PARAMETER AtelierGrandCaunet  atelier du Grand Caunet (défaut : celui que donne son commun.ps1, Z:\acrxs chez le directeur)

.EXAMPLE
  pwsh -NoProfile -ExecutionPolicy Bypass -File pc\scripts\5_installer.ps1 -Oui
#>
param([string]$Jeu, [string]$Travail, [string]$Version, [ValidateSet('Auto', 'Autonome', 'Commune')][string]$Table = 'Auto',
      [switch]$SansDecor, [datetime]$Depuis, [int]$AttenteMax = 0, [string]$GrandCaunet = $env:ACR_GRAND_CAUNET,
      [string]$AtelierGrandCaunet, [switch]$Oui)
. "$PSScriptRoot\commun.ps1"
$ErrorActionPreference = 'Stop'
if (-not $Jeu) { $Jeu = $script:JeuParDefaut }
if (-not $Travail) { $Travail = $script:TravailParDefaut }
Start-Journal $Travail '5_installer'
Assert-Jeu $Jeu
if (-not $script:IdAjout) { Echec "ancien montage (pc.id_ajout vide) : utiliser bascule_vers_ceyreste.ps1" }
$etat = Join-Path $script:Projet 'INSTALLATION.json'
function Fin([string]$statut, [string]$raison, [hashtable]$plus = @{}) {
    $o = [ordered]@{ version = $Version; statut = $statut; raison = $raison; table = $Table; date = (Get-Date).ToString('s'); build_jeu = $script:BuildJeu }
    foreach ($k in $plus.Keys) { $o[$k] = $plus[$k] }
    $o | ConvertTo-Json -Depth 5 | Set-Content $etat -Encoding utf8
    if ($statut -eq 'installé') { Write-Host "INSTALLÉ : $Version" -ForegroundColor Green; Stop-Journal; exit 0 }
    Write-Host "NON INSTALLÉ : $raison" -ForegroundColor Red; Stop-Journal; exit 1
}
$paks = Get-Paks $Jeu
$mods = Join-Path $paks '~mods'
$id = $script:IdAjout.ToLower()
$route, $decor, $tableA = (Get-NomRoute), (Get-NomDecor), $script:NomTable
$distRoute = Join-Path (Get-DossierRoute $Travail) 'dist'
$distDecor = Join-Path $Travail 'unreal\dist'
$versions = Join-Path $Travail 'versions'
$buildPc = Get-BuildJeu $Jeu
if ($buildPc -and $buildPc -ne $script:BuildJeu) { Fin 'refusé' "jeu en version $buildPc, construction pour $($script:BuildJeu) (docs/guide_pc.md § 7)" }

# 1. lots à installer
if ($Version) {
    $cible = Join-Path $versions $Version
    if (-not (Test-Path $cible)) { Fin 'refusé' "version $Version absente de $versions" }
    $info = Get-Content (Join-Path $cible 'version.json') -Raw | ConvertFrom-Json
    if ($Table -eq 'Auto') { $Table = $info.table }
    Ok "réinstallation de la version $Version (table $Table, construite le $($info.date))"
} else {
    Etape "Contrôle de la construction"
    $ctl = Join-Path (Get-DossierRoute $Travail) 'controle'
    $verifs = @(Get-ChildItem $ctl -Filter 'verify-*.txt' -File -ErrorAction SilentlyContinue)
    if ($verifs.Count -lt 2) { Fin 'refusé' "contrôles de la route absents de $ctl : relancer 4_construire.ps1" }
    $f = @(Select-String -Path $verifs.FullName -Pattern '^FAIL' | Select-Object -First 3)
    if ($f) { Fin 'refusé' "route physique : $($f.Count) ligne(s) FAIL, p. ex. $($f[0].Line)" }
    $va = Join-Path (Get-DossierRoute $Travail) 'controle_ajout\verify-ajout.txt'
    if (-not (Test-Path $va) -or -not (Select-String -Path $va -Pattern '^ALL PASS' -Quiet)) { Fin 'refusé' "copie de Hafren South : pas de « ALL PASS » dans $va" }
    Ok "route physique : $($verifs.Count) contrôles sans FAIL ; copie ALL PASS"
    if (-not $SansDecor) {
        $rel = Join-Path $script:Projet 'pc\etape2_unreal\releves\relecture_decor.json'
        if (-not (Test-Path $rel)) { Fin 'refusé' "relecture du décor absente ($rel) : lancer chaine_decor.ps1" }
        $err = @((Get-Content $rel -Raw | ConvertFrom-Json).erreurs)
        if ($err.Count) { Fin 'refusé' "relecture du décor : $($err.Count) erreur(s), p. ex. $($err[0])" }
        Ok "décor : relecture sans erreur"
    }
    $lots = @{ route = @(Get-ChildItem $distRoute "$route.*" -File -ErrorAction SilentlyContinue)
               table = @(Get-ChildItem $distRoute "$tableA.*" -File -ErrorAction SilentlyContinue) }
    if (-not $SansDecor) { $lots.decor = @(Get-ChildItem $distDecor "$decor.*" -File -ErrorAction SilentlyContinue) }
    foreach ($k in $lots.Keys) {
        if ($lots[$k].Count -ne 3) { Fin 'refusé' "$k : $($lots[$k].Count) fichier(s) au lieu de 3" }
        if ($Depuis -and @($lots[$k] | Where-Object { $_.LastWriteTime -lt $Depuis })) { Fin 'refusé' "$k antérieur au début de la construction ($Depuis)" }
    }
    $spec = Join-Path $distRoute "$id.json"
    if (-not (Test-Path $spec)) { Fin 'refusé' "spécification du menu absente ($spec)" }
    New-Item -ItemType Directory -Force $versions | Out-Null
    $n = 1; while (Test-Path (Join-Path $versions "${id}_v$n")) { $n++ }
    $Version = "${id}_v$n"
    $cible = Join-Path $versions $Version
    New-Item -ItemType Directory $cible | Out-Null
    foreach ($k in $lots.Keys) { foreach ($x in $lots[$k]) { Copy-Item $x.FullName $cible } }
    Copy-Item $spec $cible
    @{ version = $Version; table = $Table; date = (Get-Date).ToString('s'); installee = $false } | ConvertTo-Json | Set-Content (Join-Path $cible 'version.json') -Encoding utf8
    Ok "construction rangée dans $cible"
}

# 2. table du menu
$tableCommune = $script:NomTableCommune
$communeEnPlace = @(Get-ChildItem $mods "$tableCommune.*" -File -ErrorAction SilentlyContinue).Count -gt 0
if ($Table -eq 'Auto') { $Table = if ($communeEnPlace) { 'Commune' } else { 'Autonome' } }
Etape "Table du menu : $Table"
if ($Table -eq 'Commune') {
    if (-not $GrandCaunet -or -not (Test-Path (Join-Path $GrandCaunet 'pc\scripts\6_table_asphalte.ps1'))) {
        Fin 'refusé' "table commune : donner -GrandCaunet <dossier acr-grand-caunet> (ou ACR_GRAND_CAUNET), ou -Table Autonome"
    }
    if (-not $AtelierGrandCaunet) {
        # atelier du Grand Caunet tel que le dit son commun.ps1, lu sans l'exécuter
        $cgc = Get-Content (Join-Path $GrandCaunet 'pc\scripts\commun.ps1') -Raw -Encoding utf8
        $AtelierGrandCaunet = if ($cgc -match "(?m)^\`$script:TravailParDefaut = '([^']+)'") { $Matches[1] } else { Fin 'refusé' "atelier du Grand Caunet introuvable : -AtelierGrandCaunet" }
    }
    $ajouts = Get-DossierAjouts $AtelierGrandCaunet
    New-Item -ItemType Directory -Force $ajouts | Out-Null
    $inscrite = Join-Path $ajouts "$id.json"
    $avant = if (Test-Path $inscrite) { Get-Content $inscrite -Raw } else { $null }
    Copy-Item (Join-Path $cible "$id.json") $inscrite -Force
    $j6 = Join-Path $cible 'table_commune.log'
    pwsh -NoProfile -ExecutionPolicy Bypass -File (Join-Path $GrandCaunet 'pc\scripts\6_table_asphalte.ps1') -Jeu $Jeu -Travail $AtelierGrandCaunet *> $j6
    $code6 = $LASTEXITCODE
    if ($code6 -ne 0 -or -not (Select-String -Path $j6 -Pattern "spéciale ajoutée .*\($($script:IdAjout)\)" -Quiet) -or (Select-String -Path $j6 -Pattern 'ÉCHEC' -Quiet)) {
        if ($null -ne $avant) { Set-Content $inscrite $avant -NoNewline } else { Remove-Item $inscrite }
        Fin 'refusé' "table commune non conforme (code $code6) : voir $j6 ; inscription retirée"
    }
    $lotTable = @(Get-ChildItem (Join-Path $AtelierGrandCaunet 'construction\dist') "$tableCommune.*" -File)
    if ($lotTable.Count -ne 3) { Fin 'refusé' "table commune : $($lotTable.Count) fichier(s) au lieu de 3" }
    $dossierTable = Join-Path $cible 'table_commune'
    New-Item -ItemType Directory -Force $dossierTable | Out-Null
    foreach ($x in $lotTable) { Copy-Item $x.FullName $dossierTable -Force }
    $installer = @(Get-ChildItem $cible "$route.*" -File) + @(Get-ChildItem $cible "$decor.*" -File) + @(Get-ChildItem $dossierTable -File)
    $retirer = @($tableA)
    Ok "table commune refaite avec $($script:IdAjout) ; spécification inscrite dans $ajouts"
} else {
    $installer = @(Get-ChildItem $cible "$route.*" -File) + @(Get-ChildItem $cible "$decor.*" -File) + @(Get-ChildItem $cible "$tableA.*" -File)
    # autres tables de menu connues (elles masqueraient la nôtre) : mises de côté avec la version, puis retirées
    $retirer = @($tableCommune)
}
$attendu = if ($SansDecor -or -not @(Get-ChildItem $cible "$decor.*" -File)) { 6 } else { 9 }
if ($installer.Count -ne $attendu) { Fin 'refusé' "$($installer.Count) fichiers à installer au lieu de $attendu" }
Ok "à installer : $(($installer | ForEach-Object Name | Sort-Object) -join ', ')"

# 3. jeu fermé, puis installation
$t0 = Get-Date
while (Test-JeuLance) {
    if (((Get-Date) - $t0).TotalMinutes -ge $AttenteMax) { Fin 'en attente' "le jeu est ouvert ; version prête : $Version (relancer avec -Version $Version, jeu fermé)" }
    Write-Host "jeu ouvert : nouvel essai dans 2 minutes"; Start-Sleep -Seconds 120
}
if (-not (Confirmer "Installer $Version dans $mods (et retirer $($retirer -join ', ') s'il y est) ?" -Oui:$Oui)) { Fin 'abandon' 'abandon à la demande' }
$sauve = Join-Path $cible ("remplace_{0}" -f (Get-Date -Format 'yyyyMMdd_HHmmss'))
New-Item -ItemType Directory -Force $mods, $sauve | Out-Null
$remplaces = @()
foreach ($x in @($installer | ForEach-Object Name) + @(foreach ($r in $retirer) { Get-ChildItem $mods "$r.*" -File -ErrorAction SilentlyContinue | ForEach-Object Name })) {
    $d = Join-Path $mods $x
    if (Test-Path $d) { Copy-Item $d $sauve; $remplaces += $x }
}
foreach ($r in $retirer) { Get-ChildItem $mods "$r.*" -File -ErrorAction SilentlyContinue | Remove-Item -Force }
foreach ($x in $installer) { Copy-Item $x.FullName (Join-Path $mods $x.Name) -Force }
@{ version = $Version; table = $Table; date = (Get-Date).ToString('s'); installee = $true; fichiers = @($installer | ForEach-Object Name) } |
    ConvertTo-Json | Set-Content (Join-Path $cible 'version.json') -Encoding utf8
Ok "installé ; fichiers remplacés ou retirés gardés dans $sauve ($($remplaces.Count))"
$ouMenu = if ($Table -eq 'Commune') { 'rallye « Sainte Baume Rallye »' } else { "lieu « $($script:TableAutonome.lieu) » (France)" }
Write-Host "Jeu (Steam hors ligne) : Essai libre > $ouMenu > « $($script:NomMenu) »."
Write-Host "Retour arrière : 6_desinstaller.ps1 (retire la montée et remet ce qui a été remplacé), ou 5_installer.ps1 -Version <ancienne>."
Fin 'installé' '' @{ fichiers = @($installer | ForEach-Object Name); remplaces = $remplaces; sauvegarde = $sauve; menu = $ouMenu }
