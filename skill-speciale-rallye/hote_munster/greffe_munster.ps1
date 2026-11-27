<#
.SYNOPSIS
  Greffe sur Munster : met une spéciale construite sur Hafren South dans une copie du niveau Munster du jeu
  (Alsace S2, asphalte), rangée sous /Game/AcrXs/Stages/<Id>/<Id>.

.DESCRIPTION
  La spéciale est toujours construite par la chaîne éprouvée (stage-build sur Hafren South : route physique,
  cellule de jeu, officiels ; décor cuit par Unreal dans la cellule 1LS8…). Ce script prend ce résultat et le pose dans
  le niveau de Munster au lieu de celui de Hafren :

    1. arbre complet de Munster d'origine (niveau persistant, 512 cellules), extrait une fois pour toutes ;
    2. acr-ref host-dress (retouche 0011) sur le persistant de Munster : 421 cellules ne se chargent plus à l'aller,
       895 acteurs toujours chargés sont cachés (relief lointain, HLOD, parc d'assistance, bâtiments, arbres),
       quatre cellules du dernier niveau de la grille deviennent les nôtres, et la boîte physique devient celle de
       la construction sur Hafren (hote_munster.toml) ;
    3. superposition : persistant habillé + cellules de Munster + nos paquets de stage-build (cellule de jeu 22VG à
       la place de D2JQ, officiels A0I1 / 0QY7 à la place de 69JP / 0N8A, BakedData, notes du copilote) ;
    4. acr-additive relocate vers /Game/AcrXs/Stages/<Id>/ ; la cellule AE9Y de Munster pointe vers le décor cuit
       (-NiveauDecor), qui n'a donc pas à être recuit ; les calques de la BakedData passent à ceux de Munster ;
    5. contrôle par acr-additive verify (registre d'essai rangé en Alsace, jamais installé) ;
    6. conteneur zz_acrxs_<id>_P et spécification du menu <id>.json (variante copiée de celle du Grand Caunet, calques
       de données de Munster), à poser dans Z:\acrxs\construction\speciales_ajoutees pour 6_table_asphalte.ps1.

  Ce que la greffe garde de Munster : ciel et lumière d'Alsace, météo sans humidité de base, gestionnaires du niveau
  (surface, traces de pneus, rubalises, foule d'Alsace, replays), captures de reflets. Ce qu'elle perd par rapport à la
  copie de Hafren : les retouches du persistant de Hafren (ciel à la latitude de la Provence, personnages déplacés,
  parc d'assistance déplacé). Rien n'est écrit dans le jeu.

.PARAMETER Construction  dossier de construction sur Hafren (sortie de 4_construire.ps1 : Z:\acrxs\construction\ajout_<id>),
                         qui contient mod\ (stage-build) et stage-*.report.json
.PARAMETER Id            identifiant PascalCase de la copie de Munster (ex. SainteBaumeMunster) ; conteneur zz_acrxs_<id>_P
.PARAMETER NiveauDecor   paquet du décor cuit, cellule unique toujours chargée
                         (défaut : /Game/AcrXs/Stages/<Id>/<Id>/_Generated_/1LS8FPM8JIMX697U3QIPKC01K, chemin où
                         chaine_decor.ps1 cuit le décor d'une spéciale <Id>) ; il peut être celui d'une autre spéciale déjà
                         installée (ex. /Game/AcrXs/Stages/SainteBaume/SainteBaume/_Generated_/1LS8…) : les deux partagent
                         alors le même conteneur de décor
.PARAMETER ConteneurDecor  conteneur du décor (.utoc) ajouté au jeu d'essai de verify, pour que la cellule de décor y soit trouvée
.PARAMETER NomMenu       nom au menu (défaut : nom du rapport de stage-build jusqu'à la première virgule)
.PARAMETER LongueurKm    longueur au menu (défaut : celle de la spéciale de la construction)
.PARAMETER Hote          fichier de réglages de l'hôte (défaut : hote_munster.toml à côté de ce script)
.PARAMETER Dist          dossier du conteneur et de la spécification (défaut : <Travail>\construction\greffe_<id>\dist) ;
                         4_construire.ps1 y met son dossier dist, lu par installer_auto.ps1

.EXAMPLE
  pwsh -File greffe_munster.ps1 -Construction Z:\acrxs\construction\ajout_saintebaume -Id SainteBaumeMunster `
       -NiveauDecor /Game/AcrXs/Stages/SainteBaume/SainteBaume/_Generated_/1LS8FPM8JIMX697U3QIPKC01K `
       -ConteneurDecor 'Z:\Steamlibrary\steamapps\common\Assetto Corsa Rally\acr\Content\Paks\~mods\zz_gc_saintebaume_P.utoc'
#>
param(
    [Parameter(Mandatory)][string]$Construction,
    [Parameter(Mandatory)][string]$Id,
    [string]$NiveauDecor,
    [string]$ConteneurDecor,
    [string]$NomMenu,
    [double]$LongueurKm = 0,
    [string]$Hote,
    [string]$Dist,
    [string]$Jeu = 'Z:\Steamlibrary\steamapps\common\Assetto Corsa Rally',
    [string]$Travail = 'Z:\acrxs'
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Off

# --- petites fonctions (mêmes messages que commun.ps1 du kit) ----------------------------------------------------------
function Etape([string]$t) { Write-Host ""; Write-Host "=== $t ===" -ForegroundColor Cyan }
function Ok([string]$t) { Write-Host "  OK   $t" -ForegroundColor Green }
function Attention([string]$t) { Write-Host "  ATTENTION  $t" -ForegroundColor Yellow }
function Echec([string]$t) { Write-Host "  ÉCHEC $t" -ForegroundColor Red; throw $t }
function Lancer([string]$exe, [string[]]$arguments, [string]$quoi) {
    Write-Host "  > $exe $($arguments -join ' ')" -ForegroundColor DarkGray
    & $exe @arguments 2>&1 | ForEach-Object { "$_" } | Out-Host
    if ($LASTEXITCODE -ne 0) { Echec "$quoi (code de sortie $LASTEXITCODE)" }
}
function Supprimer([string]$d) { if (Test-Path $d) { [IO.Directory]::Delete($d, $true) } }
# Remplace en place, dans un fichier, chaque occurrence ASCII de $de par $vers (même longueur) ; renvoie le nombre.
function Remplacer-Octets([string]$fichier, [string]$de, [string]$vers) {
    if ($de.Length -ne $vers.Length) { Echec "remplacement de longueurs différentes : $de -> $vers" }
    $l1 = [Text.Encoding]::Latin1                     # un octet = un caractère : positions identiques
    $b = [IO.File]::ReadAllBytes($fichier)
    $s = $l1.GetString($b)
    $n = 0; $i = 0
    while (($i = $s.IndexOf($de, $i, [StringComparison]::Ordinal)) -ge 0) {
        [Array]::Copy($l1.GetBytes($vers), 0, $b, $i, $vers.Length); $n++; $i += $de.Length
    }
    if ($n -gt 0) { [IO.File]::WriteAllBytes($fichier, $b) }
    return $n
}

if ($Id -cnotmatch '^[A-Z][A-Za-z0-9]{2,40}$') { Echec "-Id « $Id » : identifiant PascalCase attendu (lettres et chiffres)" }
if (-not $Hote) { $Hote = Join-Path $PSScriptRoot 'hote_munster.toml' }
$niveau = "/Game/AcrXs/Stages/$Id/$Id"
if (-not $NiveauDecor) { $NiveauDecor = "$niveau/_Generated_/1LS8FPM8JIMX697U3QIPKC01K" }
if ($NiveauDecor -notmatch '^/Game/[A-Za-z0-9_/]+$') { Echec "-NiveauDecor « $NiveauDecor » : chemin de paquet /Game/... attendu" }
$nomRoute = "zz_acrxs_$($Id.ToLower())_P"
$bin = Join-Path $Travail 'bin'
$acrRef = Join-Path $bin 'acr-ref-munster\acr-ref.exe'
$additive = Join-Path $bin 'acr-additive-munster\acr-additive.exe'   # avec DataLayersFrom (retouche 0011)
$retoc = Join-Path $bin 'retoc\bin\retoc.exe'
$usmap = Join-Path $Travail 'mappings\acr_26756580.usmap'
$src = Join-Path $Travail 'acr-extrastages'
foreach ($f in $acrRef, $additive, $retoc, $usmap, $Hote) { if (-not (Test-Path $f)) { Echec "$f absent" } }
# même version du jeu que le fichier de correspondance (après une mise à jour : skill-speciale-rallye\mise_a_jour_jeu\LISEZMOI.md)
$acf = Join-Path (Split-Path (Split-Path $Jeu)) 'appmanifest_3917090.acf'
$buildJeu = if ((Test-Path $acf) -and ((Get-Content $acf -Raw) -match '"buildid"\s+"(\d+)"')) { $Matches[1] } else { $null }
$buildUsmap = [regex]::Match($usmap, 'acr_(\d+)\.usmap$').Groups[1].Value
if ($buildJeu -and $buildJeu -ne $buildUsmap -and -not $env:ACR_IGNORER_VERSION) {
    Echec "jeu en version $buildJeu, greffe réglée sur $buildUsmap : suivre skill-speciale-rallye\mise_a_jour_jeu\LISEZMOI.md"
}
# La table commune du menu est faite par 6_table_asphalte.ps1 du Grand Caunet avec bin\acr-additive : sans la retouche 0011,
# il ignorerait DataLayersFrom sans rien dire, et la variante chargerait les calques de Hafren, absents de Munster (ni route
# ni décor). On refuse donc de greffer tant que ce binaire ne la connaît pas.
$additiveCommun = Join-Path $bin 'acr-additive\acr-additive.dll'
if (-not (Test-Path $additiveCommun) -or -not (Select-String -Path $additiveCommun -Pattern 'DataLayersFrom' -SimpleMatch -Quiet)) {
    Echec "$additiveCommun ne connaît pas DataLayersFrom : lancer installer_outils_munster.ps1 -RemplacerAcrAdditive"
}
# Décor emprunté à une autre spéciale : son conteneur doit être nommé (il est contrôlé avec la copie, et la spécification
# du menu le cite) ; sinon c'est le décor cuit de cette spéciale, zz_gc_<id>_P.
if (-not $NiveauDecor.StartsWith("$niveau/") -and -not $ConteneurDecor) {
    Echec "-NiveauDecor $NiveauDecor est hors de $niveau : donner -ConteneurDecor (le .utoc du décor de cette autre spéciale)"
}
if ((Get-Process -Name 'acr', 'acr-Win64-Shipping' -ErrorAction SilentlyContinue).Count -gt 0) { Echec "fermer le jeu d'abord" }
. (Join-Path $src 'mods\common\vanilla.ps1')
$env:ACR_USMAP = $usmap          # lu par acr-additive registry / verify et acr-ref
$env:ACR_GAME_DIR = $Jeu

# cellules de Munster (hote_munster.toml) et de Hafren (stage-build)
$H = '/Game/Levels/WalesS4HafrenSouth'
$M = '/Game/Levels/AlsaceS2Munster'
$celJeuH = '22VG0QIP9ATUQI633K86KWPFP'; $celJeuM = 'D2JQMCALY1NBU69PBHEHCE3DW'
$celDecorM = 'AE9YTP5INQ12MTYV1Q07NQ9SX'
$officiels = [ordered]@{ 'A0I1JHQ2458PSST2XD0UTWQ2I' = '69JPWJZ5Y8BD1EM0C24DUACC6'; '0QY7AIYF1F7BYQ1BH0V2NX22R' = '0N8AQVJ7YD78A7YCKXH4IQ0OG' }
# calques de Hafren dans la BakedData -> calques de Munster (aller jeu, aller accessoires, retour jeu, retour accessoires)
$calques = [ordered]@{
    'DataLayer_BE01CD964559FE7DF04AF19AE47AF47A' = 'DataLayer_A734C0A140CBDD643D051DBDDF717AD8'
    'DataLayer_E8A330AF4A39FA1008DA5DB320303166' = 'DataLayer_A40964F54B9FF5FB74CF87AFA536D8F3'
    'DataLayer_B42F85194792839167406C971316902E' = 'DataLayer_C1EE3E6548E244F2461AB499F254AD3C'
    'DataLayer_C2CDF8EA4FD154BD45E63F93ACB7BD69' = 'DataLayer_0AB7DCE042349ECE7529478D2CBAEDB3' }

Etape "Construction sur Hafren à greffer"
$mod = Join-Path $Construction 'mod'
$rapport = @(Get-ChildItem $Construction -Filter 'stage-*.report.json' -File | Sort-Object LastWriteTime -Descending)[0]
if (-not $rapport) { Echec "aucun stage-*.report.json dans $Construction" }
$gen = Join-Path $mod 'acr\Content\Levels\WalesS4HafrenSouth\_Generated_'
$baked = Join-Path $mod 'acr\Content\Environments\WalesS4HafrenSouth\DataAssets\DA_WalesS4HafrenSouthBakedData.uasset'
$notes = Join-Path $mod 'acr\Content\Data\Pacenote\Tables\DT_PacenoteHafrenSouthForward.uasset'
foreach ($f in (Join-Path $gen "$celJeuH.umap"), $baked, $notes) { if (-not (Test-Path $f)) { Echec "$f absent : construction sur Hafren incomplète" } }
$avecOfficiels = @($officiels.Keys | Where-Object { Test-Path (Join-Path $gen "$_.umap") }).Count -eq $officiels.Count
$r = Get-Content $rapport.FullName -Raw | ConvertFrom-Json
if (-not $r.bounds -or -not $r.bounds.enlarged) { Echec "la construction sur Hafren n'a pas agrandi la boîte physique (--bounds 1) : la greffe en a besoin" }
if (-not $NomMenu) { $NomMenu = ($r.name -split ',')[0].Trim() }
if ($LongueurKm -le 0) {
    $irStage = Get-ChildItem (Join-Path $src 'work\ir') -Filter 'stage.json' -Recurse -ErrorAction SilentlyContinue |
        Where-Object { (Get-Content $_.FullName -Raw | ConvertFrom-Json).id -eq $r.stage } | Select-Object -First 1
    if ($irStage) { $LongueurKm = [math]::Round((Get-Content $irStage.FullName -Raw | ConvertFrom-Json).length_m / 1000, 3) }
    else { Echec "longueur inconnue : donner -LongueurKm" }
}
Ok "$($r.name) ($($r.stage)), $LongueurKm km ; officiels : $(if ($avecOfficiels) { 'oui' } else { 'non' }) ; rapport $($rapport.Name)"
Ok "boîte physique de la construction : X $([math]::Round($r.bounds.world.min_x))..$([math]::Round($r.bounds.world.max_x)), Z $([math]::Round($r.bounds.world.min_z))..$([math]::Round($r.bounds.world.max_z)) m"

$work = Join-Path $Travail "construction\greffe_$($Id.ToLower())"
New-Item -ItemType Directory -Force $work | Out-Null

Etape "Vue d'origine du jeu et arbre complet de Munster"
$vanilla = New-VanillaView $Jeu (Join-Path $Travail 'construction\vanilla')
$paks = Join-Path $vanilla 'acr\Content\Paks'
$munster = Join-Path $Travail 'construction\legacy-munster-complet'
if (-not (Test-VanillaStamp $munster)) { Supprimer $munster }
if (-not (Test-Path (Join-Path $munster 'acr\Content\Levels\AlsaceS2Munster.umap'))) {
    Assert-VanillaPaks $paks
    Lancer $retoc @('to-legacy', '--version', 'UE5_6', '--no-shaders', '--filter', 'Levels/AlsaceS2Munster', $paks, $munster) "extraction de Munster"
    Write-VanillaStamp $munster $paks
}
$cellules = @(Get-ChildItem (Join-Path $munster 'acr\Content\Levels\AlsaceS2Munster\_Generated_') -Filter '*.umap')
# cellules attendues selon la version du jeu : 512 en 25170642 (0.6) ; 509 en 26756580 (0.7, 27/11/2026 : 8KE3, DK09 et
# DKVC retirées, aucune n'est gardée ni citée par hote_munster.toml)
$attendues = @{ '25170642' = 512; '26756580' = 509 }[$buildUsmap]
if (-not $attendues -or $cellules.Count -ne $attendues) { Echec "$($cellules.Count) cellules de Munster (attendues pour la version $buildUsmap : $attendues) : le jeu a changé, relever à nouveau hote_munster.toml" }
Ok "$($cellules.Count) cellules de Munster d'origine"

Etape "Habillage du persistant de Munster (acr-ref host-dress, retouche 0011)"
$toml = Join-Path $work 'hote.toml'
$t = Get-Content $Hote -Raw
if (-not $avecOfficiels) {
    # sans officiels : 69JP et 0N8A restent des cellules du retour, jamais chargées
    foreach ($c in $officiels.Values) {
        $t = $t -replace ", `"$c`"", '' -replace "(?m)^`"$c`" = .*\r?\n", ''
    }
}
Set-Content $toml $t -Encoding utf8
$dress = Join-Path $work 'habille'
Supprimer $dress
Lancer $acrRef @('host-dress', '--legacy', $munster, '--level', 'acr\Content\Levels\AlsaceS2Munster', '--scenery', $toml,
                 '--world', $rapport.FullName, '--out', $dress, '--report', (Join-Path $work 'host-dress.report.json'),
                 '--game', $vanilla, '--usmap', $usmap) "habillage du persistant de Munster"

Etape "Superposition : Munster habillé + nos paquets construits sur Hafren"
$sur = Join-Path $work 'superposition'
Supprimer $sur
$remplaces = @($celJeuM, $celDecorM) + $(if ($avecOfficiels) { @($officiels.Values) } else { @() })
& robocopy (Join-Path $munster 'acr\Content\Levels\AlsaceS2Munster') (Join-Path $sur 'acr\Content\Levels\AlsaceS2Munster') /E /NFL /NDL /NJH /NJS /nc /ns /np `
    /XF @($remplaces | ForEach-Object { "$_.*" }) | Out-Null
if ($LASTEXITCODE -ge 8) { Echec "copie des cellules de Munster ($LASTEXITCODE)" }
foreach ($ext in '.umap', '.uexp', '.ubulk') {
    $f = Join-Path $dress "acr\Content\Levels\AlsaceS2Munster$ext"
    if (Test-Path $f) { Copy-Item $f (Join-Path $sur 'acr\Content\Levels') -Force }
}
$genSur = Join-Path $sur 'acr\Content\Levels\WalesS4HafrenSouth\_Generated_'
New-Item -ItemType Directory -Force $genSur | Out-Null
$prendre = @($celJeuH) + $(if ($avecOfficiels) { @($officiels.Keys) } else { @() })
foreach ($c in $prendre) { Copy-Item (Join-Path $gen "$c.*") $genSur }
foreach ($rel in 'acr\Content\Environments\WalesS4HafrenSouth\DataAssets', 'acr\Content\Data\Pacenote\Tables') {
    & robocopy (Join-Path $mod $rel) (Join-Path $sur $rel) /E /NFL /NDL /NJH /NJS /nc /ns /np | Out-Null
    if ($LASTEXITCODE -ge 8) { Echec "copie de $rel ($LASTEXITCODE)" }
}
$nCel = @(Get-ChildItem (Join-Path $sur 'acr\Content\Levels') -Recurse -Filter '*.umap').Count
Ok "$nCel niveaux superposés (persistant de Munster + $($cellules.Count - $remplaces.Count) cellules de Munster + $($prendre.Count) des nôtres)"

Etape "Copie sous $niveau (acr-additive relocate)"
$copie = Join-Path $work 'copie'
Supprimer $copie
$carte = [ordered]@{}
$carte["$H/_Generated_/$celJeuH"] = "$niveau/_Generated_/$celJeuM"
if ($avecOfficiels) { foreach ($k in $officiels.Keys) { $carte["$H/_Generated_/$k"] = "$niveau/_Generated_/$($officiels[$k])" } }
$carte["$M/_Generated_/$celDecorM"] = $NiveauDecor          # la cellule de décor de Munster pointe vers notre décor cuit
$carte[$H] = $niveau
$carte[$M] = $niveau
$carte['/Game/Environments/WalesS4HafrenSouth/DataAssets/DA_WalesS4HafrenSouthBakedData'] = "/Game/AcrXs/Stages/$Id/DA_${Id}BakedData"
$carte['/Game/Environments/AlsaceS2Munster/DataAssets/DA_AlsaceS2MunsterBakedData'] = "/Game/AcrXs/Stages/$Id/DA_${Id}BakedData"
$carte['/Game/Data/Pacenote/Tables/DT_PacenoteHafrenSouthForward'] = "/Game/AcrXs/Stages/$Id/DT_Pacenote${Id}Forward"
$objets = [ordered]@{ $celJeuH = $celJeuM; 'WalesS4HafrenSouth' = $Id; 'AlsaceS2Munster' = $Id
                      'DA_WalesS4HafrenSouthBakedData' = "DA_${Id}BakedData"; 'DA_AlsaceS2MunsterBakedData' = "DA_${Id}BakedData"
                      'DT_PacenoteHafrenSouthForward' = "DT_Pacenote${Id}Forward" }
if ($avecOfficiels) { foreach ($k in $officiels.Keys) { $objets[$k] = $officiels[$k] } }
foreach ($k in $calques.Keys) { $objets[$k] = $calques[$k] }
$a = @('relocate', '--legacy', $sur, '--out', $copie)
foreach ($k in $carte.Keys) { $a += @('--map', "$k=$($carte[$k])") }
foreach ($k in $objets.Keys) { $a += @('--object', "$k=$($objets[$k])") }
Lancer $additive $a "copie relocalisée (acr-additive relocate)"
$hors = @(Get-ChildItem $copie -Recurse -File | Where-Object { $_.FullName -notlike (Join-Path $copie "acr\Content\AcrXs\Stages\$Id\*") })
if ($hors) { Echec "fichiers hors de /Game/AcrXs/Stages/$Id : $($hors[0].FullName)" }
$nNiv = @(Get-ChildItem $copie -Recurse -File -Include '*.umap').Count
if ($nNiv -ne $nCel) { Echec "$nNiv niveaux relocalisés au lieu de $nCel" }
Ok "copie relocalisée : $nNiv niveaux, BakedData et notes sous /Game/AcrXs/Stages/$Id"
# Chaque cellule cuite renvoie à son entrée du persistant (ULevel.WorldPartitionRuntimeCell : chemin souple dont le
# sous-chemin « PersistentLevel.WorldSettings.WorldPartition_0.WorldPartitionRuntimeSpatialHash_0.<cellule> » est une
# FString, que relocate ne renomme pas). Nos cellules greffées citent encore leur nom de Hafren : on le remplace par
# celui de la cellule de Munster qu'elles occupent (25 caractères des deux côtés), une seule occurrence attendue.
$genCopie = Join-Path $copie "acr\Content\AcrXs\Stages\$Id\$Id\_Generated_"
$greffes = [ordered]@{ $celJeuH = $celJeuM }
if ($avecOfficiels) { foreach ($k in $officiels.Keys) { $greffes[$k] = $officiels[$k] } }
foreach ($k in $greffes.Keys) {
    $n = Remplacer-Octets (Join-Path $genCopie "$($greffes[$k]).uexp") $k $greffes[$k]
    $n += Remplacer-Octets (Join-Path $genCopie "$($greffes[$k]).umap") $k $greffes[$k]
    if ($n -ne 1) { Echec "cellule $($greffes[$k]) : $n renvoi(s) vers la cellule de Hafren $k au lieu de 1" }
}
Ok "renvois des cellules greffées vers le persistant : $($greffes.Count) corrigés ($(($greffes.Keys | ForEach-Object { "$_ -> $($greffes[$_])" }) -join ', '))"
# contrôle des renommages qui comptent : la référence au décor, la BakedData du TrackAvatar, les calques de la BakedData
$pers = Join-Path $copie "acr\Content\AcrXs\Stages\$Id\$Id.umap"
$info = (& $additive pkg-info $pers --names "AcrXs|AlsaceS2Munster|WalesS4HafrenSouth" 2>&1) -join "`n"
if ($info -notmatch [regex]::Escape($NiveauDecor)) { Echec "le persistant ne référence pas le décor $NiveauDecor" }
if ($info -notmatch "DA_${Id}BakedData") { Echec "le persistant ne référence pas DA_${Id}BakedData" }
if ($info -match 'WalesS4HafrenSouth') { Echec "le persistant cite encore Hafren South" }
$bk = Get-ChildItem $copie -Recurse -Filter "DA_${Id}BakedData.uasset" | Select-Object -First 1
$infoB = (& $additive pkg-info $bk.FullName --names "DataLayer_" 2>&1) -join "`n"
foreach ($v in $calques.Values) { if ($infoB -notmatch $v) { Echec "BakedData : calque $v absent après renommage" } }
foreach ($k in $calques.Keys) { if ($infoB -match $k) { Echec "BakedData : calque de Hafren $k encore présent" } }
Ok "références : décor -> $NiveauDecor ; TrackAvatar -> DA_${Id}BakedData ; calques de la BakedData -> ceux de Munster"

Etape "Contrôle de la copie (acr-additive verify, registre d'essai jamais installé)"
$tablesJeu = Join-Path $Travail 'construction\legacy-db'
if (-not (Test-VanillaStamp $tablesJeu)) { Supprimer $tablesJeu }
if (-not (Test-Path (Join-Path $tablesJeu 'acr\Content\Data\Database\Main\Common\DT_Levels.uasset'))) {
    Assert-VanillaPaks $paks
    Lancer $retoc @('to-legacy', '--version', 'UE5_6', '--no-shaders', '--filter', 'Data/Database/Main/', $paks, $tablesJeu) "extraction des tables du jeu"
    Write-VanillaStamp $tablesJeu $paks
}
$ctl = Join-Path $work 'controle'
Supprimer $ctl
$ctlPaks = Join-Path $ctl 'jeu\acr\Content\Paks'
$ctlSpec = Join-Path $ctl 'specs'
New-Item -ItemType Directory -Force $ctlPaks, $ctlSpec | Out-Null
# calques de données de la variante : copiés tels quels de la variante aller de Munster (DataLayersFrom, retouche 0011 ;
# l'option DataLayers d'acr-additive écrit une ligne que le jeu ne relit pas, vérifié le 25/11/2026)
$couches = 'AlsaceS2MunsterFullForward'
$specEssai = [ordered]@{ Id = $Id; Level = $niveau; Location = @{ Row = 'Alsace' }
    Track = [ordered]@{ Template = 'Munster'; Name = $NomMenu }
    Variants = @([ordered]@{ Row = "${Id}FullForward"; Template = 'WelesS4HafrenSouthFullForward'; Name = $NomMenu; StageName = $NomMenu
                             Length = $LongueurKm; DataLayersFrom = $couches }) }
$specEssai | ConvertTo-Json -Depth 6 | Set-Content (Join-Path $ctlSpec "$($Id.ToLower()).json") -Encoding utf8
Lancer $additive @('registry', '--legacy', $tablesJeu, '--out', (Join-Path $ctl 'registre'), (Join-Path $ctlSpec "$($Id.ToLower()).json")) "registre d'essai"
Lancer $retoc @('to-zen', '--version', 'UE5_6', (Join-Path $ctl 'registre'), (Join-Path $ctlPaks 'zz_acrxs_registry_P.utoc')) "empaquetage du registre d'essai"
Lancer $retoc @('to-zen', '--version', 'UE5_6', $copie, (Join-Path $ctlPaks "$nomRoute.utoc")) "empaquetage de la copie (contrôle)"
Get-ChildItem $paks -File | ForEach-Object { New-Item -ItemType HardLink -Path (Join-Path $ctlPaks $_.Name) -Target $_.FullName | Out-Null }
if ($ConteneurDecor) {
    foreach ($ext in '.utoc', '.ucas', '.pak') {
        $f = [IO.Path]::ChangeExtension($ConteneurDecor, $ext)
        if (-not (Test-Path $f)) { Echec "conteneur de décor absent : $f" }
        $d = Join-Path $ctlPaks ([IO.Path]::GetFileName($f))
        try { New-Item -ItemType HardLink -Path $d -Target $f | Out-Null } catch { Copy-Item $f $d }
    }
}
# Sortie gardée de côté puis affichée après tri : les lignes admises s'affichent « ADMIS », pour que les journaux de la
# chaîne (7_tout_refaire.ps1, installer_auto.ps1, qui refusent toute ligne commençant par FAIL) ne les prennent pas pour
# des échecs. Le rapport verify-greffe.txt garde le texte d'origine.
$sortieVerif = @(& $additive verify --vanilla $vanilla --game (Join-Path $ctl 'jeu') --spec $ctlSpec --out (Join-Path $ctl 'verify-greffe.txt') 2>&1 | ForEach-Object { "$_" })
$code = $LASTEXITCODE
$verif = Join-Path $ctl 'verify-greffe.txt'
if (-not (Test-Path $verif)) { Echec "acr-additive verify n'a pas écrit son rapport (code $code)" }
$fails = @(Select-String -Path $verif -Pattern '^FAIL' -ErrorAction SilentlyContinue)
# Lignes admises : celles qui ne concernent que la cellule du décor. C'est un niveau cuit par Unreal (chaine_decor.ps1),
# sans renvoi vers le persistant, comme sur la copie de Hafren qui tourne en jeu ; il est hors du dossier de la spéciale
# quand c'est le décor d'une autre spéciale (-NiveauDecor), et absent du jeu d'essai sans -ConteneurDecor.
$l1 = @(Select-String -Path $verif -Pattern 'streaming cells: \d+ load' | Select-Object -First 1)
$mauvaises = @(if ($l1 -and $l1[0].Line -match '; bad: (.*)$') { $Matches[1] -split '; ' })
$seulDecor = $mauvaises.Count -eq 1 -and $mauvaises[0].StartsWith($NiveauDecor)
$admis = @($fails | Where-Object {
    $seulDecor -and ($_.Line -match 'streaming cells: (\d+) load' -or
                     ($_.Line -match '(\d+)/(\d+) cells point back' -and [int]$Matches[2] - [int]$Matches[1] -eq 1)) })
$lignesAdmises = @($admis | ForEach-Object { $_.Line })
foreach ($l in $sortieVerif) {
    if ($lignesAdmises -contains $l) { Write-Host ("ADMIS" + $l.Substring(4)) -ForegroundColor Yellow }
    elseif ($l -match '^\d+ FAILED$' -and $admis.Count -gt 0 -and [int]($l -split ' ')[0] -eq $admis.Count) { Write-Host "verify : $l, tous admis (cellule du décor)" }
    else { Write-Host $l }
}
if (($fails.Count - $admis.Count) -gt 0 -or ($code -ne 0 -and $admis.Count -eq 0)) {
    Echec "contrôle de la copie : $($fails.Count) ligne(s) FAIL (code $code) ; voir $verif"
}
if ($admis) { Attention "verify : $($admis.Count) ligne(s) admise(s), qui ne portent que sur la cellule du décor ($NiveauDecor, niveau cuit par Unreal)" }
Ok "contrôle de la copie : $((Select-String -Path $verif -Pattern '^PASS').Count) PASS ; voir $verif"
Supprimer (Join-Path $ctl 'jeu')

Etape "Conteneur de la spéciale sur Munster"
$dist = if ($Dist) { $Dist } else { Join-Path $work 'dist' }
New-Item -ItemType Directory -Force $dist | Out-Null
Remove-Item (Join-Path $dist "$nomRoute.*") -ErrorAction SilentlyContinue
Lancer $retoc @('to-zen', '--version', 'UE5_6', $copie, (Join-Path $dist "$nomRoute.utoc")) "empaquetage de la copie"
Get-ChildItem $dist "$nomRoute.*" | ForEach-Object { Ok ("{0} ({1:N1} Mo)" -f $_.Name, ($_.Length / 1MB)) }
Supprimer $sur
Supprimer $copie
Supprimer $dress
# spécification lue par acr-additive registry (6_table_asphalte.ps1 du Grand Caunet, table commune) : rangée dans le lieu
# commun, variante copiée de celle du Grand Caunet (asphalte, pneus, météo Alsace), calques de données de Munster
$conteneurDecorNom = if ($ConteneurDecor) { [IO.Path]::GetFileNameWithoutExtension($ConteneurDecor) } else { "zz_gc_$($Id.ToLower())_P" }
$spec = [ordered]@{ Id = $Id; Level = $niveau; Location = @{ Row = 'GrandCaunet' }
    Track = [ordered]@{ Template = 'GrandCaunet'; Name = $NomMenu }
    Variants = @([ordered]@{ Row = "${Id}FullForward"; Template = 'AcrXsGrandCaunetFullForward'; Name = $NomMenu; StageName = $NomMenu
                             Length = $LongueurKm; DataLayersFrom = $couches })
    _hote = 'Munster (AlsaceS2Munster, greffe_munster.ps1)'; _decor = $NiveauDecor
    _conteneurs = @($nomRoute, $conteneurDecorNom); _construction = $Construction; _construit_le = (Get-Date).ToString('s') }
$spec | ConvertTo-Json -Depth 6 | Set-Content (Join-Path $dist "$($Id.ToLower()).json") -Encoding utf8
Ok "spécification du menu : $(Join-Path $dist "$($Id.ToLower()).json") (« $NomMenu », $LongueurKm km, hôte Munster)"
Write-Host ""
Write-Host "GREFFE CONFORME : $(Join-Path $dist $nomRoute) (+ décor $conteneurDecorNom)" -ForegroundColor Green
