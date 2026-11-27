# ajout_copie.ps1 - mode « ajout » de 4_construire.ps1 (docs\20_plusieurs_speciales.md). Lu par 4_construire.ps1
# (« dot-source »), après la construction et les contrôles aux chemins de Hafren South ; utilise ses variables
# ($Ajout, $NomAjout, $stage, $base, $work, $mod, $dist, $nomRoute, $retoc, $bin, $vanilla, $paks, $usmap, $CellulesDecor).
#
# Voie additive d'ACR Extra Stages (leur mods\additive\build.ps1, Build-PortedStage ; docs\additive-plan.md) :
#   1. arbre complet de Hafren South d'origine (niveau persistant, 163 cellules, BakedData, notes du copilote) ;
#   2. notre sortie de stage-build par-dessus (niveau persistant, cellules, BakedData et notes modifiés) ;
#   3. acr-additive relocate : tout passe sous /Game/AcrXs/Stages/<Ajout>/ (nouveaux identifiants de paquets) ;
#   4. contrôle par leur acr-additive verify, avec un registre d'essai fait des tables du jeu (jamais installé) ;
#   5. les cellules de décor sont retirées (le conteneur zz_gc_<id>_P les fournit), puis empaquetage dans dist ;
#   6. la spécification de la spéciale (<id>.json), lue par 6_table_asphalte.ps1 pour l'inscrire au menu.
# Rien n'est écrit dans le jeu. Les paquets du jeu, du Grand Caunet et de BioBio ne sont pas remplacés.

$additive = Join-Path $bin 'acr-additive\acr-additive.exe'
if (-not (Test-Path $additive)) { Echec "$additive absent : lancer 2_recuperer_acrxs.ps1" }
$niveau = "/Game/AcrXs/Stages/$Ajout/$Ajout"
$nomMenu = if ($NomAjout) { $NomAjout } else { ($stage.name -split ',')[0].Trim() }
$km = [math]::Round($stage.length_m / 1000, 3)

Etape "Mode ajout : arbre complet de Hafren South d'origine"
$hafren = Join-Path $base 'legacy-hafren-complet'
if (-not (Test-VanillaStamp $hafren)) { Remove-Item -Recurse -Force $hafren -ErrorAction SilentlyContinue }
if (-not (Test-Path (Join-Path $hafren 'acr\Content\Levels\WalesS4HafrenSouth.umap'))) {
    Assert-VanillaPaks $paks
    Lancer $retoc @('to-legacy', '--version', 'UE5_6', '--no-shaders', '--filter', 'Levels/WalesS4HafrenSouth',
                    '--filter', 'Environments/WalesS4HafrenSouth/DataAssets/DA_WalesS4HafrenSouthBakedData',
                    '--filter', 'Pacenote/Tables/DT_PacenoteHafrenSouthForward', $paks, $hafren) "extraction de Hafren South"
    Write-VanillaStamp $hafren $paks
}
$cellules = @(Get-ChildItem (Join-Path $hafren 'acr\Content\Levels\WalesS4HafrenSouth\_Generated_') -Filter '*.umap')
Ok "$($cellules.Count) cellules de Hafren South d'origine"

Etape "Mode ajout : superposition et copie sous $niveau (acr-additive relocate)"
$sur = Join-Path $work 'superposition'
$copie = Join-Path $work 'copie'
foreach ($d in $sur, $copie) { if (Test-Path $d) { [IO.Directory]::Delete($d, $true) } }
# seuls les paquets renommés : niveau, cellules, BakedData, notes (pas de ST_Track ni de table de menus)
foreach ($rel in 'acr\Content\Levels', 'acr\Content\Environments', 'acr\Content\Data\Pacenote') {
    foreach ($s in (Join-Path $hafren $rel), (Join-Path $mod $rel)) {
        if (-not (Test-Path $s)) { continue }
        & robocopy $s (Join-Path $sur $rel) /E /NFL /NDL /NJH /NJS /nc /ns /np | Out-Null
        if ($LASTEXITCODE -ge 8) { Echec "copie de $s ($LASTEXITCODE)" }
    }
}
$horsCopie = @(Get-ChildItem $mod -Recurse -File -Include '*.uasset', '*.umap' | Where-Object {
    $_.FullName -notmatch '\\Levels\\WalesS4HafrenSouth|DA_WalesS4HafrenSouthBakedData|DT_PacenoteHafrenSouthForward' })
if ($horsCopie) { Echec "paquets de stage-build hors de la copie (ils remplaceraient ceux du jeu) : $($horsCopie.Name -join ', ')" }
$carte = [ordered]@{
    '/Game/Levels/WalesS4HafrenSouth' = $niveau
    '/Game/Environments/WalesS4HafrenSouth/DataAssets/DA_WalesS4HafrenSouthBakedData' = "/Game/AcrXs/Stages/$Ajout/DA_${Ajout}BakedData"
    '/Game/Data/Pacenote/Tables/DT_PacenoteHafrenSouthForward' = "/Game/AcrXs/Stages/$Ajout/DT_Pacenote${Ajout}Forward"
}
$objets = [ordered]@{ 'WalesS4HafrenSouth' = $Ajout; 'DA_WalesS4HafrenSouthBakedData' = "DA_${Ajout}BakedData"
                      'DT_PacenoteHafrenSouthForward' = "DT_Pacenote${Ajout}Forward" }
$a = @('relocate', '--legacy', $sur, '--out', $copie)
foreach ($k in $carte.Keys) { $a += @('--map', "$k=$($carte[$k])") }
foreach ($k in $objets.Keys) { $a += @('--object', "$k=$($objets[$k])") }
Lancer $additive $a "copie relocalisée (acr-additive relocate)"
[IO.Directory]::Delete($sur, $true)
$hors = @(Get-ChildItem $copie -Recurse -File | Where-Object { $_.FullName -notlike (Join-Path $copie "acr\Content\AcrXs\Stages\$Ajout\*") })
if ($hors) { Echec "fichiers hors de /Game/AcrXs/Stages/$Ajout : $($hors[0].FullName)" }
Ok "copie relocalisée : $(@(Get-ChildItem $copie -Recurse -File -Include '*.umap').Count) niveaux, tous sous $niveau"

Etape "Mode ajout : contrôle de la copie (acr-additive verify, registre d'essai jamais installé)"
# Leur contrôle suppose leur registre : tables du jeu + la spéciale. On en fait un pour le contrôle seulement, avec la
# spéciale rangée au pays de Galles (le lieu commun n'existe que dans notre table commune, qui part du registre BioBio).
$tablesJeu = Join-Path $base 'legacy-db'
if (-not (Test-VanillaStamp $tablesJeu)) { Remove-Item -Recurse -Force $tablesJeu -ErrorAction SilentlyContinue }
if (-not (Test-Path (Join-Path $tablesJeu 'acr\Content\Data\Database\Main\Common\DT_Levels.uasset'))) {
    Assert-VanillaPaks $paks
    Lancer $retoc @('to-legacy', '--version', 'UE5_6', '--no-shaders', '--filter', 'Data/Database/Main/', $paks, $tablesJeu) "extraction des tables du jeu"
    Write-VanillaStamp $tablesJeu $paks
}
$ctl = Join-Path $work 'controle_ajout'
if (Test-Path $ctl) { [IO.Directory]::Delete($ctl, $true) }
$ctlPaks = Join-Path $ctl 'jeu\acr\Content\Paks'
$ctlSpec = Join-Path $ctl 'specs'
New-Item -ItemType Directory -Force $ctlPaks, $ctlSpec | Out-Null
$specEssai = [ordered]@{ Id = $Ajout; Level = $niveau; Location = @{ Row = 'Wales' }
    Track = [ordered]@{ Template = 'WalesS4HafrenSouth'; Name = $nomMenu }
    Variants = @([ordered]@{ Row = "${Ajout}FullForward"; Template = 'WelesS4HafrenSouthFullForward'; Name = $nomMenu; StageName = $nomMenu; Length = $km }) }
$specEssai | ConvertTo-Json -Depth 6 | Set-Content (Join-Path $ctlSpec "$($Ajout.ToLower()).json") -Encoding utf8
Lancer $additive @('registry', '--legacy', $tablesJeu, '--out', (Join-Path $ctl 'registre'), (Join-Path $ctlSpec "$($Ajout.ToLower()).json")) "registre d'essai"
Lancer $retoc @('to-zen', '--version', 'UE5_6', (Join-Path $ctl 'registre'), (Join-Path $ctlPaks 'zz_acrxs_registry_P.utoc')) "empaquetage du registre d'essai"
Lancer $retoc @('to-zen', '--version', 'UE5_6', $copie, (Join-Path $ctlPaks "$nomRoute.utoc")) "empaquetage de la copie complète (contrôle)"
Get-ChildItem $paks -File | ForEach-Object { New-Item -ItemType HardLink -Path (Join-Path $ctlPaks $_.Name) -Target $_.FullName | Out-Null }
& $additive verify --vanilla $vanilla --game (Join-Path $ctl 'jeu') --spec $ctlSpec --out (Join-Path $ctl 'verify-ajout.txt') 2>&1 | Out-Host
$codeAjout = $LASTEXITCODE
$failsAjout = @(Select-String -Path (Join-Path $ctl 'verify-ajout.txt') -Pattern '^FAIL' -ErrorAction SilentlyContinue)
if ($codeAjout -ne 0 -or $failsAjout.Count -gt 0 -or -not (Select-String -Path (Join-Path $ctl 'verify-ajout.txt') -Pattern '^ALL PASS' -Quiet)) {
    Echec "contrôle de la copie : $($failsAjout.Count) ligne(s) FAIL (code $codeAjout) ; voir $(Join-Path $ctl 'verify-ajout.txt')"
}
Ok "contrôle de la copie : ALL PASS (niveau, $($cellules.Count) cellules, BakedData, identifiants de paquets, imports)"
[IO.Directory]::Delete((Join-Path $ctl 'jeu'), $true)

Etape "Mode ajout : conteneur de la spéciale"
foreach ($c in $CellulesDecor) {
    $f = @(Get-ChildItem (Join-Path $copie "acr\Content\AcrXs\Stages\$Ajout\$Ajout\_Generated_") -Filter "$c.*")
    if (-not $f) { Echec "cellule de décor $c absente de la copie" }
    $f | Remove-Item
    Ok "cellule $c retirée : le décor cuit ($(Get-NomDecor)) la fournit, au chemin $niveau/_Generated_/$c"
}
Remove-Item (Join-Path $dist "$nomRoute.*") -ErrorAction SilentlyContinue
Lancer $retoc @('to-zen', '--version', 'UE5_6', $copie, (Join-Path $dist "$nomRoute.utoc")) "empaquetage de la copie"
[IO.Directory]::Delete($copie, $true)
Get-ChildItem $dist "$nomRoute.*" | ForEach-Object { Ok ("{0} ({1:N1} Mo)" -f $_.Name, ($_.Length / 1MB)) }
# spécification lue par acr-additive registry dans 6_table_asphalte.ps1 (table commune) : rangée dans le lieu commun,
# spéciale copiée de celle du Grand Caunet, variante copiée de la ligne Hafren déjà passée en asphalte (pneus, météo)
$spec = [ordered]@{ Id = $Ajout; Level = $niveau; Location = @{ Row = $script:LieuAjout }
    Track = [ordered]@{ Template = $script:LieuAjout; Name = $nomMenu }
    Variants = @([ordered]@{ Row = "${Ajout}FullForward"; Template = $script:VarianteModeleAjout; Name = $nomMenu; StageName = $nomMenu; Length = $km })
    _conteneurs = @($nomRoute, (Get-NomDecor)); _projet = $script:Projet; _construit_le = (Get-Date).ToString('s') }
$spec | ConvertTo-Json -Depth 6 | Set-Content (Join-Path $dist "$($Ajout.ToLower()).json") -Encoding utf8
Ok "spécification du menu : $(Join-Path $dist "$($Ajout.ToLower()).json") (« $nomMenu », $km km, lieu $($script:LieuAjout))"
