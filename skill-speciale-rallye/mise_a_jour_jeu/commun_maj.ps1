# commun_maj.ps1 - réglages et fonctions du kit de passage à une nouvelle version du jeu (à dot-sourcer).
# Voir LISEZMOI.md dans ce dossier. PowerShell 7.

$script:Jeu = 'Z:\Steamlibrary\steamapps\common\Assetto Corsa Rally'
$script:Travail = 'Z:\acrxs'
$script:Versions = Join-Path $script:Travail 'versions_jeu'            # un dossier par version du jeu (relevés, instantané)
$script:Retires = Join-Path $script:Versions 'mods_retires'             # mods mis de côté, par groupe
$script:Depot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path    # monodépôt (acr-grand-caunet, acr-sainte-baume, ...)
$script:GrandCaunet = Join-Path $script:Depot 'acr-grand-caunet'
$script:Retoc = Join-Path $script:Travail 'bin\retoc\bin\retoc.exe'
$script:AcrRef = Join-Path $script:Travail 'bin\acr-ref\acr-ref.exe'
$script:AcrAdditive = Join-Path $script:Travail 'bin\acr-additive\acr-additive.exe'
$script:AcrMappings = Join-Path $script:Travail 'acr-extrastages\tools\acr-mappings\target\release\acr-mappings.exe'
$script:AppId = '3917090'
$script:DepotSteam = '3917093'
$script:ConteneurOrigine = '^(global|pakchunk\d+(optional)?-Windows)$'  # conteneurs livrés par Steam (vanilla.ps1 d'ACR Extra Stages)
# Paquets « DLSS 5 Neural Rendering for OptiScaler » posés à la main le 25/10/2026 dans acr\Binaries\Win64 (aucun n'est
# dans Manifest_NonUFSFiles_Win64.txt) : dxgi.dll s'insère dans le rendu du jeu.
$script:Injecteurs = @('dxgi.dll', 'OptiScaler', 'OptiScaler.ini', 'OptiScaler.log', 'nvngx_dlssnr.dll', 'nvngx.dll_dlssnr.dll',
                       'dlss5-autopilot.json', 'READ ME - DLSS Neural Rendering.txt', '!! EXTRACT ALL FILES TO GAME FOLDER !!',
                       'Licenses\DirectX_LICENSE.txt', 'Licenses\FidelityFX_v2_LICENSE.md', 'Licenses\RenoDX_ATTRIBUTION.txt',
                       'Licenses\XeSS_LICENSE.txt')
# Tables du menu que notre conteneur zz_acrxs_grandcaunet_table_9_P livre (6_table_asphalte.ps1) et que le registre BioBio livre aussi
$script:Tables = [ordered]@{
    DT_Levels = 'Common'; DT_Tracks = 'TrackSelection'; DT_TracksVariants = 'TrackSelection'; DT_TracksLocations = 'TrackSelection'
    DT_TracksLocationsLogos = 'TrackSelection'; DT_TracksLocationsBackgrounds = 'TrackSelection'; DT_StickersTrackLogos = 'Customization'
}
# Autres données du jeu relues pour le rapport (surfaces de la physique)
$script:AutresExports = @('acr/Content/Data/Gameplay/PhysicalMaterials/DA_PhysMaterialsMappingCommon.uasset',
                          'acr/Content/Data/Gameplay/PhysicalMaterials/PM_SurfaceTarmacSmooth.uasset')
# Caches d'extraction des scripts de construction : Test-VanillaStamp (vanilla.ps1) les croit valables quelle que soit la
# version du jeu. Après une mise à jour, ils sont à écarter.
$script:Caches = @('legacy-vanilla', 'legacy-hafren-complet', 'legacy-db', 'legacy-munster-complet')

# --- journal et messages (mêmes conventions que pc\scripts\commun.ps1 des projets) -------------------------------------
function Start-Journal([string]$Nom) {
    $dir = Join-Path $script:Travail 'journal'
    New-Item -ItemType Directory -Force $dir | Out-Null
    $script:Journal = Join-Path $dir ("{0}_{1}.log" -f $Nom, (Get-Date -Format 'yyyyMMdd_HHmmss'))
    Start-Transcript -Path $script:Journal -Append | Out-Null
    Write-Host "Journal : $script:Journal"
}
function Stop-Journal { try { Stop-Transcript | Out-Null } catch { } }
function Etape([string]$t) { Write-Host ""; Write-Host "=== $t ===" -ForegroundColor Cyan }
function Ok([string]$t) { Write-Host "  OK   $t" -ForegroundColor Green }
function Attention([string]$t) { Write-Host "  ATTENTION  $t" -ForegroundColor Yellow }
function Echec([string]$t) { Write-Host "  ÉCHEC $t" -ForegroundColor Red; Stop-Journal; throw $t }
function Confirmer([string]$question, [switch]$Oui) {
    if ($Oui) { return $true }
    return (Read-Host "$question [o/n]") -match '^(o|oui|y|yes)$'
}
function Test-JeuLance { (Get-Process -Name 'acr', 'acr-Win64-Shipping' -ErrorAction SilentlyContinue).Count -gt 0 }
function Get-Paks([string]$Racine = $script:Jeu) { Join-Path $Racine 'acr\Content\Paks' }

# --- Steam ---------------------------------------------------------------------------------------------------------------
function Get-Acf { Join-Path (Split-Path (Split-Path $script:Jeu)) "appmanifest_$($script:AppId).acf" }
# État de l'installation lu dans l'appmanifest : version (buildid), manifeste du dépôt, mise à jour en attente
function Get-EtatSteam {
    $acf = Get-Acf
    if (-not (Test-Path $acf)) { Echec "appmanifest introuvable : $acf" }
    $t = Get-Content $acf -Raw
    function Lire([string]$cle) { if ($t -match "`"$cle`"\s+`"([^`"]*)`"") { $Matches[1] } else { $null } }
    $manifeste = if ($t -match "`"$($script:DepotSteam)`"\s*\{\s*`"manifest`"\s+`"(\d+)`"") { $Matches[1] } else { $null }
    [ordered]@{
        buildid = Lire 'buildid'; cible = Lire 'TargetBuildID'; etat = Lire 'StateFlags'; manifeste = $manifeste
        mise_a_jour_auto = Lire 'AutoUpdateBehavior'; derniere_mise_a_jour = Lire 'LastUpdated'
        a_telecharger = Lire 'BytesToDownload'; telecharge = Lire 'BytesDownloaded'
    }
}
# StateFlags 4 = installé et à jour ; tout autre état (mise à jour demandée, en téléchargement, en pause) n'est pas stable
function Test-SteamStable($e) { $e.etat -eq '4' -and (-not $e.cible -or $e.cible -eq '0' -or $e.cible -eq $e.buildid) }

# Version visée par la chaîne : $script:BuildJeu du pc\scripts\commun.ps1 du Grand Caunet (lu sans l'exécuter)
function Get-BuildChaine([string]$Projet = $script:GrandCaunet) {
    $c = Get-Content (Join-Path $Projet 'pc\scripts\commun.ps1') -Raw -Encoding utf8
    if ($c -match "(?m)^\`$script:BuildJeu = '(\d+)'") { return $Matches[1] }
    Echec "BuildJeu introuvable dans $Projet\pc\scripts\commun.ps1"
}
# Projets de spéciales du dépôt (ceux qui ont pc\scripts\commun.ps1)
function Get-Projets { @(Get-ChildItem $script:Depot -Directory -Filter 'acr-*' | Where-Object { Test-Path (Join-Path $_.FullName 'pc\scripts\commun.ps1') }) }

# --- fichiers ------------------------------------------------------------------------------------------------------------
function Get-Empreinte([string]$f) { (Get-FileHash -LiteralPath $f -Algorithm SHA256).Hash.ToLower() }
# Description d'un fichier : taille, date, et empreinte s'il est petit (ou toujours avec -Toujours)
function Get-Fiche([System.IO.FileInfo]$f, [string]$base, [long]$max = 64MB, [switch]$Toujours) {
    [ordered]@{
        chemin = $f.FullName.Substring($base.TrimEnd('\').Length + 1); taille = $f.Length
        date = $f.LastWriteTimeUtc.ToString('s'); sha256 = $(if ($Toujours -or $f.Length -le $max) { Get-Empreinte $f.FullName } else { $null })
    }
}
# Le fichier est-il un mod (et non un fichier livré par Steam) ? Chemin relatif au dossier du jeu.
function Test-NonSteam([string]$rel) {
    $paks = 'acr\Content\Paks\'
    if ($rel.StartsWith($paks)) {
        $reste = $rel.Substring($paks.Length)
        if ($reste.Contains('\')) { return $true }                                   # ~mods et tout sous-dossier
        return [IO.Path]::GetFileNameWithoutExtension($reste) -notmatch $script:ConteneurOrigine
    }
    if ($rel.StartsWith('acr\Content\stby\')) { return $true }                      # mods mis en attente par une session
    $bin = 'acr\Binaries\Win64\'
    if ($rel.StartsWith($bin)) {
        $r = $rel.Substring($bin.Length)
        foreach ($i in $script:Injecteurs) { if ($r -eq $i -or $r.StartsWith("$i\")) { return $true } }
    }
    return $false
}

# Relevé complet de l'installation : état Steam, fichiers hors Paks, conteneurs d'origine, mods
function Get-Releve {
    $e = Get-EtatSteam
    $tous = @(Get-ChildItem $script:Jeu -Recurse -File -Force)
    $steam = @(); $mods = @()
    foreach ($f in $tous) {
        $rel = $f.FullName.Substring($script:Jeu.Length + 1)
        if (Test-NonSteam $rel) { $mods += Get-Fiche $f $script:Jeu -max 4MB; continue }
        # conteneurs d'origine : empreinte des .utoc et .pak (ils portent l'empreinte de chaque morceau des .ucas)
        if ($rel.StartsWith('acr\Content\Paks\') -and $f.Extension -eq '.ucas') { $steam += Get-Fiche $f $script:Jeu -max 0; continue }
        $steam += Get-Fiche $f $script:Jeu -max 1GB
    }
    # exécutable du jeu (acr.exe ; le manifeste cite acr-Win64-Shipping.exe, absent de l'installation Steam)
    $exe = @('acr.exe', 'acr-Win64-Shipping.exe' | ForEach-Object { Get-Item (Join-Path $script:Jeu "acr\Binaries\Win64\$_") -ErrorAction SilentlyContinue })[0]
    [ordered]@{
        date = (Get-Date).ToString('s'); jeu = $script:Jeu; steam = $e
        exe = $(if ($exe) { [ordered]@{ nom = $exe.Name; taille = $exe.Length; date = $exe.LastWriteTimeUtc.ToString('s'); sha256 = Get-Empreinte $exe.FullName } })
        fichiers_steam = $steam; mods = $mods
    }
}

# Vue « d'origine » : liens physiques vers les seuls conteneurs livrés par Steam (comme New-VanillaView d'ACR Extra Stages)
function New-VueOrigine([string]$Source, [string]$Racine) {
    $src = Get-Paks $Source
    $vue = Get-Paks $Racine
    if (Test-Path $Racine) { [IO.Directory]::Delete($Racine, $true) }
    New-Item -ItemType Directory -Force $vue | Out-Null
    foreach ($f in Get-ChildItem $src -File) {
        if ($f.BaseName -notmatch $script:ConteneurOrigine) { continue }
        New-Item -ItemType HardLink -Path (Join-Path $vue $f.Name) -Target $f.FullName | Out-Null
    }
    if (-not (Test-Path (Join-Path $vue 'global.utoc'))) { Echec "pas de global.utoc dans $src" }
    return $Racine
}

# Liste de tous les morceaux des conteneurs d'un dossier Paks, avec leur empreinte (retoc list, sans fichier de correspondance)
function Save-ListeRetoc([string]$Paks, [string]$Sortie) {
    & $script:Retoc list --hash --path --size $Paks 2>$null | Set-Content $Sortie -Encoding utf8
    if ($LASTEXITCODE -ne 0) { Echec "retoc list $Paks (code $LASTEXITCODE)" }
    $n = @(Get-Content $Sortie).Count
    if ($n -lt 1000) { Echec "retoc list $Paks : $n lignes seulement" }
    return $n
}

# Exporte en JSON les tables du menu et les données de surfaces (acr-ref, CUE4Parse) ; renvoie le nombre d'exports réussis
function Export-Donnees([string]$RacineJeu, [string]$Usmap, [string]$Dossier) {
    New-Item -ItemType Directory -Force $Dossier | Out-Null
    $env:DOTNET_SYSTEM_GLOBALIZATION_INVARIANT = '1'
    $chemins = @($script:Tables.Keys | ForEach-Object { "acr/Content/Data/Database/Main/$($script:Tables[$_])/$_.uasset" }) + $script:AutresExports
    $n = 0
    foreach ($c in $chemins) {
        $sortie = Join-Path $Dossier ([IO.Path]::GetFileNameWithoutExtension($c) + '.json')
        Remove-Item $sortie -ErrorAction SilentlyContinue
        & $script:AcrRef export $c --game $RacineJeu --usmap $Usmap --out $sortie 2>&1 | Out-Null
        if (Test-Path $sortie) { $n++ } else { Attention "export impossible : $c" }
    }
    return $n
}
