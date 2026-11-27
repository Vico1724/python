#Requires -Version 7.2
<#
.SYNOPSIS
  Installe les outils de l'hôte Munster (greffe_munster.ps1) : la retouche 0011 sur ACR Extra Stages, puis acr-ref et
  acr-additive construits à part, dans Z:\acrxs\bin\acr-ref-munster et Z:\acrxs\bin\acr-additive-munster.

.DESCRIPTION
  1. Contrôle que Z:\acrxs\acr-extrastages porte déjà nos retouches 0001 à 0010 (posées par 2_recuperer_acrxs.ps1 du
     Grand Caunet) : fichiers qu'elles créent et lignes qu'elles ajoutent. Sinon, arrêt : lancer d'abord ce script-là.
  2. Applique 0011-hote-munster.patch, sauf si elle y est déjà (git apply --reverse --check --ignore-whitespace).
     --ignore-whitespace partout : tools\acr-ref\Program.cs est en CRLF dans la copie de travail (LF dans le dépôt), et
     sans cette option git refuse les blocs de la retouche qui le touchent. C'est aussi pourquoi 0011 n'est pas rangée
     dans pc\patches : 2_recuperer_acrxs.ps1 y applique tout sans cette option.
  3. Construit acr-ref (dotnet build) et acr-additive (dotnet publish) dans les dossiers -munster que lit
     greffe_munster.ps1. Z:\acrxs\bin\acr-ref et Z:\acrxs\bin\acr-additive, dont se servent les autres scripts, ne
     changent pas.
  4. Avec -RemplacerAcrAdditive seulement : sauvegarde Z:\acrxs\bin\acr-additive dans Z:\acrxs\bin\acr-additive.avant_0011
     (une seule fois : une sauvegarde existante est gardée telle quelle), puis y publie aussi acr-additive. La table commune
     du menu, faite par 6_table_asphalte.ps1 du Grand Caunet avec ce binaire, doit comprendre l'option DataLayersFrom
     des spécifications écrites par la greffe.
  Rien n'est écrit dans le jeu. Journal : <Travail>\journal\installer_outils_munster_<date>.log.

.PARAMETER Travail    dossier de travail (défaut : Z:\acrxs), qui contient acr-extrastages et bin
.PARAMETER Retouche   retouche 0011 (défaut : 0011-hote-munster.patch à côté de ce script)
.PARAMETER RemplacerAcrAdditive  publie aussi acr-additive dans <Travail>\bin\acr-additive (après sauvegarde)

.EXAMPLE
  pwsh -NoProfile -ExecutionPolicy Bypass -File installer_outils_munster.ps1 -RemplacerAcrAdditive
#>
param(
    [string]$Travail = 'Z:\acrxs',
    [string]$Retouche = (Join-Path $PSScriptRoot '0011-hote-munster.patch'),
    [switch]$RemplacerAcrAdditive
)
$ErrorActionPreference = 'Stop'

# --- petites fonctions (mêmes messages que commun.ps1 du kit) ----------------------------------------------------------
function Etape([string]$t) { Write-Host ""; Write-Host "=== $t ===" -ForegroundColor Cyan }
function Ok([string]$t) { Write-Host "  OK   $t" -ForegroundColor Green }
function Attention([string]$t) { Write-Host "  ATTENTION  $t" -ForegroundColor Yellow }
function Echec([string]$t) { Write-Host "  ÉCHEC $t" -ForegroundColor Red; try { Stop-Transcript | Out-Null } catch { }; throw $t }
function Lancer([string]$exe, [string[]]$arguments, [string]$quoi) {
    Write-Host "  > $exe $($arguments -join ' ')" -ForegroundColor DarkGray
    & $exe @arguments 2>&1 | ForEach-Object { "$_" } | Out-Host
    if ($LASTEXITCODE -ne 0) { Echec "$quoi (code de sortie $LASTEXITCODE)" }
}
# Le fichier contient-il ce texte ? (-Utf16 : chaîne littérale d'un assemblage .NET, rangée en UTF-16)
function Test-Contient([string]$f, [string]$texte, [switch]$Utf16) {
    if (-not (Test-Path -LiteralPath $f)) { return $false }
    $brut = [Text.Encoding]::Latin1.GetString([IO.File]::ReadAllBytes($f))
    $motif = if ($Utf16) { ($texte.ToCharArray() | ForEach-Object { "$_`0" }) -join '' } else { $texte }
    return $brut.Contains($motif)
}

$journal = Join-Path $Travail 'journal'
New-Item -ItemType Directory -Force $journal | Out-Null
Start-Transcript -Path (Join-Path $journal ("installer_outils_munster_{0}.log" -f (Get-Date -Format 'yyyyMMdd_HHmmss'))) -Append | Out-Null
foreach ($t in 'git', 'dotnet') { if (-not (Get-Command $t -ErrorAction SilentlyContinue)) { Echec "$t absent : lancer d'abord 1_prerequis.ps1 du Grand Caunet" } }
$src = Join-Path $Travail 'acr-extrastages'
$bin = Join-Path $Travail 'bin'
if (-not (Test-Path (Join-Path $src '.git'))) { Echec "ACR Extra Stages absent de $src : lancer d'abord 2_recuperer_acrxs.ps1 du Grand Caunet" }
if (-not (Test-Path -LiteralPath $Retouche)) { Echec "retouche absente : $Retouche" }

Etape "Retouches 0001 à 0010 dans $src"
# fichier créé ou modifié par la retouche, et ligne qu'elle y ajoute ($null : présence du fichier seulement)
$reperes = @(
    @('0001-keep-variants', 'tools\acr-ref\StageBuild.cs', '"keep-variants"'),
    @('0004-visuals-exclude', 'tools\acr-ref\Visuals.cs', 'visuals-exclude'),
    @('0005-personnages', 'tools\acr-ref\Characters.cs', $null),
    @('0006-ligne-ideale', 'tools\acr-ref\Weather.cs', $null),
    @('0006-ligne-ideale', 'tools\acr-ref\ServicePark.cs', $null),
    @('0006-ligne-ideale', 'tools\acr-ref\Officials.cs', $null),
    @('0007-rallye', 'tools\acr-ref\Rally.cs', $null),
    @('0009-rallye-copie', 'tools\acr-ref\Rally.cs', 'variant_template'),
    @('0010-plaques-et-stop', 'tools\acr-ref\Officials.cs', 'KeepsWelshLateral'))
$manque = @()
foreach ($r in $reperes) {
    $f = Join-Path $src $r[1]
    if (-not (Test-Path $f)) { $manque += "$($r[0]) ($($r[1]) absent)" }
    elseif ($r[2] -and -not (Select-String -LiteralPath $f -SimpleMatch $r[2] -Quiet)) { $manque += "$($r[0]) (« $($r[2]) » absent de $($r[1]))" }
}
if ($manque) { Echec "retouches du Grand Caunet absentes : $($manque -join ' ; ') : lancer 2_recuperer_acrxs.ps1 du Grand Caunet" }
Ok "retouches 0001 à 0010 présentes ($($reperes.Count) repères)"

Etape "Retouche 0011 (hôte Munster)"
# copie LF de la retouche, comme 2_recuperer_acrxs.ps1 (Git pour Windows peut l'avoir passée en CRLF)
$lf = Join-Path $Travail 'patches-lf'
New-Item -ItemType Directory -Force $lf | Out-Null
$pf = Join-Path $lf (Split-Path $Retouche -Leaf)
[IO.File]::WriteAllText($pf, ((Get-Content -Raw -LiteralPath $Retouche) -replace "`r`n", "`n"))
& git -C $src apply --reverse --check --ignore-whitespace $pf 2>$null
if ($LASTEXITCODE -eq 0) { Ok "$(Split-Path $Retouche -Leaf) déjà appliquée" }
else {
    Lancer 'git' @('-C', $src, 'apply', '--check', '--ignore-whitespace', $pf) "vérification de la retouche 0011"
    Lancer 'git' @('-C', $src, 'apply', '--ignore-whitespace', $pf) "application de la retouche 0011"
    Ok "$(Split-Path $Retouche -Leaf) appliquée"
}
if (-not (Test-Path (Join-Path $src 'tools\acr-ref\HostDress.cs'))) { Echec "tools\acr-ref\HostDress.cs absent après la retouche 0011" }
if (-not (Select-String -LiteralPath (Join-Path $src 'tools\acr-additive\Registry.cs') -SimpleMatch 'DataLayersFrom' -Quiet)) {
    Echec "DataLayersFrom absent de tools\acr-additive\Registry.cs après la retouche 0011"
}

Etape "Construction de acr-ref et acr-additive pour l'hôte Munster (kit .NET)"
$refM = Join-Path $bin 'acr-ref-munster'
$addM = Join-Path $bin 'acr-additive-munster'
Lancer 'dotnet' @('build', (Join-Path $src 'tools\acr-ref\AcrRef.csproj'), '-c', 'Release', '-o', $refM, '--nologo', '-v', 'q') "construction de acr-ref (hôte Munster)"
Lancer 'dotnet' @('publish', (Join-Path $src 'tools\acr-additive\AcrAdditive.csproj'), '-c', 'Release', '-o', $addM, '--nologo', '-v', 'q') "construction de acr-additive (hôte Munster)"
if (-not (Test-Contient (Join-Path $refM 'acr-ref.dll') 'host-dress' -Utf16)) { Echec "$refM\acr-ref.dll ne connaît pas la commande host-dress" }
if (-not (Test-Contient (Join-Path $addM 'acr-additive.dll') 'DataLayersFrom')) { Echec "$addM\acr-additive.dll ne connaît pas DataLayersFrom" }
foreach ($f in (Join-Path $refM 'acr-ref.exe'), (Join-Path $addM 'acr-additive.exe')) { if (-not (Test-Path $f)) { Echec "$f absent après la construction" } }
Ok "acr-ref dans $refM (host-dress), acr-additive dans $addM (DataLayersFrom)"

if ($RemplacerAcrAdditive) {
    Etape "acr-additive de la table commune du menu (Z:\acrxs\bin\acr-additive)"
    $actuel = Join-Path $bin 'acr-additive'
    $sauve = Join-Path $bin 'acr-additive.avant_0011'
    if (Test-Path $sauve) { Ok "sauvegarde déjà faite, gardée telle quelle : $sauve" }
    elseif (Test-Path $actuel) { Copy-Item $actuel $sauve -Recurse; Ok "sauvegarde : $actuel -> $sauve" }
    else { Attention "$actuel absent : rien à sauvegarder" }
    Lancer 'dotnet' @('publish', (Join-Path $src 'tools\acr-additive\AcrAdditive.csproj'), '-c', 'Release', '-o', $actuel, '--nologo', '-v', 'q') "construction de acr-additive (table commune)"
    if (-not (Test-Contient (Join-Path $actuel 'acr-additive.dll') 'DataLayersFrom')) { Echec "$actuel\acr-additive.dll ne connaît pas DataLayersFrom" }
    Ok "acr-additive avec DataLayersFrom dans $actuel (retour en arrière : recopier $sauve)"
} elseif (-not (Test-Contient (Join-Path $bin 'acr-additive\acr-additive.dll') 'DataLayersFrom')) {
    Attention "$bin\acr-additive ne connaît pas DataLayersFrom : la table commune du menu (6_table_asphalte.ps1) ignorera les calques de Munster ; relancer avec -RemplacerAcrAdditive"
}
Write-Host ""
Write-Host "OUTILS DE L'HÔTE MUNSTER PRÊTS" -ForegroundColor Green
try { Stop-Transcript | Out-Null } catch { }
