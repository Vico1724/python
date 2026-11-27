<#
  Retire la Montée historique de Ceyreste de chez le testeur, et remet les fichiers que l'installation avait mis de côté.
  Lancé par DESINSTALLER.cmd. Windows PowerShell 5.1 suffit. ÉCRIT LE 27/11/2026, JAMAIS EXÉCUTÉ.
  Ne touche qu'aux 9 fichiers du paquet dans ~mods (et au dossier ~mods s'il a été créé par l'installation et qu'il est
  vide). Autre recours, toujours possible : Steam > Assetto Corsa Rally > Propriétés > Fichiers installés > Vérifier
  l'intégrité (ne retire pas ~mods : le vider à la main).
#>
param([switch]$Oui)
$ErrorActionPreference = 'Stop'
$ici = Split-Path -Parent $MyInvocation.MyCommand.Path
function Dire([string]$t, [string]$c = 'Gray') { Write-Host $t -ForegroundColor $c }
$f = Join-Path $ici 'installation.json'
if (-not (Test-Path $f)) { Dire "rien à désinstaller (pas d'installation.json dans ce dossier)" 'Yellow'; exit 0 }
$e = Get-Content $f -Raw -Encoding UTF8 | ConvertFrom-Json
if (Get-Process -Name 'acr', 'acr-Win64-Shipping' -ErrorAction SilentlyContinue) { Dire "NON FAIT : fermer le jeu d'abord" 'Red'; exit 1 }
$mods = $e.mods
if (-not (Test-Path (Join-Path (Split-Path $mods) 'global.utoc'))) { Dire "NON FAIT : $mods n'est pas un dossier du jeu" 'Red'; exit 1 }
$presents = @($e.fichiers | Where-Object { Test-Path (Join-Path $mods $_) })
Dire "à retirer de $mods : $($presents.Count) fichier(s)$(if ($e.sauvegarde) { " ; à remettre : $(@($e.remplaces).Count) depuis $($e.sauvegarde)" })"
if (-not $Oui) {
    $r = Read-Host "Continuer ? [o/n]"
    if ($r -notmatch '^(o|oui|y|yes)$') { Dire "abandon" 'Yellow'; exit 1 }
}
foreach ($n in $presents) { Remove-Item (Join-Path $mods $n) -Force }
if ($e.sauvegarde -and (Test-Path $e.sauvegarde)) { foreach ($n in @($e.remplaces)) { Copy-Item (Join-Path $e.sauvegarde $n) (Join-Path $mods $n) -Force } }
if ($e.dossier_mods_cree -and (Test-Path $mods) -and -not (Get-ChildItem $mods -Force)) { Remove-Item $mods }
Rename-Item $f ("installation_retiree_{0}.json" -f (Get-Date -Format 'yyyyMMdd_HHmmss'))
Dire "DÉSINSTALLÉ : le jeu est revenu à l'état d'avant l'installation." 'Green'
