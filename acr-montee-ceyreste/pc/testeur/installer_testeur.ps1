<#
  Installe la Montée historique de Ceyreste chez le testeur (Assetto Corsa Rally, mode solo, Essai libre).
  Lancé par INSTALLER.cmd. Windows PowerShell 5.1 suffit. ÉCRIT LE 27/11/2026, JAMAIS EXÉCUTÉ.

  Ce que fait ce script, et rien d'autre :
    1. trouve le jeu (Steam : registre et bibliothèques ; sinon -Jeu "<dossier du jeu>") et vérifie que sa version est
       celle du paquet (paquet.json, build_jeu) ;
    2. vérifie que le jeu est fermé ;
    3. signale les autres mods de spéciales qui livrent aussi les tables du menu (ils seraient masqués, ou la masqueraient) ;
    4. met de côté, dans ce dossier (sauvegarde_<date>\), tout fichier de ~mods qui porterait le même nom ;
    5. copie les 9 fichiers de paks\ dans <jeu>\acr\Content\Paks\~mods et contrôle leurs empreintes SHA-256 ;
    6. écrit installation.json dans ce dossier (lu par DESINSTALLER.cmd).
  Aucune archive d'origine du jeu n'est modifiée. Aucune protection, signature ou anti-triche n'est touchée : ce mod est
  pour le jeu solo hors ligne seulement.
#>
param([string]$Jeu, [switch]$Oui)
$ErrorActionPreference = 'Stop'
$ici = Split-Path -Parent $MyInvocation.MyCommand.Path
function Dire([string]$t, [string]$c = 'Gray') { Write-Host $t -ForegroundColor $c }
function Arret([string]$t) { Dire "NON INSTALLÉ : $t" 'Red'; exit 1 }

$p = Get-Content (Join-Path $ici 'paquet.json') -Raw -Encoding UTF8 | ConvertFrom-Json
Dire "$($p.nom) - paquet du $($p.cree_le), pour le jeu en version $($p.version_jeu) (build $($p.build_jeu))" 'Cyan'

# 1. le jeu
function Trouver-Jeu {
    $racines = @()
    foreach ($cle in 'HKCU:\Software\Valve\Steam', 'HKLM:\SOFTWARE\WOW6432Node\Valve\Steam') {
        try { $v = (Get-ItemProperty $cle -ErrorAction Stop); if ($v.SteamPath) { $racines += $v.SteamPath }; if ($v.InstallPath) { $racines += $v.InstallPath } } catch { }
    }
    $biblio = @()
    foreach ($r in $racines) {
        $biblio += $r
        $vdf = Join-Path $r 'steamapps\libraryfolders.vdf'
        if (Test-Path $vdf) { foreach ($m in [regex]::Matches((Get-Content $vdf -Raw), '"path"\s+"([^"]+)"')) { $biblio += ($m.Groups[1].Value -replace '\\\\', '\') } }
    }
    foreach ($b in ($biblio | Select-Object -Unique)) {
        $j = Join-Path $b 'steamapps\common\Assetto Corsa Rally'
        if (Test-Path (Join-Path $j 'acr\Content\Paks\global.utoc')) { return $j }
    }
    return $null
}
if (-not $Jeu) { $Jeu = Trouver-Jeu }
if (-not $Jeu -or -not (Test-Path (Join-Path $Jeu 'acr\Content\Paks\global.utoc'))) {
    Arret "jeu introuvable. Relancer avec : INSTALLER.cmd -Jeu `"D:\...\steamapps\common\Assetto Corsa Rally`""
}
Dire "jeu : $Jeu"
$acf = Join-Path (Split-Path (Split-Path $Jeu)) 'appmanifest_3917090.acf'
$build = $null
if (Test-Path $acf) { $m = Select-String -Path $acf -Pattern '"buildid"\s+"(\d+)"' | Select-Object -First 1; if ($m) { $build = $m.Matches[0].Groups[1].Value } }
if (-not $build) { Arret "version du jeu illisible ($acf)" }
if ($build -ne "$($p.build_jeu)") {
    Arret "le jeu est en version $build, ce paquet est fait pour $($p.build_jeu). Ne pas forcer : prévenir l'auteur (une autre version du jeu demande un autre paquet)."
}
Dire "version du jeu : $build (conforme)"

# 2. jeu fermé
if (Get-Process -Name 'acr', 'acr-Win64-Shipping' -ErrorAction SilentlyContinue) { Arret "fermer le jeu d'abord" }

# 3. autres mods qui livrent les tables du menu
$paks = Join-Path $Jeu 'acr\Content\Paks'
$mods = Join-Path $paks '~mods'
$nos = @($p.fichiers.PSObject.Properties | ForEach-Object { $_.Name })
$autres = @()
foreach ($d in $paks, $mods) {
    if (Test-Path $d) { $autres += @(Get-ChildItem $d -File -Filter '*.utoc' | Where-Object { $nos -notcontains $_.Name -and $_.Name -match '(?i)table|registry|registre' }) }
}
if ($autres) {
    Dire "ATTENTION : d'autres mods livrent sans doute les tables du menu : $(($autres | ForEach-Object { $_.Name }) -join ', ')." 'Yellow'
    Dire "  Un seul de ces mods « table » est pris en compte par le jeu ; les spéciales des autres disparaissent du menu (rien ne casse)." 'Yellow'
    Dire "  Si la Montée de Ceyreste n'apparaît pas au menu, retirer provisoirement ces mods, ou le signaler." 'Yellow'
}
if (-not $Oui) {
    $r = Read-Host "Installer les 9 fichiers dans $mods ? [o/n]"
    if ($r -notmatch '^(o|oui|y|yes)$') { Arret "abandon à la demande" }
}

# 4. sauvegarde, 5. copie et contrôle
$cree = -not (Test-Path $mods)
New-Item -ItemType Directory -Force $mods | Out-Null
$sauve = Join-Path $ici ("sauvegarde_{0}" -f (Get-Date -Format 'yyyyMMdd_HHmmss'))
$remplaces = @()
foreach ($n in $nos) {
    $d = Join-Path $mods $n
    if (Test-Path $d) { New-Item -ItemType Directory -Force $sauve | Out-Null; Copy-Item $d $sauve; $remplaces += $n }
}
foreach ($n in $nos) {
    $src = Join-Path $ici "paks\$n"
    if (-not (Test-Path $src)) { Arret "fichier absent du paquet : paks\$n" }
    Copy-Item $src (Join-Path $mods $n) -Force
    $h = (Get-FileHash (Join-Path $mods $n) -Algorithm SHA256).Hash
    if ($h -ne $p.fichiers.$n) { Arret "empreinte inattendue pour $n après copie (paquet abîmé ? retélécharger)" }
}
$etat = [ordered]@{ jeu = $Jeu; build = $build; mods = $mods; dossier_mods_cree = $cree; fichiers = $nos; remplaces = $remplaces
                    sauvegarde = $(if ($remplaces) { $sauve } else { '' }); installe_le = (Get-Date).ToString('s') }
$etat | ConvertTo-Json -Depth 4 | Set-Content (Join-Path $ici 'installation.json') -Encoding UTF8
Dire "INSTALLÉ ($($nos.Count) fichiers, empreintes contrôlées$(if ($remplaces) { " ; $($remplaces.Count) ancien(s) fichier(s) gardé(s) dans $sauve" }))." 'Green'
Dire "Steam hors ligne conseillé. Dans le jeu : $($p.menu) (Essai libre). Pour revenir en arrière : DESINSTALLER.cmd."
