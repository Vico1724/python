#Requires -Version 7.2
<#
.SYNOPSIS
  Installation automatique d'une construction réussie (mode autonome du skill, demande du directeur du 18/11/2026).

.DESCRIPTION
  1. Refuse si le journal de construction (-Journal) contient « FAIL », « ÉCHEC », « Traceback », « ROUTE PHYSIQUE NON
     CONSTRUITE », ou ne contient pas « RELECTURE CONFORME » : on n'installe jamais une construction non conforme.
  2. Range la construction dans une version datée de Z:\acrxs\unreal\dist\<Version> : route physique et table
     (Z:\acrxs\construction\dist\zz_acrxs_*_P.*) et décor cuit (Z:\acrxs\unreal\dist\zz_gc_gc_P.*). Les trois lots doivent
     être plus récents que -Depuis (début de la construction), sinon c'est un ancien fichier : refus.
     Les versions précédentes restent dans leurs dossiers : choisir_decor.ps1 -Decor <ancienne> revient en arrière.
  3. Attend que le jeu soit fermé (vérifié toutes les 2 minutes, au plus -AttenteMax minutes), puis installe la version
     avec choisir_decor.ps1 -Oui (jeu fermé obligatoire, les trois lots ensemble).
  Écrit le résultat dans <projet>\INSTALLATION.json et finit par « INSTALLÉ » ou « NON INSTALLÉ : <raison> ».

  Mode ajout (projet dont pc\scripts\commun.ps1 a $script:IdAjout non vide : toute spéciale créée par creer_speciale.py
  depuis le 18/11/2026 ; acr-grand-caunet\docs\20_plusieurs_speciales.md). La spéciale s'AJOUTE au lieu « Sainte Baume
  Rallye » : rien du Grand Caunet n'est retiré. À l'étape 2, les lots sont la route de la spéciale
  (construction\ajout_<id>\dist\zz_acrxs_<id>_P.*), son décor (unreal\dist\zz_gc_<id>_P.*) et la table commune du menu,
  refaite par 6_table_asphalte.ps1 du Grand Caunet (-GrandCaunet) après dépôt de la spécification <id>.json dans
  construction\speciales_ajoutees. Si la table commune échoue, la spécification est retirée et rien n'est installé.

.EXAMPLE
  pwsh -File 7_tout_refaire.ps1 -Journal C:\tmp\v1.log *> C:\tmp\v1.sortie.log      (construction, en arrière-plan)
  pwsh -File installer_auto.ps1 -Projet ..\..\acr-col-de-l-espigoulier -Journal C:\tmp\v1.log,C:\tmp\v1.sortie.log `
       -Depuis '2026-11-18T09:00' -Version espigoulier_v1
#>
param(
    [Parameter(Mandatory)][string]$Projet,
    [Parameter(Mandatory)][string[]]$Journal,   # journal de 7_tout_refaire (-Journal) ET sa sortie écran (chaîne Unreal, relecture)
    [Parameter(Mandatory)][datetime]$Depuis,
    [Parameter(Mandatory)][string]$Version,
    [int]$AttenteMax = 480,
    [string]$Travail = 'Z:\acrxs',
    [string]$GrandCaunet = (Join-Path $PSScriptRoot '..\..\acr-grand-caunet'),  # projet qui fait la table commune (mode ajout)
    [string]$Ajout     # force le mode ajout avec cet identifiant (construction faite avec 4_construire.ps1 -Ajout, p. ex. l'essai du Grand Caunet)
)
$ErrorActionPreference = 'Stop'
$Projet = (Resolve-Path $Projet).Path
$etat = Join-Path $Projet 'INSTALLATION.json'
function Fin([string]$statut, [string]$raison) {
    @{ version = $Version; statut = $statut; raison = $raison; date = (Get-Date).ToString('s'); journaux = @($Journal) } |
        ConvertTo-Json | Set-Content $etat -Encoding utf8
    if ($statut -eq 'installé') { Write-Host "INSTALLÉ : $Version" -ForegroundColor Green; exit 0 }
    Write-Host "NON INSTALLÉ : $raison" -ForegroundColor Red; exit 1
}

# 1. la construction est-elle conforme ?
$tout = @()
foreach ($x in $Journal) {
    if (-not (Test-Path $x)) { Fin 'refusé' "journal introuvable : $x" }
    $tout += (Resolve-Path $x).Path
    $e1 = [IO.Path]::ChangeExtension($x, '.etape1.log')
    if (Test-Path $e1) { $tout += (Resolve-Path $e1).Path }
}
$mauvais = Select-String -Path $tout -Pattern '^FAIL|ÉCHEC|Traceback|ROUTE PHYSIQUE NON CONSTRUITE|DONNÉES EN ÉCHEC' | Select-Object -First 5
if ($mauvais) { Fin 'refusé' ("construction non conforme : " + (($mauvais | ForEach-Object { $_.Line.Trim() }) -join ' | ')) }
if (-not (Select-String -Path $tout -Pattern 'RELECTURE CONFORME' -Quiet)) { Fin 'refusé' "pas de « RELECTURE CONFORME » dans le journal" }

# 2. ranger la construction dans une version datée
$dist = Join-Path $Travail 'unreal\dist'
$cible = Join-Path $dist $Version
if (Test-Path $cible) { Fin 'refusé' "la version $Version existe déjà (choisir un autre nom)" }
# mode ajout ? (lu dans le commun.ps1 du projet, sans l'exécuter)
$commun = Get-Content (Join-Path $Projet 'pc\scripts\commun.ps1') -Raw -Encoding utf8
$idAjout = if ($Ajout) { $Ajout } elseif ($commun -match "(?m)^\`$script:IdAjout = '([A-Za-z0-9]*)'") { $Matches[1] } else { '' }
if ($idAjout -eq 'AcrXsGrandCaunet') { $idAjout = '' }     # le Grand Caunet lui-même, sur sa copie : conteneurs et table habituels
if ($idAjout) {
    $id = $idAjout.ToLower()
    $route = "zz_acrxs_${id}_P"; $decor = "zz_gc_${id}_P"; $table = 'zz_acrxs_grandcaunet_table_9_P'
    $distAjout = Join-Path $Travail "construction\ajout_$id\dist"
    $spec = Join-Path $distAjout "$id.json"
    if (-not (Test-Path $spec) -or (Get-Item $spec).LastWriteTime -lt $Depuis) { Fin 'refusé' "spécification $spec absente ou antérieure à la construction" }
    foreach ($n in $route, $decor) {
        $f = @(Get-ChildItem $(if ($n -eq $route) { $distAjout } else { $dist }) "$n.*" -File)
        if ($f.Count -ne 3) { Fin 'refusé' "$n : $($f.Count) fichier(s) au lieu de 3" }
        if (@($f | Where-Object { $_.LastWriteTime -lt $Depuis })) { Fin 'refusé' "$n antérieur au début de la construction ($Depuis)" }
    }
    # table commune : la spéciale y est inscrite, avec les autres spéciales ajoutées, par le Grand Caunet
    $ajouts = Join-Path $Travail 'construction\speciales_ajoutees'
    New-Item -ItemType Directory -Force $ajouts | Out-Null
    $inscrite = Join-Path $ajouts "$id.json"
    $avant = if (Test-Path $inscrite) { Get-Content $inscrite -Raw } else { $null }
    Copy-Item $spec $inscrite -Force
    $t6 = Join-Path (Resolve-Path $GrandCaunet).Path 'pc\scripts\6_table_asphalte.ps1'
    $j6 = Join-Path $Projet "table_commune_$Version.log"
    pwsh -NoProfile -ExecutionPolicy Bypass -File $t6 *> $j6
    $code6 = $LASTEXITCODE
    if ($code6 -ne 0 -or -not (Select-String -Path $j6 -Pattern "spéciale ajoutée .*\($idAjout\)" -Quiet) -or (Select-String -Path $j6 -Pattern 'ÉCHEC' -Quiet)) {
        if ($null -ne $avant) { Set-Content $inscrite $avant -NoNewline } else { Remove-Item $inscrite }
        Fin 'refusé' "table commune du menu non conforme (code $code6) : voir $j6"
    }
    Write-Host "table commune refaite avec $idAjout (journal $j6)"
    $lots = @(@(Get-ChildItem $distAjout "$route.*" -File), @(Get-ChildItem $dist "$decor.*" -File),
              @(Get-ChildItem (Join-Path $Travail 'construction\dist') "$table.*" -File)) | ForEach-Object { $_ }
    $attendus = $route, $table, $decor
} else {
$lots = @(
    @(Get-ChildItem (Join-Path $Travail 'construction\dist') 'zz_acrxs_*_P.*' -File),
    @(Get-ChildItem $dist 'zz_gc_gc_P.*' -File)
) | ForEach-Object { $_ }
$attendus = 'zz_acrxs_grandcaunet_P', 'zz_acrxs_grandcaunet_table_9_P', 'zz_gc_gc_P'
}
foreach ($a in $attendus) {
    $f = @($lots | Where-Object { $_.BaseName -eq $a })
    if ($f.Count -ne 3) { Fin 'refusé' "$a : $($f.Count) fichier(s) au lieu de 3" }
    $vieux = @($f | Where-Object { $_.LastWriteTime -lt $Depuis })
    if ($vieux) { Fin 'refusé' "$a date du $($vieux[0].LastWriteTime) : antérieur au début de la construction ($Depuis)" }
}
New-Item -ItemType Directory $cible | Out-Null
foreach ($f in $lots | Where-Object { $attendus -contains $_.BaseName }) {
    if ($f.DirectoryName -eq $dist) { Move-Item $f.FullName $cible } else { Copy-Item $f.FullName $cible }
}
if ($idAjout) { Copy-Item $spec $cible }      # trace de ce qui a été inscrit au menu
Write-Host "construction rangée dans $cible"

# 3. attendre que le jeu soit fermé, puis installer
$t0 = Get-Date
while (Get-Process -Name 'acr', 'acr-Win64-Shipping' -ErrorAction SilentlyContinue) {
    if (((Get-Date) - $t0).TotalMinutes -gt $AttenteMax) { Fin 'en attente' "le jeu est resté ouvert $AttenteMax minutes ; version prête : $Version" }
    Write-Host "jeu ouvert : nouvel essai dans 2 minutes"
    Start-Sleep -Seconds 120
}
$choisir = Join-Path $Projet 'pc\etape2_unreal\scripts_pc\choisir_decor.ps1'
$choix = @('-Decor', $Version, '-Oui')
if ($idAjout) { $choix += @('-Nom', "zz_gc_$($idAjout.ToLower())_P") }
pwsh -NoProfile -ExecutionPolicy Bypass -File $choisir @choix
if ($LASTEXITCODE -ne 0) { Fin 'échec' "choisir_decor.ps1 a échoué (code $LASTEXITCODE)" }
Fin 'installé' ''
