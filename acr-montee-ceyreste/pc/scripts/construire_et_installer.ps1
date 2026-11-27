#Requires -Version 7.2
<#
.SYNOPSIS
  LA commande du PC : construit la montée de bout en bout, l'installe si tout est conforme, puis prépare le paquet du
  testeur. Une seule ligne, jeu fermé, Steam hors ligne :

      pwsh -NoProfile -ExecutionPolicy Bypass -Command "& 'pc\scripts\construire_et_installer.ps1'"

  ÉCRIT LE 27/11/2026 SANS WINDOWS NI LE JEU : JAMAIS EXÉCUTÉ.

  1. 7_tout_refaire.ps1 : données 8 -> 16, route physique (mode ajout, micro-relief, table autonome), relevé du
     placement, chaîne du décor (incrémentale), relecture. Journal : <atelier>\journal\construire_<date>.log.
  2. Refus d'installer si le journal contient « FAIL », « ÉCHEC », « Traceback », « ROUTE PHYSIQUE NON CONSTRUITE »,
     « DONNÉES EN ÉCHEC », ou s'il ne contient ni « RELECTURE CONFORME » ni « TABLE AUTONOME CONFORME ».
  3. 5_installer.ps1 -Oui -Depuis <début> (-Table Auto : rallye commun du Grand Caunet s'il est installé, sinon table
     autonome au lieu Alsace), avec attente de la fermeture du jeu (-AttenteMax, 8 h par défaut).
  4. paquet_testeur.ps1 sur la version installée : <atelier>\testeur\<dossier>.zip (paks, installer / désinstaller,
     notice d'une page). Le paquet du testeur porte TOUJOURS la table autonome (tables du jeu seules), jamais la table
     commune du directeur.

.PARAMETER SansInstaller  construit et prépare le paquet du testeur, sans rien installer sur ce PC
.PARAMETER Relief         micro-relief de la chaussée (mm ; 3,3 ; 0 = lisse)
.PARAMETER GrandCaunet    dossier acr-grand-caunet, pour inscrire la montée dans la table commune (voir 5_installer.ps1)
#>
param([switch]$SansInstaller, [double]$Relief = 3.3, [switch]$Complet, [int]$AttenteMax = 480,
      [string]$GrandCaunet = $env:ACR_GRAND_CAUNET, [string]$Moteur = 'C:\Program Files\Epic Games\UE_5.6\Engine\Binaries\Win64')
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\commun.ps1"
$Travail = $script:TravailParDefaut
$t0 = Get-Date
$dj = Join-Path $Travail 'journal'
New-Item -ItemType Directory -Force $dj | Out-Null
$journal = Join-Path $dj ("construire_{0}.log" -f $t0.ToString('yyyyMMdd_HHmmss'))
$sortie = [IO.Path]::ChangeExtension($journal, '.sortie.log')
Write-Host "construction lancée à $($t0.ToString('HH:mm')) ; journaux : $journal, $sortie (80 à 240 minutes)"
$c = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot '7_tout_refaire.ps1'), '-Journal', $journal,
       '-Relief', $Relief.ToString([cultureinfo]::InvariantCulture), '-Moteur', $Moteur)
if ($Complet) { $c += '-Complet' }
pwsh @c *> $sortie
$lus = @($journal, $sortie, [IO.Path]::ChangeExtension($journal, '.etape1.log')) | Where-Object { Test-Path $_ }
$mauvais = @(Select-String -Path $lus -Pattern '^FAIL|ÉCHEC|Traceback|ROUTE PHYSIQUE NON CONSTRUITE|DONNÉES EN ÉCHEC|PAQUET EN ÉCHEC|PAS DE RAPPORT' | Select-Object -First 5)
$relu = Select-String -Path $lus -Pattern 'RELECTURE CONFORME' -Quiet
$table = Select-String -Path $lus -Pattern 'TABLE AUTONOME CONFORME' -Quiet
if ($mauvais -or -not $relu -or -not $table) {
    Write-Host "NON INSTALLÉ : construction non conforme" -ForegroundColor Red
    $mauvais | ForEach-Object { Write-Host "  $($_.Filename) : $($_.Line.Trim())" }
    if (-not $relu) { Write-Host "  pas de « RELECTURE CONFORME » (décor)" }
    if (-not $table) { Write-Host "  pas de « TABLE AUTONOME CONFORME » (menu)" }
    Write-Host "Transmettre $journal, $sortie et le .etape1.log."
    exit 1
}
Write-Host "construction conforme ($([int]((Get-Date) - $t0).TotalMinutes) min)"
if (-not $SansInstaller) {
    $i = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot '5_installer.ps1'), '-Oui', '-Depuis', $t0.ToString('s'), '-AttenteMax', $AttenteMax)
    if ($GrandCaunet) { $i += @('-GrandCaunet', $GrandCaunet) }
    pwsh @i
    if ($LASTEXITCODE -ne 0) { Write-Host "installation non faite : voir $(Join-Path $script:Projet 'INSTALLATION.json')" -ForegroundColor Red; exit 1 }
}
pwsh -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'paquet_testeur.ps1') -Depuis $t0.ToString('s')
if ($LASTEXITCODE -ne 0) { Write-Host "paquet du testeur non fait" -ForegroundColor Red; exit 1 }
Write-Host "TERMINÉ en $([int]((Get-Date) - $t0).TotalMinutes) min" -ForegroundColor Green
