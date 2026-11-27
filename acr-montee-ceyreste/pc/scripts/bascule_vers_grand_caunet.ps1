#Requires -Version 7.2
<#
.SYNOPSIS
  ANCIEN MONTAGE SEULEMENT (avant le mode ajout du 27/11/2026) : sans -AncienMontage, ce script ne fait rien.
  Bascule de la Montée de Ceyreste vers le Grand Caunet. NON TESTÉ (écrit sans Windows ni le jeu).
    1. retire de <jeu>\acr\Content\Paks\~mods les conteneurs de la montée (ils restent dans l'atelier de la montée) ;
    2. remet les conteneurs du Grand Caunet mis de côté par bascule_vers_ceyreste.ps1 (sauvegarde la plus récente de
       <atelier>\bascule\, ou celle donnée par -Sauvegarde), en vérifiant leurs empreintes SHA-256 ; la sauvegarde
       est gardée. N'écrit rien d'autre ; ne reconstruit rien du Grand Caunet.
.EXAMPLE
  pwsh -ExecutionPolicy Bypass -File pc\scripts\bascule_vers_grand_caunet.ps1 [-Sauvegarde <dossier>] [-Oui]
#>
param([string]$Jeu, [string]$Travail, [string]$Sauvegarde, [switch]$Oui, [switch]$AncienMontage)
. "$PSScriptRoot\commun.ps1"
# Depuis le 27/11/2026, la montée est en mode ajout (pc.id_ajout d'epreuve.json) : sa propre copie de Hafren South, sa
# cellule de décor et ses conteneurs ; elle s'installe À CÔTÉ du Grand Caunet (5_installer.ps1, table commune ou
# autonome) et cette bascule n'a plus d'objet. Elle reste pour l'ancien montage (montée à la place de la variante 1/2 de
# Hafren South) : -AncienMontage, ou pc.id_ajout vide.
if ($script:IdAjout -and -not $AncienMontage) {
    Write-Host "Bascule inutile en mode ajout ($($script:IdAjout)) : utiliser pc\scripts\5_installer.ps1 (installation) et 6_desinstaller.ps1 (retour arrière). -AncienMontage pour forcer."
    exit 0
}
$ErrorActionPreference = 'Stop'
if (-not $Jeu) { $Jeu = $script:JeuParDefaut }
if (-not $Travail) { $Travail = $script:TravailParDefaut }
Start-Journal $Travail 'bascule_vers_grand_caunet'
Assert-Jeu $Jeu
if (Test-JeuLance) { Echec "fermer le jeu d'abord" }
$mods = Join-Path (Get-Paks $Jeu) '~mods'
if (-not $Sauvegarde) {
    $Sauvegarde = Get-ChildItem (Join-Path $Travail 'bascule') -Directory -Filter 'grand_caunet_*' -ErrorAction SilentlyContinue |
        Sort-Object Name | Select-Object -Last 1 -ExpandProperty FullName
}
$b = if ($Sauvegarde) { Join-Path $Sauvegarde 'bascule.json' }
if (-not $b -or -not (Test-Path $b)) { Attention "aucune sauvegarde du Grand Caunet : seule la montée sera retirée" }

$cey = @(foreach ($n in $script:ConteneursCeyreste) { Get-ChildItem $mods "$n.*" -ErrorAction SilentlyContinue })
$cey | ForEach-Object { Write-Host "  à retirer : $($_.FullName)" }
if (-not (Confirmer "Retirer la montée et remettre le Grand Caunet ?" -Oui:$Oui)) { Echec "abandon à la demande" }
$cey | Remove-Item -Force
Ok "montée retirée de ~mods"
if ($b -and (Test-Path $b)) {
    $j = Get-Content $b -Raw | ConvertFrom-Json
    foreach ($f in $j.fichiers) {
        $src = Join-Path $Sauvegarde $f.nom
        if ((Get-FileHash -LiteralPath $src -Algorithm SHA256).Hash -ne $f.sha256) { Echec "sauvegarde altérée : $src" }
        $d = Join-Path $mods $f.nom
        Copy-Item -LiteralPath $src $d -Force
        if ((Get-FileHash -LiteralPath $d -Algorithm SHA256).Hash -ne $f.sha256) { Echec "copie altérée : $d" }
    }
    Ok "Grand Caunet remis à l'identique ($($j.fichiers.Count) fichiers) ; sauvegarde gardée : $Sauvegarde"
}
Stop-Journal
