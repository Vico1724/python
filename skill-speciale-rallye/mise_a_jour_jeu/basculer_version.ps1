#Requires -Version 7.2
<#
.SYNOPSIS
  Fait passer la chaîne de construction d'une version du jeu à une autre : la version visée par les scripts
  ($script:BuildJeu de pc\scripts\commun.ps1), le fichier de correspondance (acr_<build>.usmap), le catalogue des
  éléments du jeu (catalogue_jeu_<build>.txt.gz) et la liste des archives (acr_paks_build_<build>.csv).

  Sans -Appliquer : montre seulement ce qui changerait (fichier, ligne, avant, après).
  Avec -Appliquer : écrit les fichiers de référence de la nouvelle version dans data\reference de chaque projet, puis
  remplace les références dans les scripts (.ps1, .py) des projets acr-* et du skill. Les relevés et les documents
  gardent la version où ils ont été faits. Retour en arrière : -Vers <ancienne> -Appliquer (ou git).

  Refuse tant que le fichier de correspondance de la nouvelle version n'est pas validé (apres_mise_a_jour.ps1), ou que
  son rapport signale un point bloquant (-Forcer pour passer outre, en connaissance de cause).

.EXAMPLE
  pwsh -File basculer_version.ps1                  (essai : liste des changements vers la version installée)
  pwsh -File basculer_version.ps1 -Appliquer
  pwsh -File basculer_version.ps1 -Vers 25170642 -Appliquer   (retour à la 0.6)
#>
param([string]$Vers, [string]$Depuis, [switch]$Appliquer, [switch]$Forcer,
      [string]$AutreDepot)   # autre copie du monodépôt (essais du kit) ; par défaut celui qui contient ce script
# (un paramètre nommé comme une variable de commun_maj.ps1, $Depot par exemple, serait écrasé par le dot-sourcing)
. "$PSScriptRoot\commun_maj.ps1"
$ErrorActionPreference = 'Stop'
if ($AutreDepot) { $script:Depot = (Resolve-Path $AutreDepot).Path; $script:GrandCaunet = Join-Path $script:Depot 'acr-grand-caunet' }
Start-Journal 'basculer_version'
if (-not $Depuis) { $Depuis = Get-BuildChaine }
if (-not $Vers) { $Vers = (Get-EtatSteam).buildid }
if ($Vers -notmatch '^\d+$' -or $Depuis -notmatch '^\d+$') { Echec "versions attendues en chiffres (Depuis $Depuis, Vers $Vers)" }
if ($Vers -eq $Depuis) { Ok "la chaîne est déjà en version $Vers"; Stop-Journal; exit 0 }
Ok "chaîne : $Depuis -> $Vers$(if (-not $Appliquer) { ' (essai : rien n''est écrit)' })"

Etape "Fichier de correspondance de la version $Vers"
$usmap = Join-Path $script:Travail "mappings\acr_$Vers.usmap"
if (-not (Test-Path $usmap)) { Echec "$usmap absent : apres_mise_a_jour.ps1 d'abord" }
$marque = Join-Path $script:Travail "mappings\acr_$Vers.valide.json"
$cacheJson = Join-Path $script:Travail "mappings\cache\$Vers.json"
$valide = (Test-Path $marque) -or ((Test-Path $cacheJson) -and (Get-Content $cacheJson -Raw | ConvertFrom-Json).validated.ok)
if ($valide) { Ok "validé" } elseif ($Forcer) { Attention "non validé (-Forcer)" } else { Echec "$usmap n'est pas validé : apres_mise_a_jour.ps1 (ou -Forcer)" }
$rapport = Join-Path $script:Versions "$Vers\RAPPORT.md"
if (Test-Path $rapport) {
    $bloq = Select-String -Path $rapport -Pattern '\*\*(\d+) point\(s\) bloquant' | Select-Object -First 1
    if ($bloq -and -not $Forcer) { Echec "le rapport $rapport signale $($bloq.Matches[0].Groups[1].Value) point(s) bloquant(s) : les régler d'abord (ou -Forcer)" }
    Ok "rapport : $(if ($bloq) { 'points bloquants (-Forcer)' } else { 'rien de bloquant' })"
} else { Attention "pas de rapport pour la version $Vers ($rapport)" }

Etape "Fichiers de référence de la version $Vers"
$refs = @("catalogue_jeu_$Vers.txt.gz", "acr_paks_build_$Vers.csv")
$prepares = Join-Path $script:Versions "$Vers\reference"
$existants = Join-Path $script:GrandCaunet 'data\reference'
if (@($refs | Where-Object { Test-Path (Join-Path $existants $_) }).Count -eq 2) { $source = $existants; Ok "déjà dans $existants" }
else {
    $liste = Join-Path $script:Versions "$Vers\liste_retoc.txt"
    $releve = Join-Path $script:Versions "$Vers\releve.json"
    foreach ($f in $liste, $releve) { if (-not (Test-Path $f)) { Echec "$f absent : apres_mise_a_jour.ps1 d'abord" } }
    New-Item -ItemType Directory -Force $prepares | Out-Null
    # catalogue : chemins uniques de retoc list, sans le préfixe ../../../ (même forme que catalogue_jeu_25170642.txt.gz)
    $chemins = [Collections.Generic.SortedSet[string]]::new([StringComparer]::Ordinal)
    foreach ($l in [IO.File]::ReadLines($liste)) {
        $c = $l -split '\s+'
        if ($c.Count -ge 6 -and $c[-1] -ne '-') { [void]$chemins.Add(($c[-1] -replace '^\.\./\.\./\.\./', '')) }
    }
    $gz = Join-Path $prepares $refs[0]
    $fs = [IO.File]::Create($gz); $z = [IO.Compression.GZipStream]::new($fs, [IO.Compression.CompressionLevel]::Optimal)
    $w = [IO.StreamWriter]::new($z, [Text.UTF8Encoding]::new($false)); $w.NewLine = "`n"
    foreach ($p in $chemins) { $w.WriteLine($p) }
    $w.Dispose()
    # archives d'origine et leurs tailles (0_controle.ps1)
    $r = Get-Content $releve -Raw -Encoding utf8 | ConvertFrom-Json
    $lignes = @($r.fichiers_steam | Where-Object { $_.chemin -match '^acr\\Content\\Paks\\[^\\]+$' } |
        ForEach-Object { [pscustomobject]@{ fichier = Split-Path $_.chemin -Leaf; taille_octets = $_.taille } } |
        Sort-Object fichier -Culture ([cultureinfo]::InvariantCulture))
    $lignes | ConvertTo-Csv -UseQuotes Never | Set-Content (Join-Path $prepares $refs[1]) -Encoding utf8NoBOM
    $source = $prepares
    Ok "catalogue : $($chemins.Count) éléments ; archives : $($lignes.Count) fichiers ($prepares)"
}

Etape "Références à changer"
$motifs = [ordered]@{
    "acr_$Depuis.usmap" = "acr_$Vers.usmap"
    "catalogue_jeu_$Depuis.txt.gz" = "catalogue_jeu_$Vers.txt.gz"
    "acr_paks_build_$Depuis.csv" = "acr_paks_build_$Vers.csv"
    "`$script:BuildJeu = '$Depuis'" = "`$script:BuildJeu = '$Vers'"
    "pour la version $Depuis" = "pour la version $Vers"
}
$fichiers = @()
foreach ($p in Get-Projets) {
    $fichiers += @(Get-ChildItem (Join-Path $p.FullName 'pc') -Recurse -File -Include '*.ps1', '*.py' -ErrorAction SilentlyContinue)
    $fichiers += @(Get-ChildItem (Join-Path $p.FullName 'scripts') -File -Filter '*.py' -ErrorAction SilentlyContinue)
}
$skill = Join-Path $script:Depot 'skill-speciale-rallye'
$fichiers += @(Get-ChildItem (Join-Path $skill 'hote_munster') -File -Filter '*.ps1') + @(Get-ChildItem (Join-Path $skill 'scripts') -File -Filter '*.py')
$aChanger = @()
foreach ($f in $fichiers | Where-Object { $_.FullName -notlike '*\__pycache__\*' }) {
    $octets = [IO.File]::ReadAllBytes($f.FullName)
    $bom = $octets.Length -ge 3 -and $octets[0] -eq 0xEF -and $octets[1] -eq 0xBB -and $octets[2] -eq 0xBF
    $texte = [Text.Encoding]::UTF8.GetString($octets, $(if ($bom) { 3 } else { 0 }), $octets.Length - $(if ($bom) { 3 } else { 0 }))
    $nouveau = $texte
    foreach ($k in $motifs.Keys) { $nouveau = $nouveau.Replace($k, $motifs[$k]) }
    if ($nouveau -eq $texte) { continue }
    $aChanger += [pscustomobject]@{ f = $f; bom = $bom; texte = $nouveau }
    $rel = $f.FullName.Substring($script:Depot.Length + 1)
    $n = 0
    $lignesAvant = $texte -split "`n"
    for ($i = 0; $i -lt $lignesAvant.Count; $i++) {
        $l = $lignesAvant[$i]
        $m = $l
        foreach ($k in $motifs.Keys) { $m = $m.Replace($k, $motifs[$k]) }
        if ($m -ne $l) { $n++; Write-Host ("  {0}:{1}  {2}" -f $rel, ($i + 1), $m.Trim().Substring(0, [Math]::Min(150, $m.Trim().Length))) -ForegroundColor DarkGray }
    }
}
Ok "$($aChanger.Count) fichiers à changer (sur $($fichiers.Count) relus) dans $(@(Get-Projets).Count) projets et le skill"

if (-not $Appliquer) {
    Write-Host "Essai seulement. Pour écrire : basculer_version.ps1 -Vers $Vers -Appliquer" -ForegroundColor Cyan
    Stop-Journal; exit 0
}

Etape "Écriture"
foreach ($p in Get-Projets) {
    $d = Join-Path $p.FullName 'data\reference'
    New-Item -ItemType Directory -Force $d | Out-Null
    foreach ($x in $refs) { if (-not (Test-Path (Join-Path $d $x))) { Copy-Item (Join-Path $source $x) $d } }
}
Ok "fichiers de référence de la version $Vers dans data\reference de chaque projet"
foreach ($x in $aChanger) {
    $enc = [Text.UTF8Encoding]::new($x.bom)
    [IO.File]::WriteAllText($x.f.FullName, $x.texte, $enc)
}
Ok "$($aChanger.Count) scripts passés à la version $Vers"
Set-Content (Join-Path $script:Versions 'actuelle.txt') $Vers -Encoding utf8
$verif = Get-BuildChaine
if ($verif -ne $Vers) { Echec "après écriture, la chaîne dit $verif" }
Ok "chaîne en version $Vers. À commiter (dépôt $script:Depot), puis reconstruire_speciales.ps1"
Stop-Journal
