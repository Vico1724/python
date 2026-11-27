#Requires -Version 7.2
<#
.SYNOPSIS
  Met de côté les mods du jeu, ou les remet en place, par groupe. Rien n'est effacé : les fichiers sont déplacés (même
  disque, donc instantané, liens physiques conservés) vers Z:\acrxs\versions_jeu\mods_retires\<groupe>\, au même chemin
  relatif qu'au jeu, et consignés dans registre.json.

  Groupes :
    Speciales   nos spéciales : Paks\~mods\zz_*  (routes, décors, table commune du menu)
    Tiers       les autres mods de conteneurs : Paks\pakchunk99-* (BioBio et son registre) et le reste de ~mods
    Injecteurs  le paquet « DLSS 5 Neural Rendering for OptiScaler » de acr\Binaries\Win64 (dxgi.dll, OptiScaler...)

  Remettre des spéciales ou des mods tiers sur une autre version du jeu que celle où ils ont été retirés est refusé
  (sauf -Forcer) : une table du menu de l'ancienne version cacherait les nouveautés, ou ferait planter le jeu.

.EXAMPLE
  pwsh -File mods_du_jeu.ps1 -Action Etat
  pwsh -File mods_du_jeu.ps1 -Action Retirer -Quoi Speciales,Tiers
  pwsh -File mods_du_jeu.ps1 -Action Remettre -Quoi Injecteurs
#>
param(
    [Parameter(Mandatory)][ValidateSet('Etat', 'Retirer', 'Remettre')][string]$Action,
    [string[]]$Quoi = @('Speciales', 'Tiers'),     # Speciales, Tiers, Injecteurs (« A,B » accepté)
    [switch]$Forcer, [switch]$Oui
)
. "$PSScriptRoot\commun_maj.ps1"
$ErrorActionPreference = 'Stop'
$Quoi = @($Quoi | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim() } | Where-Object { $_ })   # -File passe « A,B » en une chaîne
foreach ($q in $Quoi) { if ($q -notin 'Speciales', 'Tiers', 'Injecteurs') { throw "-Quoi : « $q » inconnu (Speciales, Tiers, Injecteurs)" } }
if ($Action -ne 'Etat') { Start-Journal "mods_du_jeu_$($Action.ToLower())" }
$registre = Join-Path $script:Retires 'registre.json'
$etat = if (Test-Path $registre) { Get-Content $registre -Raw -Encoding utf8 | ConvertFrom-Json -AsHashtable } else { @{} }
$build = (Get-EtatSteam).buildid

# fichiers du groupe actuellement dans le jeu (chemins relatifs au dossier du jeu)
function Get-Groupe([string]$g) {
    $paks = Get-Paks
    $mods = Join-Path $paks '~mods'
    switch ($g) {
        'Speciales' { @(if (Test-Path $mods) { Get-ChildItem $mods -File -Filter 'zz_*' }) }
        'Tiers' {
            @(Get-ChildItem $paks -File | Where-Object { $_.BaseName -notmatch $script:ConteneurOrigine }) +
            @(if (Test-Path $mods) { Get-ChildItem $mods -File | Where-Object { $_.Name -notlike 'zz_*' } })
        }
        'Injecteurs' {
            $bin = Join-Path $script:Jeu 'acr\Binaries\Win64'
            foreach ($i in $script:Injecteurs) {
                $p = Join-Path $bin $i
                if (Test-Path $p -PathType Container) { Get-ChildItem $p -Recurse -File } elseif (Test-Path $p) { Get-Item $p }
            }
        }
    }
}
function Rel([System.IO.FileInfo]$f) { $f.FullName.Substring($script:Jeu.Length + 1) }

if ($Action -eq 'Etat') {
    foreach ($g in 'Speciales', 'Tiers', 'Injecteurs') {
        $dans = @(Get-Groupe $g)
        $cote = @(if ($etat[$g]) { $etat[$g].fichiers })
        $quand = if ($etat[$g]) { " (retirés le $($etat[$g].date), jeu en version $($etat[$g].build))" } else { '' }
        Write-Host ("{0,-11} dans le jeu : {1,3} fichier(s) ; mis de côté : {2,3}{3}" -f $g, $dans.Count, $cote.Count, $quand)
        $dans | ForEach-Object { Write-Host "    jeu   $(Rel $_)" -ForegroundColor DarkGray }
        $cote | ForEach-Object { Write-Host "    côté  $_" -ForegroundColor DarkGray }
    }
    Write-Host "Version du jeu installée : $build"
    exit 0
}

if (Test-JeuLance) { Echec "fermer le jeu d'abord" }

if ($Action -eq 'Retirer') {
    $liste = @()
    foreach ($g in $Quoi) { foreach ($f in Get-Groupe $g) { $liste += [pscustomobject]@{ g = $g; f = $f } } }
    if (-not $liste) { Ok "rien à retirer ($($Quoi -join ', '))"; Stop-Journal; exit 0 }
    Etape "Fichiers à mettre de côté (jeu en version $build)"
    $liste | ForEach-Object { Write-Host ("  {0,-10} {1,16:N0}  {2}" -f $_.g, $_.f.Length, (Rel $_.f)) }
    if (-not (Confirmer "Déplacer ces $($liste.Count) fichiers vers $script:Retires ?" -Oui:$Oui)) { Echec "abandon à la demande" }
    foreach ($x in $liste) {
        $rel = Rel $x.f
        $dest = Join-Path (Join-Path $script:Retires $x.g) $rel
        if (Test-Path $dest) { Echec "$dest existe déjà : un retrait précédent n'a pas été remis (voir -Action Etat)" }
        New-Item -ItemType Directory -Force (Split-Path $dest) | Out-Null
        Move-Item -LiteralPath $x.f.FullName -Destination $dest
        if (-not $etat[$x.g]) { $etat[$x.g] = @{ build = $build; date = (Get-Date).ToString('s'); fichiers = @() } }
        $etat[$x.g].fichiers = @($etat[$x.g].fichiers) + $rel
    }
    New-Item -ItemType Directory -Force $script:Retires | Out-Null
    $etat | ConvertTo-Json -Depth 5 | Set-Content $registre -Encoding utf8
    Ok "$($liste.Count) fichiers mis de côté dans $script:Retires (registre.json)"
    Stop-Journal; exit 0
}

# Remettre
foreach ($g in $Quoi) {
    if (-not $etat[$g] -or -not @($etat[$g].fichiers)) { Ok "$g : rien de mis de côté"; continue }
    if ($g -ne 'Injecteurs' -and $etat[$g].build -ne $build -and -not $Forcer) {
        Echec "$g retirés en version $($etat[$g].build), jeu en version $build : leurs tables cacheraient celles du jeu. Reconstruire d'abord (reconstruire_speciales.ps1), ou -Forcer"
    }
    Etape "Remise en place : $g ($(@($etat[$g].fichiers).Count) fichiers, retirés le $($etat[$g].date))"
    if (-not (Confirmer "Remettre ces fichiers dans le jeu ?" -Oui:$Oui)) { Echec "abandon à la demande" }
    $restants = @()
    foreach ($rel in @($etat[$g].fichiers)) {
        $src = Join-Path (Join-Path $script:Retires $g) $rel
        $dest = Join-Path $script:Jeu $rel
        if (-not (Test-Path $src)) { Attention "absent de la réserve : $rel"; continue }
        if (Test-Path $dest) { Attention "déjà présent dans le jeu, laissé de côté : $rel"; $restants += $rel; continue }
        New-Item -ItemType Directory -Force (Split-Path $dest) | Out-Null
        Move-Item -LiteralPath $src -Destination $dest
        Write-Host "  remis : $rel"
    }
    if ($restants) { $etat[$g].fichiers = $restants } else { $etat.Remove($g) }
}
$etat | ConvertTo-Json -Depth 5 | Set-Content $registre -Encoding utf8
Ok "terminé (registre : $registre)"
Stop-Journal
