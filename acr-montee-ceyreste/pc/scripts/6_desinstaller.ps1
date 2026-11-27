﻿#Requires -Version 7.2
<#
.SYNOPSIS
  Désinstalle la montée (mode ajout) : retire de Paks\~mods sa route (zz_acrxs_ceyreste_P), son décor (zz_cey_cey_P) et
  sa table autonome (zz_acrxs_ceyreste_table_9_P), puis remet les fichiers que la dernière installation avait remplacés
  ou retirés (sauvegarde notée dans INSTALLATION.json), par exemple la table commune du Grand Caunet d'avant l'inscription
  de la montée. Si la montée était inscrite au rallye commun, sa spécification est retirée de speciales_ajoutees, pour
  que la prochaine table commune ne la cite plus. Ne touche à rien d'autre (ni au Grand Caunet, ni à BioBio, ni aux
  archives d'origine). Le dossier ~mods est supprimé s'il a été créé par l'installation et qu'il est vide.
  ÉCRIT LE 27/11/2026 SANS WINDOWS NI LE JEU : JAMAIS EXÉCUTÉ.

.EXAMPLE
  pwsh -NoProfile -ExecutionPolicy Bypass -File pc\scripts\6_desinstaller.ps1
#>
param([string]$Jeu, [string]$Travail, [string]$AtelierGrandCaunet, [switch]$SansRestauration, [switch]$Oui)
. "$PSScriptRoot\commun.ps1"
$ErrorActionPreference = 'Stop'
if (-not $Jeu) { $Jeu = $script:JeuParDefaut }
if (-not $Travail) { $Travail = $script:TravailParDefaut }
Start-Journal $Travail '6_desinstaller'
Assert-Jeu $Jeu                                   # chemin faux : ne rien conclure, ne rien effacer
if (Test-JeuLance) { Echec "fermer le jeu d'abord" }
$mods = Join-Path (Get-Paks $Jeu) '~mods'
$etat = Join-Path $script:Projet 'INSTALLATION.json'
$inst = if (Test-Path $etat) { Get-Content $etat -Raw | ConvertFrom-Json } else { $null }
$a = @(foreach ($n in $script:ConteneursCeyreste) { Get-ChildItem $mods "$n.*" -File -ErrorAction SilentlyContinue })
# table commune : ne la retirer que si elle vient de notre installation (sinon c'est celle du Grand Caunet, à garder)
$communeDeNous = $inst -and $inst.statut -eq 'installé' -and $inst.table -eq 'Commune'
if ($communeDeNous) { $a += @(Get-ChildItem $mods "$($script:NomTableCommune).*" -File -ErrorAction SilentlyContinue) }
$restaurer = @()
if (-not $SansRestauration -and $inst -and $inst.sauvegarde -and (Test-Path $inst.sauvegarde)) {
    # seulement ce qui n'est pas à nous (une version précédente de la montée se remet avec 5_installer.ps1 -Version)
    $restaurer = @(Get-ChildItem $inst.sauvegarde -File | Where-Object { $_.BaseName -notin $script:ConteneursCeyreste })
}
if (-not $a -and -not $restaurer) { Ok "rien à désinstaller dans $mods" }
else {
    $a | ForEach-Object { Write-Host "  retirer   $($_.Name)" }
    $restaurer | ForEach-Object { Write-Host "  remettre  $($_.Name)  (sauvegarde de l'installation du $($inst.date))" }
    if (-not (Confirmer "Faire ces changements dans $mods ?" -Oui:$Oui)) { Echec "abandon à la demande" }
    $a | Remove-Item -Force
    foreach ($f in $restaurer) { Copy-Item $f.FullName (Join-Path $mods $f.Name) -Force }
    Ok "$($a.Count) fichier(s) retiré(s), $($restaurer.Count) remis"
}
if ($communeDeNous) {
    if (-not $AtelierGrandCaunet) { $AtelierGrandCaunet = 'Z:\acrxs' }
    $inscrite = Join-Path (Get-DossierAjouts $AtelierGrandCaunet) "$($script:IdAjout.ToLower()).json"
    if (Test-Path $inscrite) { Remove-Item $inscrite; Ok "inscription au rallye commun retirée ($inscrite)" }
    else { Attention "inscription $inscrite introuvable (autre atelier du Grand Caunet ? -AtelierGrandCaunet)" }
}
if ((Test-Path $mods) -and -not (Get-ChildItem $mods -Force)) {
    $cree = $false
    $ancien = Join-Path $Travail 'installation.json'                 # ancien montage (5_installer d'avant le 27/11/2026)
    if ((Test-Path $ancien) -and (Get-Content $ancien -Raw | ConvertFrom-Json).dossier_mods_cree) { $cree = $true }
    if ($cree) { Remove-Item $mods; Ok "dossier ~mods (créé par l'installation, vide) supprimé" }
}
if ($inst) { $inst | Add-Member -Force statut 'désinstallé'; $inst | Add-Member -Force desinstalle_le (Get-Date).ToString('s'); $inst | ConvertTo-Json -Depth 5 | Set-Content $etat -Encoding utf8 }
Ok "montée retirée du jeu ; les versions construites restent dans $(Join-Path $Travail 'versions')"
Stop-Journal
