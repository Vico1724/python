#Requires -Version 7.2
<#
.SYNOPSIS
  Construit le mod d'essai à partir de notre dossier d'échange (export\stage_ir\grand_caunet), avec le constructeur
  d'ACR Extra Stages retouché, puis le contrôle hors du jeu. N'écrit RIEN dans le jeu (voir 5_installer.ps1).
  NON TESTÉ (écrit sans Windows ni le jeu).

  Voie retenue : celle de leur script mods\stage\build.ps1 (« remplacement » de la variante 1/2 de Hafren South,
  Pays de Galles), reproduite ici étape par étape parce que ce script ne sait pas agrandir le monde physique
  (--bounds) ; nos options :
    --bounds 1          agrandit la zone physique de l'hôte (notre route la dépasse de ~45 m)  [déduit du code]
    --keep-variants 1   ne livre pas la table de menus DT_TracksVariants (retouche 0001) : pas de conflit avec BioBio
    --objects ...       nos parapets, murets et balisage (s'il y en a dans stage.json)
    --scenery ...       cache le décor de Hafren South (sauf avec -GarderDecor)
  Ce que fait chaque étape est cité de mods\stage\build.ps1 (lignes indiquées).

.PARAMETER Textures   sol et route avec les matériaux texturés de Hafren (gravier gallois) au lieu des couleurs unies
.PARAMETER Noms       renomme la variante en « Le Grand Caunet » (table de textes ST_Track, livrée en entier)
.PARAMETER Longueur   écrit 6,74 km dans le menu (livre DT_TracksVariants : INCOMPATIBLE avec BioBio installé)
.PARAMETER Asphalte   classe la spéciale en asphalte (pneus asphalte au lieu des pneus terre) et écrit sa longueur au menu :
                      lance 6_table_asphalte.ps1, qui livre la table des variantes dans un conteneur à part, bâti sur
                      celle du mod « registre » s'il y en a un d'installé (sinon sur celle du jeu)
.PARAMETER Ciel       ciel réglé sur la latitude de Monte-Carlo (section [france] de leur config\sky.toml)
.PARAMETER GarderDecor  ne cache pas le décor gallois
.PARAMETER SansObstacles  n'ajoute pas les parapets / balisage
.PARAMETER Personnages  déplace sur la spéciale les 4 commissaires et 6 spectateurs du parc d'assistance de Hafren South
                      (niveau persistant), aux places de stage.json → characters (retouche 0005, --characters 1 ;
                      docs\15_commissaires_et_public.md)
.PARAMETER HumiditeNiveau  humidité de base de l'acteur météo du niveau hôte (Hafren South : 0,1, Munster : aucune) ;
                      0 par défaut, '' pour garder celle de Hafren (retouche 0006, --level-wetness ; docs\14, section 16).
                      La ligne idéale (stage.json → ideal_line) est lue par la même retouche, sans option.
.PARAMETER CellulesOfficiels  cellules de Hafren South dont les officiels sont reportés à notre départ et à notre arrivée
                      (A0I1… départ, 0QY7… arrivée ; méthode B de docs\15) : extraites, gardées dans le sens aller, rendues
                      toujours chargées, acteurs replacés le long de notre route (retouche 0006, --officials)
.PARAMETER Ajout      mode « ajout » (docs\20_plusieurs_speciales.md) : identifiant de la spéciale (PascalCase, ex. ColDeLEspigoulier ;
                      par défaut $script:IdAjout de commun.ps1, vide pour le Grand Caunet). La route est construite comme
                      d'habitude et contrôlée aux chemins de Hafren South, puis copiée avec TOUT le niveau de Hafren South sous
                      /Game/AcrXs/Stages/<Ajout>/ (acr-additive relocate, voie additive d'ACR Extra Stages) : aucun paquet du jeu
                      ni du Grand Caunet n'est remplacé. Sortie : construction\ajout_<id>\dist\zz_acrxs_<id>_P.* et <id>.json
                      (spécification lue par 6_table_asphalte.ps1 pour inscrire la spéciale au menu). Les cellules
                      -CellulesDecor sont retirées de ce conteneur : le décor cuit (zz_gc_<id>_P) les fournit.
.PARAMETER NomAjout   nom au menu en mode ajout (par défaut : stage.json « name » jusqu'à la première virgule)
.PARAMETER Relief    micro-relief de la chaussée physique, en mm d'écart type (3,3 par défaut ; 0 = chaussée lisse) : la
                      primitive TSD+ de collision.glb est redécoupée 6 x 6 et reçoit un relief aléatoire fixe (graine 1),
                      nul à moins de 0,6 m des bords, sur la copie de travail seulement (pc\scripts\rugosite_chaussee.py ;
                      calage sur la texture de Munster : docs\24_comparaison_thierache.md § 24.15-24.16 du Grand Caunet).
                      Un dossier -Ir qui porte déjà rugosite.json n'est pas retraité.
.PARAMETER SansProfilFin  garder le ruban d'enrobé à trois points en travers (bord, axe, bord). Par défaut, si
                      data\processed\profil_travers_fin.csv existe (scripts\07c_profil_travers_fin.py), le même script
                      remplace ce ruban par un ruban de 21 points en travers et 6 rangs par mètre, qui suit la forme du
                      relevé laser (écart d'environ 5 mm aux deux pans, comme Munster : docs\24 § 24.17-24.18 du Grand
                      Caunet). Les bords, le tracé et le dévers ne changent pas ; le décor non plus.


.EXAMPLE
  pwsh -ExecutionPolicy Bypass -File pc\scripts\4_construire.ps1
#>
param(
    [string]$Jeu, [string]$Travail, [string]$Ir,
    [string[]]$CellulesDecor = @(),
    [string]$ExclureVisuels,
    [switch]$Textures, [switch]$Noms, [switch]$Longueur, [switch]$Asphalte, [switch]$Ciel, [switch]$GarderDecor, [switch]$SansObstacles,
    [switch]$Personnages,
    [string]$HumiditeNiveau = '0',
    [string[]]$CellulesOfficiels = @(),
    [string]$Ajout, [string]$NomAjout,
    [double]$Relief = 3.3,
    [switch]$SansProfilFin
)
. "$PSScriptRoot\commun.ps1"
$ErrorActionPreference = 'Stop'
if ($PSBoundParameters.ContainsKey('Ajout')) { $script:IdAjout = $Ajout } else { $Ajout = $script:IdAjout }
if (-not $Jeu) { $Jeu = $script:JeuParDefaut }
if (-not $Travail) { $Travail = $script:TravailParDefaut }
if (-not $Ir) { $Ir = Join-Path $script:Projet 'export\stage_ir\grand_caunet' }
Start-Journal $Travail '4_construire'
Assert-Jeu $Jeu
if ($Ajout) {
    # mode ajout : rien de ce qui est livré en entier et partagé entre spéciales (textes, table des variantes)
    if ($Ajout -cnotmatch '^[A-Z][A-Za-z0-9]{2,40}$') { Echec "-Ajout « $Ajout » : identifiant PascalCase attendu (lettres et chiffres)" }
    if ($Longueur) { Echec "-Longueur est sans objet en mode ajout (la longueur au menu est écrite par 6_table_asphalte.ps1)" }
    if ($Noms) { $Noms = $false; Attention "-Noms ignoré en mode ajout : ST_Track est livré en entier et le Grand Caunet le livre déjà ; le nom au menu vient de la table commune" }
}
$nomRoute = Get-NomRoute
$src = Get-Source $Travail
$bin = Join-Path $Travail 'bin'
$acrRef = Join-Path $bin 'acr-ref\acr-ref.exe'
$retoc = Join-Path $bin 'retoc\bin\retoc.exe'
$usmap = Get-Usmap $Travail
foreach ($f in $acrRef, $retoc) { if (-not (Test-Path $f)) { Echec "$f absent : lancer 2_recuperer_acrxs.ps1" } }
if (-not (Test-Path $usmap)) { Echec "fichier de correspondance absent ($usmap) : lancer 3_usmap.ps1" }
if (Test-JeuLance) { Echec "fermer le jeu d'abord" }
$env:ACR_USMAP = $usmap
$env:ACR_GAME_DIR = $Jeu
if (-not (Test-Path (Join-Path $src 'mods\common\vanilla.ps1'))) { Echec "ACR Extra Stages absent de $src : lancer 2_recuperer_acrxs.ps1" }
. (Join-Path $src 'mods\common\vanilla.ps1')

Etape "Notre dossier d'échange"
foreach ($f in 'stage.json', 'collision.glb') { if (-not (Test-Path (Join-Path $Ir $f))) { Echec "$f absent de $Ir" } }
$stage = Get-Content (Join-Path $Ir 'stage.json') -Raw | ConvertFrom-Json
if ($stage.id -ne $script:IdSpeciale) { Echec "identifiant inattendu : $($stage.id)" }
$irTravail = Join-Path $src "work\ir\$($script:IdSpeciale)"
Remove-Item -Recurse -Force $irTravail -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $irTravail | Out-Null
Copy-Item (Join-Path $Ir '*') $irTravail -Recurse
# chaussée physique fine sur la copie de travail (profil en travers mesuré, micro-relief) ; le dossier d'échange reste lisse
$argsChaussee = @('-P', (Join-Path $PSScriptRoot 'rugosite_chaussee.py'), $irTravail, '--rms', [math]::Max($Relief, 0).ToString([cultureinfo]::InvariantCulture))
$profilFin = Join-Path $script:Projet 'data\processed\profil_travers_fin.csv'
if ($SansProfilFin) { Attention "-SansProfilFin : enrobé à trois points en travers (bord, axe, bord)" }
elseif (Test-Path $profilFin) { $argsChaussee += @('--profil', $profilFin) }
else { Attention "profil en travers fin absent ($profilFin) : lancer scripts\07c_profil_travers_fin.py ; enrobé à trois points en travers" }
if ($Relief -le 0) { Attention "-Relief 0 : chaussée sans le micro-relief calé sur Munster" }
if ($Relief -gt 0 -or $argsChaussee -contains '--profil') { Lancer 'python' $argsChaussee "chaussée physique fine (profil en travers, micro-relief)" }
$obstacles = (-not $SansObstacles) -and ($null -ne $stage.objects)
Ok ("{0} : {1:N0} m chronométrés, {2} portes, {3} notes, {4}" -f $stage.name, $stage.length_m, $stage.gates.Count,
    $stage.pacenotes.tokens.Count, $(if ($obstacles) { "$($stage.objects.instances.Count) obstacles" } else { "sans obstacles" }))

Etape "Vue « d'origine » des archives du jeu (liens physiques ; les mods, BioBio compris, sont laissés de côté)"
# build.ps1 l.102-105 : toutes les lectures du jeu passent par cette vue
$work = Join-Path $Travail 'construction'
$vanilla = New-VanillaView $Jeu (Join-Path $work 'vanilla')
$paks = Join-Path $vanilla 'acr\Content\Paks'

Etape "Extraction des paquets de la spéciale hôte (retoc to-legacy)"
# build.ps1 l.112-134 : mêmes paquets, même filtre
$hote = [ordered]@{
    baked      = 'acr\Content\Environments\WalesS4HafrenSouth\DataAssets\DA_WalesS4HafrenSouthBakedData'
    cell       = 'acr\Content\Levels\WalesS4HafrenSouth\_Generated_\22VG0QIP9ATUQI633K86KWPFP'
    variants   = 'acr\Content\Data\Database\Main\TrackSelection\DT_TracksVariants'
    pacenote   = 'acr\Content\Data\Pacenote\Tables\DT_PacenoteHafrenSouthForward'
    persistent = 'acr\Content\Levels\WalesS4HafrenSouth'
    strings    = 'acr\Content\Data\Localization\ContentTexts\ST_Track'
}
$filtre = @{ persistent = 'WalesS4HafrenSouth.umap' }
foreach ($c in $CellulesOfficiels) { $hote["officiels_$c"] = "acr\Content\Levels\WalesS4HafrenSouth\_Generated_\$c" }
$legacy = Join-Path $work 'legacy-vanilla'
if (-not (Test-VanillaStamp $legacy)) { Remove-Item -Recurse -Force $legacy -ErrorAction SilentlyContinue }
foreach ($k in $hote.Keys) {
    if (Test-Path (Join-Path $legacy "$($hote[$k]).uexp")) { continue }
    Assert-VanillaPaks $paks
    $f = if ($filtre[$k]) { $filtre[$k] } else { Split-Path $hote[$k] -Leaf }
    Lancer $retoc @('to-legacy', '--version', 'UE5_6', '--no-shaders', '--filter', $f, $paks, $legacy) "extraction de $k"
}
Write-VanillaStamp $legacy $paks
Ok "paquets extraits dans $legacy"

Etape "Registre des surfaces du jeu et contrôle de leur table des surfaces"
# build.ps1 l.138-143
$registre = Join-Path $legacy 'DA_PhysMaterialsMappingCommon.json'
if (-not (Test-Path $registre)) {
    Lancer $acrRef @('export', 'acr/Content/Data/Gameplay/PhysicalMaterials/DA_PhysMaterialsMappingCommon.uasset', '--game', $vanilla, '--usmap', $usmap, '--out', $registre) "lecture du registre des surfaces"
}
Lancer $acrRef @('surface-map-check', '--map', (Join-Path $src 'config\surface-map.toml'), '--registry', $registre, '--usmap', $usmap) "contrôle de config\surface-map.toml"

$base = $work
if ($Ajout) {
    # dossier de travail propre à la spéciale ajoutée ; la vue d'origine et les paquets extraits restent communs
    $work = Join-Path $base "ajout_$($Ajout.ToLower())"
    New-Item -ItemType Directory -Force $work | Out-Null
    Ok "mode ajout : spéciale $Ajout, conteneur $nomRoute, dossier $work"
}

Etape "Construction (acr-ref stage-build)"
$mod = Join-Path $work 'mod'
$rapport = Join-Path $work 'stage-grandcaunet.report.json'
Remove-Item -Recurse -Force $mod -ErrorAction SilentlyContinue
$cfg = Join-Path $src 'config'
# Visuels d'essai du constructeur (terrain, route, piquets, portiques), logés dans la boîte du déclencheur de DÉPART
# (Visuals.cs l. 95-98) ; avec --visuals-retarget, ce déclencheur est rebranché sur la boîte de la zone d'arrêt
# (l. 359-367). Test de la treizième version (14/11/2026, directeur) : « rien ne matérialise la zone de départ : dans le
# jeu, une zone rouge en transparence indique où s'arrêter ». C'est cette boîte (M_StartEndTriggerDefault, rouge
# translucide, verte une fois la voiture dedans) que les visuels remplaçaient. Avec notre décor (-ExclureVisuels), ils
# n'apportaient plus rien (59 triangles : portiques enterrés et un triangle factice) : on ne les passe plus du tout, et
# les deux déclencheurs gardent leur boîte rouge. Sans notre décor, visuels d'essai comme avant.
# (Jusqu'au 14/11/2026 : copie de visuals.toml aux portiques enterrés, « grande dalle verte » au départ sinon.)
$visuels = if ($ExclureVisuels) { $null } else { Join-Path $cfg 'visuals.toml' }
$a = @('stage-build', '--ir', $irTravail, '--legacy', $legacy, '--out', $mod, '--report', $rapport, '--surface-registry', $registre,
       '--game', $vanilla, '--usmap', $usmap,
       '--bounds', '1',                                                             # monde agrandi (Bounds.cs)
       '--pacenote-map', (Join-Path $cfg 'pacenote-map.toml'), '--pacenote-report', (Join-Path $work 'notes-grandcaunet.md'),
       '--respawn', 'relay')                                                        # build.ps1 l.165 (v1.3+)
if ($visuels) {
    $a += @('--visuals', $visuels, '--visuals-host', 'start', '--visuals-retarget', '1',
            '--visuals-vegetation', 'none', '--visuals-canopies', 'apex')          # build.ps1 l.173-181
} else {
    Ok "voie hybride : pas de visuels d'essai ; zones rouges de départ et d'arrivée du jeu gardées"
}
if (-not $Longueur) { $a += @('--keep-variants', '1') }
# Voie hybride : notre décor cuit par Unreal remplace entièrement les visuels d'essai (ci-dessus) ; la retouche 0004
# (--visuals-exclude, zones de pc\etape2_unreal\outils\zones_decor.py) ne sert donc plus ici.
if ($obstacles) { $a += @('--objects', (Join-Path $cfg 'object-collision.toml')) }
if (-not $GarderDecor) {
    $scenery = Join-Path $cfg 'scenery.toml'
    if ($CellulesDecor) {
        # Voie hybride (pc\etape2_unreal\PROTOCOLE.md § 0 quater) : ces cellules de Hafren restent chargées dans la
        # variante aller. Leur contenu gallois est remplacé par notre décor, cuit par Unreal au même chemin et livré
        # dans un conteneur à part (zz_gc_*_P). Sans ce conteneur, elles montreraient le terrain et les arbres gallois.
        $garder = @('22VG0QIP9ATUQI633K86KWPFP') + $CellulesDecor + $CellulesOfficiels | ForEach-Object { "`"$_`"" }
        $texte = (Get-Content $scenery -Raw) -replace '(?m)^keep = \[[^\]]*\]', "keep = [$($garder -join ', ')]"
        if ($texte -notmatch [regex]::Escape($CellulesDecor[0])) { Echec "ligne « keep » introuvable dans $scenery" }
        $scenery = Join-Path $work 'scenery-hybride.toml'
        New-Item -ItemType Directory -Force $work | Out-Null
        Set-Content $scenery $texte -Encoding utf8
        Ok "cellules gardées pour notre décor : $($CellulesDecor -join ', ')"
    }
    $a += @('--scenery', $scenery, '--scenery-actor-hidden', '1')                                                   # build.ps1 l.168-171
}
if ($Textures -and $visuels) { $a += @('--visuals-textured', '1') }
if ($Noms) { $a += @('--names', (Join-Path $script:Projet 'pc\config\noms-grand-caunet.toml')) }
if ($Ciel) { $a += @('--sky', (Join-Path $cfg 'sky.toml'), '--sky-section', 'france') }
if ($Personnages) {
    # retouche 0005 : position et lacet des 10 personnages du niveau persistant réécrits sur place (Characters.cs)
    if (-not $stage.characters) { Echec "-Personnages : stage.json n'a pas de rubrique characters (relancer scripts\tout_lancer.py --seulement 9)" }
    if (-not (Test-Path (Join-Path $src 'tools\acr-ref\Characters.cs'))) { Echec "-Personnages : retouche 0005-personnages absente de $src : relancer 2_recuperer_acrxs.ps1" }
    $a += @('--characters', '1')
    Ok "personnages : $($stage.characters.items.Count) commissaires et spectateurs à déplacer"
}
# retouche 0006 (essai de la 17, sous-virage) : ligne idéale de stage.json et humidité de base du niveau hôte
$avec0006 = Test-Path (Join-Path $src 'tools\acr-ref\Weather.cs')
if ($stage.ideal_line) {
    if (-not $avec0006) { Echec "stage.json a une ligne idéale mais la retouche 0006-ligne-ideale est absente de $src : relancer 2_recuperer_acrxs.ps1" }
    Ok ("ligne idéale : {0} points, écart à l'axe médian {1} m" -f $stage.ideal_line.points.Count, $stage.ideal_line.bilan.ecart_axe_m.mediane)
} else { Attention "stage.json sans ligne idéale : le constructeur y mettra l'axe (relancer scripts\tout_lancer.py --seulement 9)" }
if ($stage.service_park) {
    # retouche 0006 : parc d'assistance très réduit (tente de la voiture) avant le départ (docs\16, 17/11/2026)
    if (-not $avec0006) { Echec "stage.json a un parc d'assistance mais la retouche 0006-ligne-ideale est absente de $src" }
    $a += @('--service-park', '1')
    Ok "parc d'assistance : acteurs à moins de $($stage.service_park.radius_m) m de la voiture, au PK $($stage.service_park.pk_m)"
}
if ($CellulesOfficiels) {
    if (-not $avec0006) { Echec "-CellulesOfficiels : retouche 0006-ligne-ideale absente de $src : relancer 2_recuperer_acrxs.ps1" }
    if (-not $CellulesDecor -or $GarderDecor) { Echec "-CellulesOfficiels demande la voie hybride (-CellulesDecor) : la liste « keep » est écrite là" }
    $a += @('--officials', ($CellulesOfficiels -join ','))
    Ok "officiels de départ et d'arrivée : cellules $($CellulesOfficiels -join ', ')"
}
if ($HumiditeNiveau -ne '') {
    if (-not $avec0006) { Echec "-HumiditeNiveau : retouche 0006-ligne-ideale absente de $src : relancer 2_recuperer_acrxs.ps1" }
    $a += @('--level-wetness', $HumiditeNiveau)
    Ok "humidité de base du niveau : $HumiditeNiveau (Hafren South : 0,1)"
}
Push-Location $src
try { Lancer $acrRef $a "construction (stage-build) ; ses contrôles hors jeu sont dans le journal" } finally { Pop-Location }
Ok "construction terminée : rapport $rapport"

Etape "Empaquetage (retoc to-zen)"
# build.ps1 l.197-199
$dist = Join-Path $work 'dist'
New-Item -ItemType Directory -Force $dist | Out-Null
Remove-Item (Join-Path $dist "$nomRoute.*") -ErrorAction SilentlyContinue
Lancer $retoc @('to-zen', '--version', 'UE5_6', $mod, (Join-Path $dist "$nomRoute.utoc")) "empaquetage"
Get-ChildItem $dist "$nomRoute.*" | ForEach-Object { Ok ("{0} ({1:N1} Mo)" -f $_.Name, ($_.Length / 1MB)) }

Etape "Contrôle hors jeu du mod empaqueté"
# build.ps1 l.201-227 : relecture par CUE4Parse avec le jeu d'origine + notre mod, puis contrôles sur un aller-retour retoc
$check = Join-Path $work 'controle'
$checkPaks = Join-Path $check 'acr\Content\Paks'
Remove-Item -Recurse -Force $check -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $checkPaks | Out-Null
Copy-Item (Join-Path $paks 'global.*') $checkPaks
Copy-Item (Join-Path $dist "$nomRoute.*") $checkPaks
$full = Join-Path $check 'full\acr\Content\Paks'
New-Item -ItemType Directory -Force $full | Out-Null
Get-ChildItem $paks -File | ForEach-Object { New-Item -ItemType HardLink -Path (Join-Path $full $_.Name) -Target $_.FullName | Out-Null }
Copy-Item (Join-Path $dist "$nomRoute.*") $full
$v = @('stage-verify', '--game', (Join-Path $check 'full'), '--ir', $irTravail, '--usmap', $usmap, '--out', (Join-Path $check 'verify-cue4parse.txt'))
if (-not $GarderDecor) { $v += @('--hidden-actors', '1') }
if (-not $Longueur) { $v += @('--keep-variants', '1') }
# pas de --sky ici : leur stage-verify compare le ciel à la section [nz] de sky.toml (StageVerify.cs, cfg.Num("nz", ...)),
# il signalerait FAIL pour notre section [france] ; le ciel n'est donc contrôlé que par le rapport de stage-build.
& $acrRef @v 2>&1 | Out-Host
$codeVerif = $LASTEXITCODE
if (Test-Path (Join-Path $check 'verify-cue4parse.txt')) { Get-Content (Join-Path $check 'verify-cue4parse.txt') | Out-Host }
$rt = Join-Path $check 'roundtrip'
Lancer $retoc @('to-legacy', '--version', 'UE5_6', '--no-shaders', $checkPaks, $rt) "aller-retour retoc"
& $acrRef stage-check --legacy $rt --ir $irTravail --report $rapport --out (Join-Path $check 'verify-roundtrip.txt') 2>&1 | Out-Host
$codeCheck = $LASTEXITCODE
if (Test-Path (Join-Path $check 'verify-roundtrip.txt')) { Get-Content (Join-Path $check 'verify-roundtrip.txt') | Out-Host }
$fails = @(Select-String -Path (Join-Path $check 'verify-*.txt') -Pattern '^FAIL').Count
if ($codeVerif -ne 0 -or $codeCheck -ne 0 -or $fails -gt 0) {
    Attention "contrôles : $fails ligne(s) FAIL (codes $codeVerif / $codeCheck). Ne pas installer avant d'avoir lu ces lignes ; les transmettre."
} else { Ok "contrôles hors jeu : aucune ligne FAIL. Étape suivante : 5_installer.ps1" }
if ($Ajout) { . (Join-Path $PSScriptRoot 'ajout_copie.ps1') }
if ($Ajout -and (Test-GrandCaunet)) {
    # Grand Caunet sur sa copie (docs/20, § 20.8) : son conteneur, au nom habituel, rejoint construction\dist, où
    # 5_installer.ps1 et choisir_decor.ps1 le prennent ; sa table est faite ici (rally-tables, mode copie)
    $distGc = Join-Path $base 'dist'
    New-Item -ItemType Directory -Force $distGc | Out-Null
    Remove-Item (Join-Path $distGc "$nomRoute.*") -ErrorAction SilentlyContinue
    Copy-Item (Join-Path $dist "$nomRoute.*") $distGc
    Ok "Grand Caunet sur sa copie $Ajout : $nomRoute copié dans $distGc"
    if ($Asphalte) { & (Join-Path $PSScriptRoot '6_table_asphalte.ps1') -Jeu $Jeu -Travail $Travail -LongueurKm ([math]::Round($stage.length_m / 1000, 3)) }
} elseif ($Asphalte -and $Ajout) {
    Ok "table commune du menu : refaite à l'installation par 6_table_asphalte.ps1 du Grand Caunet, avec $(Join-Path $dist "$($Ajout.ToLower()).json")"
} elseif ($Asphalte) {
    # classement en asphalte : la table des variantes part dans un conteneur à part (voir 6_table_asphalte.ps1)
    & (Join-Path $PSScriptRoot '6_table_asphalte.ps1') -Jeu $Jeu -Travail $Travail -LongueurKm ([math]::Round($stage.length_m / 1000, 3))
}
Stop-Journal
